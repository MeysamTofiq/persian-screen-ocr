"""Read ruled tables locally, finding the grid before recognizing cell text."""

import logging
import re
import statistics
import subprocess
import sys
from collections.abc import Callable, Iterable
from os import PathLike

import cv2
import numpy as np
from PySide6 import QtGui

from normcap.detection.ocr import (
    bold_numbers,
    easyocr_engine,
    enhance,
    persian_digits,
    tesseract,
)
from normcap.detection.ocr.models import (
    OEM,
    PSM,
    OcrResult,
    OcrTable,
    TableCell,
    TessArgs,
)
from normcap.office import is_rtl, normalize_persian

logger = logging.getLogger(__name__)

# Geometry heuristics tuned on screenshots; they are ratios, not column counts.
_CANDIDATE_WIDTH_RATIO = 0.3
_CANDIDATE_MIN_HEIGHT = 60
_MIN_GRID_LINES = 3  # border + one divider + border
_MAX_LINE_GAP = 3
_MIN_BORDER_COVERAGE = 0.6
_CELL_INSET = 3

# Cell preprocessing for OCR.
_BACKGROUND_THRESHOLD = 190
_MAX_SCALE = 4
_TARGET_TEXT_HEIGHT = 36
_CELL_PADDING = 16

# Line splitting and second-engine selection.
_LINE_GAP = 3
_MIN_LINE_HEIGHT = 6
_MIN_LINE_WIDTH = 4
_MIN_EASY_CONFIDENCE = 0.4  # to override non-empty Tesseract text
_MIN_EASY_CONFIDENCE_EMPTY = 0.25  # to fill a cell Tesseract could not read
_DIGIT_DOMINANT_SHARE = 0.5
_EASY_LANGUAGES = {"fas": "fa", "ara": "ar", "urd": "ur", "eng": "en"}

_DIRECTION_MARKS = str.maketrans("", "", "\u200e\u200f")

_NUMERIC_CHARS = set(
    "0123456789"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    ",\u060c.+- "
)


def _clean_persian_noise(text: str) -> str:
    """Strip layout marks without replacing substrings in Latin product codes."""
    return text.translate(_DIRECTION_MARKS).strip()


def _is_numeric_line(text: str) -> bool:
    """Whether the text consists entirely of digits and separators."""
    stripped = text.strip()
    if not stripped:
        return False
    return all(ch in _NUMERIC_CHARS for ch in stripped)


def _thicken_digits(image: QtGui.QImage) -> QtGui.QImage:
    """Morphological closing to thicken faint Persian digit strokes."""
    gray = _grayscale(image)
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    thickened = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, kernel)
    result = 255 - thickened
    return QtGui.QImage(
        result.data,
        result.shape[1],
        result.shape[0],
        result.strides[0],
        QtGui.QImage.Format.Format_Grayscale8,
    ).copy()


def _grayscale(image: QtGui.QImage) -> np.ndarray:
    gray = image.convertToFormat(QtGui.QImage.Format.Format_Grayscale8)
    return (
        np.frombuffer(gray.constBits(), dtype=np.uint8)
        .reshape(gray.height(), gray.bytesPerLine())[:, : gray.width()]
        .copy()
    )


def _line_mask(ink: np.ndarray, *, vertical: bool) -> np.ndarray:
    length = max(24, ink.shape[0 if vertical else 1] // 30)
    shape = (length, 1) if vertical else (1, length)
    return cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones(shape, np.uint8))


def _line_positions(mask: np.ndarray, *, vertical: bool) -> list[int]:
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    axis, extent = (0, 3) if vertical else (1, 2)
    minimum = mask.shape[0 if vertical else 1] * 0.25
    positions = sorted(
        int(s[axis] + (s[2 if vertical else 3] - 1) / 2)
        for s in stats[1:]
        if s[extent] >= minimum
    )
    groups: list[list[int]] = []
    for position in positions:
        if groups and position - groups[-1][-1] <= _MAX_LINE_GAP:
            groups[-1].append(position)
        else:
            groups.append([position])
    return [round(statistics.mean(group)) for group in groups]


def _has_border(mask: np.ndarray, coordinate: int, start: int, end: int) -> bool:
    # Sample along the line, allowing for a two-pixel antialiased border.
    section = mask[max(0, coordinate - 2) : coordinate + 3, start + 3 : end - 2]
    coverage = np.mean(np.any(section, axis=0)) if section.size else 0
    return bool(coverage > _MIN_BORDER_COVERAGE)


def _connected_slots(
    xs: list[int], ys: list[int], horizontal: np.ndarray, vertical: np.ndarray
) -> list[set[tuple[int, int]]]:
    remaining = {(r, c) for r in range(len(ys) - 1) for c in range(len(xs) - 1)}
    groups = []
    while remaining:
        pending = [min(remaining)]
        group: set[tuple[int, int]] = set()
        while pending:
            row, column = pending.pop()
            if (row, column) not in remaining:
                continue
            remaining.remove((row, column))
            group.add((row, column))
            neighbors = [
                (row - 1, column, horizontal, ys[row], xs[column], xs[column + 1]),
                (row + 1, column, horizontal, ys[row + 1], xs[column], xs[column + 1]),
                (row, column - 1, vertical.T, xs[column], ys[row], ys[row + 1]),
                (row, column + 1, vertical.T, xs[column + 1], ys[row], ys[row + 1]),
            ]
            for r, c, mask, coordinate, start, end in neighbors:
                open_border = not _has_border(mask, coordinate, start, end)
                if open_border and (r, c) in remaining:
                    pending.append((r, c))
        groups.append(group)
    return groups


def _table_bounds(
    horizontal: np.ndarray, vertical: np.ndarray, image: QtGui.QImage
) -> tuple[int, int, int, int] | None:
    _, _, stats, _ = cv2.connectedComponentsWithStats(horizontal | vertical)
    candidates = [
        s
        for s in stats[1:]
        if s[2] >= image.width() * _CANDIDATE_WIDTH_RATIO
        and s[3] >= _CANDIDATE_MIN_HEIGHT
    ]
    if not candidates:
        return None
    left, top, width, height, _ = max(candidates, key=lambda s: s[4])
    return left, top, width, height


def _grid_lines(
    h_mask: np.ndarray, v_mask: np.ndarray, height: int
) -> tuple[list[int], list[int]] | None:
    xs = _line_positions(v_mask, vertical=True)
    ys = _line_positions(h_mask, vertical=False)
    if len(xs) < _MIN_GRID_LINES or len(ys) < _MIN_GRID_LINES:
        return None
    # Start below a full-width banner, where all internal dividers first appear.
    start = next(
        (
            y
            for y in ys[:-1]
            if all(_has_border(v_mask.T, x, y, min(y + 16, height)) for x in xs[1:-1])
        ),
        None,
    )
    if start is None:
        return None
    ys = [y for y in ys if y >= start]
    if len(ys) < _MIN_GRID_LINES:
        return None
    return xs, ys


def _build_cells(
    xs: list[int],
    ys: list[int],
    masks: tuple[np.ndarray, np.ndarray],
    origin: tuple[int, int],
) -> list[TableCell] | None:
    h_mask, v_mask = masks
    left, top = origin
    cells = []
    for slots in _connected_slots(xs, ys, h_mask, v_mask):
        r0, r1 = min(r for r, _ in slots), max(r for r, _ in slots) + 1
        c0, c1 = min(c for _, c in slots), max(c for _, c in slots) + 1
        if len(slots) != (r1 - r0) * (c1 - c0):
            return None
        # Leave border pixels outside the crop without eroding text glyphs.
        cells.append(
            TableCell(
                row=r0,
                column=c0,
                left=int(left + xs[c0] + _CELL_INSET),
                top=int(top + ys[r0] + _CELL_INSET),
                width=int(xs[c1] - xs[c0] - _CELL_INSET * 2),
                height=int(ys[r1] - ys[r0] - _CELL_INSET * 2),
                row_span=r1 - r0,
                column_span=c1 - c0,
            )
        )
    if any(cell.width <= 0 or cell.height <= 0 for cell in cells):
        return None
    return cells


def find_grid(image: QtGui.QImage) -> OcrTable | None:
    """Find an axis-aligned ruled table, including empty and merged cells.

    Coordinates come from image lines, never from OCR text or a fixed column count.
    Only closed rows are included; an incomplete row at the capture edge is omitted.
    Unruled or nonrectangular layouts fall back to the existing word-box workflow.
    """
    if image.isNull():
        return None
    gray = _grayscale(image)
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    horizontal = _line_mask(ink, vertical=False)
    vertical = _line_mask(ink, vertical=True)
    bounds = _table_bounds(horizontal, vertical, image)
    if bounds is None:
        return None
    left, top, width, height = bounds
    h_mask = horizontal[top : top + height, left : left + width]
    v_mask = vertical[top : top + height, left : left + width]
    lines = _grid_lines(h_mask, v_mask, height)
    if lines is None:
        return None
    xs, ys = lines
    cells = _build_cells(xs, ys, (h_mask, v_mask), (left, top))
    if cells is None:
        return None
    return OcrTable(row_count=len(ys) - 1, column_count=len(xs) - 1, cells=cells)


def _prepare_cell(image: QtGui.QImage) -> tuple[QtGui.QImage, float]:
    gray = _grayscale(image)
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    points = cv2.findNonZero(ink)
    if points is None:
        return image, 1
    _, _, _, text_height = cv2.boundingRect(points)
    scale = min(_MAX_SCALE, max(1, _TARGET_TEXT_HEIGHT / text_height))
    # Whiten light colored backgrounds and keep antialiasing on dark glyphs.
    gray[gray > _BACKGROUND_THRESHOLD] = 255
    cleaned = QtGui.QImage(
        gray.data,
        gray.shape[1],
        gray.shape[0],
        gray.strides[0],
        QtGui.QImage.Format.Format_Grayscale8,
    ).copy()
    return (
        # PDF tables usually have antialiased glyphs; morphological closing merges
        # nearby Persian dots and harms recognition. Thin screen captures use the
        # non-table OCR path, where stroke thickening remains enabled.
        enhance.preprocess(cleaned, resize_factor=scale, padding=_CELL_PADDING),
        scale,
    )


def _split_lines(image: QtGui.QImage) -> list[tuple[int, int, int, int]]:
    """Return ink bands (left, top, width, height) of a cell, one per text line."""
    gray = _grayscale(image)
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    rows = np.flatnonzero(np.any(ink, axis=1))
    if not rows.size:
        return []
    bands: list[list[int]] = [[int(rows[0]), int(rows[0])]]
    for row in rows[1:]:
        if row - bands[-1][1] <= _LINE_GAP:  # keep dots and diacritics with the line
            bands[-1][1] = int(row)
        else:
            bands.append([int(row), int(row)])
    lines = []
    for top, bottom in bands:
        if bottom - top + 1 < _MIN_LINE_HEIGHT:
            continue
        columns = np.flatnonzero(np.any(ink[top : bottom + 1], axis=0))
        if columns.size < _MIN_LINE_WIDTH:
            continue
        lines.append(
            (
                int(columns[0]),
                top,
                int(columns[-1] - columns[0] + 1),
                int(bottom - top + 1),
            )
        )
    return lines


def _digit_count(text: str) -> int:
    return sum(char.isdigit() for char in text)


def _digit_share(text: str) -> float:
    visible = [char for char in text if not char.isspace()]
    return _digit_count(text) / len(visible) if visible else 0


def _choose_line_text(
    tesseract_text: str, easy: tuple[str, float] | None
) -> tuple[str, float]:
    """Prefer EasyOCR digits only when they are more complete and confident."""
    if easy is None:
        return tesseract_text, 0
    easy_text, easy_confidence = easy
    if not easy_text:
        return tesseract_text, easy_confidence
    threshold = (
        _MIN_EASY_CONFIDENCE_EMPTY
        if not tesseract_text.strip()
        else _MIN_EASY_CONFIDENCE
    )
    if easy_confidence < threshold:
        return tesseract_text, easy_confidence
    more_digits = _digit_count(easy_text) > _digit_count(tesseract_text)
    if _digit_share(easy_text) >= _DIGIT_DOMINANT_SHARE and more_digits:
        return easy_text, easy_confidence
    if not tesseract_text.strip():
        return easy_text, easy_confidence
    return tesseract_text, easy_confidence


def _easy_languages(language: str) -> list[str]:
    # One model instead of one per language keeps memory use down; the Persian
    # model covers the Latin digits and codes that appear inside Persian tables.
    codes = [
        _EASY_LANGUAGES[lang] for lang in language.split("+") if lang in _EASY_LANGUAGES
    ]
    if "fa" in codes or "ar" in codes or "ur" in codes:
        return ["fa"]
    return codes[:1] or ["en"]


def _weak_latin_in_prose(words: list[dict]) -> bool:
    latin = [w for w in words if re.search("[a-zA-Z]", w["text"])]
    return (
        bool(latin)
        and any(is_rtl(w["text"]) for w in words)
        and all(
            w["conf"] < 50  # noqa: PLR2004
            and re.fullmatch(r"[A-Za-z]{1,3}", _clean_persian_noise(w["text"]))
            for w in latin
        )
    )


def _same_digits(words: list[dict], alternate: list[dict]) -> bool:
    def numbers(items: list[dict]) -> list[str]:
        return [
            n
            for w in sorted(items, key=lambda w: w["left"])
            for n in re.findall(r"\d+", w["text"])
        ]

    return numbers(words) == numbers(alternate)


def _read_cell_words(
    prepared: QtGui.QImage, cmd: PathLike, args: TessArgs, *, header: bool
) -> list[dict]:
    options = [*args.as_list(), "-c", "textord_noise_rejrows=0"]
    words = tesseract.perform_ocr(cmd, prepared, options)
    if "fas" not in args.lang.split("+"):
        return words
    confidence = min((w["conf"] for w in words), default=0)
    weak_latin = _weak_latin_in_prose(words)
    retry_header = header and confidence < 70  # noqa: PLR2004
    if (retry_header or weak_latin) and "eng" in args.lang.split("+"):
        single = TessArgs(args.tessdata_path, "fas", args.oem, args.psm)
        try:
            alternate = tesseract.perform_ocr(
                cmd, prepared, [*single.as_list(), "-c", "textord_noise_rejrows=0"]
            )
        except subprocess.CalledProcessError:
            logger.warning(
                "Keeping original cell after OCR retry failed", exc_info=True
            )
            return words
        if (
            alternate
            and _same_digits(words, alternate)
            and (
                (
                    retry_header
                    and min(w["conf"] for w in alternate) > max(40, confidence)
                )
                or (
                    weak_latin
                    and len(alternate) == len(words)
                    and all(w["conf"] >= 25 for w in alternate)  # noqa: PLR2004
                    and sum(is_rtl(w["text"]) for w in alternate)
                    > sum(is_rtl(w["text"]) for w in words)
                )
            )
        ):
            words = alternate
    for word in words:
        word["text"] = persian_digits.recover(prepared, word)
    return words


def _retry_header(
    crop: QtGui.QImage, cmd: PathLike, args: TessArgs
) -> tuple[str, float] | None:
    gray = _grayscale(crop)
    large = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    view = QtGui.QImage(
        large.data,
        large.shape[1],
        large.shape[0],
        large.strides[0],
        QtGui.QImage.Format.Format_Grayscale8,
    )
    single = TessArgs(args.tessdata_path, "fas", args.oem, PSM.SINGLE_LINE)
    try:
        words = tesseract.perform_ocr(
            cmd, view, [*single.as_list(), "-c", "textord_noise_rejrows=0"]
        )
    except subprocess.CalledProcessError:
        logger.warning("Header recheck failed", exc_info=True)
        return None
    if not words:
        return None
    text = normalize_persian(" ".join(w["text"] for w in words))
    return (text, min(w["conf"] for w in words)) if is_rtl(text) else None


def _check_bold_columns(image: QtGui.QImage, grid: OcrTable) -> None:
    for column in range(grid.column_count):
        cells = [cell for cell in grid.cells if cell.column == column]
        if not cells:
            continue
        header = cells[0].text
        short_label = "خودرو" in header
        price = "قیمت" in header or "مبلغ" in header
        if not short_label and not any(
            key in header for key in ("کد", "قیمت", "مبلغ", "شناسه")
        ):
            continue
        for cell in cells[1:]:
            if re.search(r"[A-Za-z]", cell.text) and (
                (not price and cell.confidence >= 85)  # noqa: PLR2004
                or re.fullmatch(r"[A-Za-z]+[-_]?\d+[A-Za-z0-9_-]*", cell.text)
            ):
                continue
            crop = image.copy(cell.left, cell.top, cell.width, cell.height)
            candidate = bold_numbers.read_cell(
                _grayscale(crop), short_label=short_label
            )
            if price and candidate and "," not in candidate:
                continue
            if candidate and candidate != cell.text:
                # Keep this reading visibly flagged for review; Tesseract disagreed.
                cell.text = candidate
                cell.confidence = 0


def _recheck_persian_grid(
    image: QtGui.QImage, grid: OcrTable, cmd: PathLike, args: TessArgs
) -> None:
    for cell in grid.cells:
        if cell.row == 0 and cell.confidence < 40:  # noqa: PLR2004
            crop = image.copy(cell.left, cell.top, cell.width, cell.height)
            alternative = _retry_header(crop, cmd, args)
            if alternative and alternative[1] >= 70:  # noqa: PLR2004
                cell.text, cell.confidence = alternative
    _check_bold_columns(image, grid)


def recognize_grid(
    image: QtGui.QImage,
    grid: OcrTable,
    *,
    languages: str | Iterable[str],
    tesseract_bin_path: PathLike,
    tessdata_path: PathLike | str | None,
    easy_line_reader: (
        Callable[[QtGui.QImage], tuple[str, float] | None] | None
    ) = None,
) -> OcrResult:
    """Read each physical cell line by line and retain geometry if OCR fails.

    Tesseract reads Persian text well; EasyOCR (when installed) reads digits
    better. Each line is read by both and the more complete digit reading wins.
    """
    language = languages if isinstance(languages, str) else "+".join(languages)
    if sys.platform == "win32" and tessdata_path:
        tessdata_path = tesseract.get_short_path(str(tessdata_path))
    if easy_line_reader is None:
        easy_languages = _easy_languages(language)
        easy_line_reader = lambda img: easyocr_engine.read_line(  # noqa: E731
            img, languages=easy_languages
        )
    args = TessArgs(
        tessdata_path=tessdata_path,
        lang=language,
        oem=OEM.LSTM_ONLY,
        psm=PSM.SINGLE_LINE,
    )
    words = []
    for number, cell in enumerate(grid.cells, start=1):
        crop = image.copy(cell.left, cell.top, cell.width, cell.height)
        texts, confidences = [], []
        for line_number, (left, top, width, height) in enumerate(
            _split_lines(crop), start=1
        ):
            line = crop.copy(left, top, width, height)
            prepared, scale = _prepare_cell(line)
            try:
                cell_words = _read_cell_words(
                    prepared, tesseract_bin_path, args, header=cell.row == 0
                )
            except subprocess.CalledProcessError:
                # Tesseract rejects some tiny or noisy line crops; keep the cell.
                logger.debug("Tesseract failed on cell %s line %s", number, line_number)
                cell_words = []
            local = OcrResult(tess_args=args, words=cell_words, image=prepared)
            raw_tess = normalize_persian(local.text)
            cleaned_tess = _clean_persian_noise(raw_tess)
            text, confidence = _choose_line_text(cleaned_tess, easy_line_reader(line))
            if text:
                texts.append(text)
            confidences.append(confidence or local.mean_conf)
            words.extend(
                dict(
                    word,
                    left=(
                        cell.left + left + round((word["left"] - _CELL_PADDING) / scale)
                    ),
                    top=cell.top + top + round((word["top"] - _CELL_PADDING) / scale),
                    width=round(word["width"] / scale),
                    height=round(word["height"] / scale),
                    block_num=cell.row + 1,
                    par_num=number,
                    line_num=line_number,
                )
                for word in cell_words
            )
        cell.text = " ".join(texts)
        cell.confidence = sum(confidences) / len(confidences) if confidences else 0
    rtl = any(lang in {"fas", "ara", "heb"} for lang in language.split("+"))
    if "fas" in language.split("+"):
        _recheck_persian_grid(image, grid, tesseract_bin_path, args)
    text = "\n".join("\t".join(row) for row in grid.rows(rtl=rtl))
    return OcrResult(
        tess_args=args, words=words, image=image, parsed=[text], table=grid
    )
