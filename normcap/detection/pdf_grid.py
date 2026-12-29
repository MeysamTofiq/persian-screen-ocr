# ruff: noqa: RUF001 -- match the literal Persian ligatures emitted by PDF writers.
"""Read Persian product tables from the drawing rules and glyphs of digital PDFs."""

import re
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from itertools import pairwise
from typing import NamedTuple

from normcap.detection.ocr.models import OcrTable, TableCell
from normcap.office import normalize_persian

Box = tuple[float, float, float, float]
_Line = tuple[float, float, float]
_TOLERANCE = 3.0  # points, including stroke width and rounded ends
_MIN_COLUMNS = 3
_MAX_COLUMNS = 32
_MIN_ROWS = 3
_MAX_ROWS = 500
_PART_NUMBER = re.compile(r"(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9._/+\-]+")


class Grid(NamedTuple):
    xs: list[float]
    ys: list[float]
    title: bool

    def contains(self, word: dict) -> bool:
        return (
            self.xs[0] <= word["left"] + word["width"] / 2 < self.xs[-1]
            and self.ys[0] <= word["top"] + word["height"] / 2 < self.ys[-1]
        )


def visual_token(text: str, boxes: Sequence[Box]) -> str:
    """PDFium can return suffix, digits, prefix for an LTR part in an RTL row."""
    if not _PART_NUMBER.fullmatch(text) or len(text) != len(boxes):
        return text
    centers = [(left + right) / 2 for left, _, right, _ in boxes]
    if len(set(centers)) != len(centers):
        return text  # A ligature or shared glyph box has no reliable character order.
    return "".join(text[i] for i in sorted(range(len(text)), key=centers.__getitem__))


def _positions(values: Iterable[float]) -> list[float]:
    result: list[float] = []
    for value in sorted(values):
        if not result or value - result[-1] > _TOLERANCE:
            result.append(value)
    return result


def _joined(segments: list[_Line]) -> Iterable[_Line]:
    """Spreadsheet writers sometimes draw the header or final border in pieces."""
    groups: dict[float, list[tuple[float, float]]] = {}
    key = None
    for axis, start, stop in sorted(segments):
        if key is None or axis - key > _TOLERANCE:
            key = axis
            groups[key] = []
        groups[key].append((start, stop))
    for position, parts in groups.items():
        (start, stop), *rest = sorted(parts)
        for left, right in rest:
            if left > stop + _TOLERANCE:
                yield position, start, stop
                start = left
            stop = max(stop, right)
        yield position, start, stop


def find_grid(paths: Iterable[Box], height: float) -> Grid | None:
    """Locate a ruled table and its optional title in PDF point coordinates."""
    upright = []
    across = []
    for left, bottom, right, top in paths:
        if right - left <= _TOLERANCE:
            upright.append(((left + right) / 2, height - top, height - bottom))
        elif top - bottom <= _TOLERANCE:
            across.append((height - (bottom + top) / 2, left, right))
    vertical = [line for line in _joined(upright) if line[2] - line[1] >= height / 16]
    xs = _positions(x for x, _, _ in vertical)
    if not _MIN_COLUMNS <= len(xs) - 1 <= _MAX_COLUMNS:
        return None
    # Use only complete rows within the common span of the vertical dividers.
    start = max(top for _, top, _ in vertical)
    end = min(bottom for _, _, bottom in vertical)
    lines = _positions(
        y
        for y, left, right in _joined(across)
        if abs(left - xs[0]) <= _TOLERANCE and abs(right - xs[-1]) <= _TOLERANCE
    )
    ys = [y for y in lines if start - _TOLERANCE <= y <= end + _TOLERANCE]
    if not _MIN_ROWS <= len(ys) - 1 <= _MAX_ROWS:
        return None
    # A single full-width title above the column headings is often a merged cell.
    above = [y for y in lines if y < ys[0]]
    if above and all(
        top <= above[-1] + _TOLERANCE for x, top, _ in vertical if x in (xs[0], xs[-1])
    ):
        return Grid(xs, [above[-1], *ys], True)
    return Grid(xs, ys, False)


def _cell_text(words: list[str], *, header: bool) -> str:
    text = normalize_persian(" ".join(words)).replace("\uf050", "✓")
    # Some RTL exporters mirror both parentheses and emit reversed ligatures.
    if ")" in text and "(" in text and text.index(")") < text.index("("):
        text = re.sub(r"\)([^()]*[\u0600-\u06ff][^()]*)\(", r"(\1)", text)
        text = text.replace("( ", "(").replace(" )", ")")
    if header:
        text = re.sub(r"\bکاال\b", "کالا", text)
        text = re.sub(r"^کد(?=محصول|کالا|قطعه)", "کد ", text)
        if "قیمت" in text or "مبلغ" in text:
            text = re.sub(r"\bلایر\b", "ریال", text)
    return text


def _is_product_table(table: OcrTable, header: int) -> bool:
    rows = table.rows(rtl=True)
    labels = " ".join(rows[header])
    if not re.search(r"\b(?:کد|شناسه|ردیف)\b", labels) or not re.search(
        r"\b(?:قیمت|مبلغ|تعداد|نرخ)\b", labels
    ):
        return False
    body = rows[header + 1 :]
    populated = sum(
        sum(bool(cell) for cell in row) >= _MIN_COLUMNS
        and any(any(c.isdecimal() for c in cell) for cell in row)
        for row in body
    )
    return populated >= max(_MIN_ROWS - 1, len(body) / 2)


def product_table(grid: Grid, words: list[dict], scale: float) -> OcrTable | None:
    """Assign PDF words by cell centers, retaining empty and multi-line cells."""
    xs, ys, title = grid
    buckets: dict[tuple[int, int], list[str]] = {}
    for word in words:
        x = word["left"] + word["width"] / 2
        y = word["top"] + word["height"] / 2
        if grid.contains(word):
            row = bisect_right(ys, y) - 1
            col = 0 if title and row == 0 else bisect_right(xs, x) - 1
            buckets.setdefault((row, col), []).append(word["text"])

    table = OcrTable(len(ys) - 1, len(xs) - 1, [])
    for row, (top, bottom) in enumerate(pairwise(ys)):
        merged = title and row == 0
        edges = [xs[0], xs[-1]] if merged else xs
        for col, (left, right) in enumerate(pairwise(edges)):
            value = _cell_text(buckets.get((row, col), []), header=row == int(title))
            table.cells.append(
                TableCell(
                    row,
                    col,
                    round(left * scale),
                    round(top * scale),
                    round((right - left) * scale),
                    round((bottom - top) * scale),
                    column_span=table.column_count if merged else 1,
                    text=value,
                    confidence=100,
                )
            )
    return table if _is_product_table(table, int(title)) else None
