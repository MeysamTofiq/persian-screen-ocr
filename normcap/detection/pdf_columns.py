"""Read repeated numeric PDF columns without combining separate table sections."""

import logging
import statistics
import subprocess
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np
from PySide6 import QtGui

from normcap.detection.ocr import table, tesseract
from normcap.detection.ocr.models import OEM, PSM, TessArgs
from normcap.office import excel_value, normalize_persian

logger = logging.getLogger(__name__)
_MIN_ROWS = 5
_MIN_AMOUNTS = 4
_MAX_COLUMNS = 24
_INSET = 5
_BORDER_THRESHOLD = 120
_MARKS = str.maketrans("", "", "\u200e\u200f")


@dataclass
class _Grid:
    pixels: np.ndarray
    xs: list[int]
    bands: list[tuple[int, int]]
    vertical: np.ndarray

    def crop(self, column: int, top: int, bottom: int) -> np.ndarray | None:
        left, right = self.xs[column : column + 2]
        if not table._has_border(self.vertical.T, left, top, bottom):
            return None
        # A total can span the description and index columns.
        if not table._has_border(self.vertical.T, right, top, bottom):
            if column != len(self.xs) - 3:
                return None
            right = self.xs[-1]
        return self.pixels[
            top + _INSET : bottom - _INSET, left + _INSET : right - _INSET
        ]


def _grid(image: QtGui.QImage, numeric_count: int) -> _Grid | None:
    if image.isNull() or not _MIN_AMOUNTS < numeric_count <= _MAX_COLUMNS:
        return None
    pixels = table._grayscale(image)
    ink = cv2.threshold(pixels, _BORDER_THRESHOLD, 255, cv2.THRESH_BINARY_INV)[1]
    vertical = table._line_mask(ink, vertical=True)
    xs = table._line_positions(vertical, vertical=True)
    # Expected layout: percent, several amounts, a wide description, row number.
    if len(xs) != numeric_count + 3:
        return None
    widths = [right - left for left, right in pairwise(xs)]
    typical = statistics.median(widths[1:-2])
    if (
        min(widths) <= 2 * _INSET
        or widths[-2] < 2 * typical
        or max(widths[0], widths[-1]) >= typical
    ):
        return None
    horizontal = table._line_mask(ink, vertical=False)
    ys = table._line_positions(horizontal, vertical=False)
    bands = [
        (top, bottom)
        for top, bottom in pairwise(ys)
        if bottom - top > 2 * _INSET
        and all(table._has_border(horizontal, y, xs[0], xs[-1]) for y in (top, bottom))
        and all(table._has_border(vertical.T, x, top, bottom) for x in xs[:-2])
    ]
    if len(bands) < _MIN_ROWS:
        return None
    return _Grid(pixels, xs, bands, vertical)


def _clean(tile: np.ndarray) -> tuple[np.ndarray, bool]:
    # Headers can be white on blue, totals black on yellow, within one page.
    background = int(np.median(tile))
    light = int(tile.max()) - background > background - int(tile.min())
    gray = 255 - tile if light else tile
    cutoff = min(170, int(np.median(gray)) - 20)
    return np.where(gray > cutoff, 255, gray).astype(np.uint8), light


def _read(
    pixels: np.ndarray, cmd: Path, data: Path | None, language: str, scale: int
) -> list[dict]:
    if scale > 1:
        pixels = cv2.resize(
            pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
        )
    image = QtGui.QImage(
        pixels.data,
        pixels.shape[1],
        pixels.shape[0],
        pixels.strides[0],
        QtGui.QImage.Format.Format_Grayscale8,
    )
    args = TessArgs(data, language, OEM.DEFAULT, PSM.SINGLE_BLOCK)
    return tesseract.perform_ocr(cmd, image, args.as_list())


def _column(grid: _Grid, col: int, cmd: Path, data: Path | None) -> list[str]:
    label = col == len(grid.xs) - 3
    index = col == len(grid.xs) - 2
    scale = 2 if index else 1
    width = grid.xs[-1 if label else col + 1] - grid.xs[col] + 30
    canvas = np.full((grid.pixels.shape[0], width), 255, np.uint8)
    for top, bottom in grid.bands:
        tile = grid.crop(col, top, bottom)
        if tile is None:
            continue
        cleaned, light = _clean(tile)
        if light and not label:
            continue
        canvas[top + _INSET : bottom - _INSET, 14 : 14 + tile.shape[1]] = cleaned
    words = _read(canvas, cmd, data, "fas" if label else "eng", scale)
    return [
        normalize_persian(
            " ".join(
                w["text"]
                for w in words
                if top < (w["top"] + w["height"] / 2) / scale < bottom
            ).translate(_MARKS)
        )
        for top, bottom in grid.bands
    ]


def _amount(text: str, *, percent: bool) -> str:
    if text in {"*", "-", "—"}:
        return text
    if text.endswith(("%", "٪")) != percent or isinstance(excel_value(text), str):
        return ""
    return text


def _header(
    grid: _Grid, band: tuple[int, int], cmd: Path, data: Path | None
) -> list[str]:
    result = []
    for col in reversed(range(len(grid.xs) - 1)):
        tile = grid.crop(col, *band)
        if tile is None:
            result.append("")
            continue
        clean, _ = _clean(tile)
        rotated = clean.shape[0] > clean.shape[1]
        if rotated:
            clean = cv2.rotate(clean, cv2.ROTATE_90_CLOCKWISE)
        words = _read(
            np.pad(clean, 16, constant_values=255),
            cmd,
            data,
            "fas" if rotated else "fas+eng",
            3 if rotated and col == 0 else 2,
        )
        result.append(
            normalize_persian(" ".join(w["text"] for w in words).translate(_MARKS))
        )
    return result


def _rows(grid: _Grid, cmd: Path, data: Path | None) -> list[list[str]]:
    columns = [
        _column(grid, col, cmd, data) for col in reversed(range(len(grid.xs) - 1))
    ]
    rows = []
    for band, row in zip(grid.bands, zip(*columns, strict=True), strict=True):
        index, label, *numbers = row
        amounts = [_amount(s, percent=False) for s in numbers[:-1]]
        if sum(bool(s) for s in amounts) >= _MIN_AMOUNTS:
            rows.append(
                [
                    index if index.isdecimal() else "",
                    label,
                    *amounts,
                    _amount(numbers[-1], percent=True),
                ]
            )
        elif label and not index and not any(numbers):
            # Only use a light-on-dark header, never infer column names from prices.
            tile = grid.crop(1, *band)
            if tile is not None and _clean(tile)[1]:
                header = _header(grid, band, cmd, data)
                rows.append([header[0], label, *header[2:]])
    return rows


def _value_count(rows: list[list[str]]) -> int:
    return sum(isinstance(excel_value(s), (int, float)) for row in rows for s in row)


def boxed_caption(image: QtGui.QImage, cmd: Path, data: Path | None) -> str | None:
    """Recover light text inside a frame on an otherwise uniform cover."""
    gray = table._grayscale(image)
    background = np.median(gray[::8, ::8])
    if background >= 200 or np.mean(gray == background) < 0.8:  # noqa: PLR2004
        return None
    mask = (gray > 210).astype(np.uint8) * 255  # noqa: PLR2004
    frames = [
        (x, y, w, h)
        for x, y, w, h, area in cv2.connectedComponentsWithStats(mask)[2][1:]
        if w > 3 * h and h > 4 * _INSET and w > image.width() / 8 and area < w * h / 4
    ]
    if len(frames) != 1:
        return None
    x, y, w, h = frames[0]
    inset = max(_INSET, round(h / 12))
    tile = np.pad(
        255 - mask[y + inset : y + h - inset, x + inset : x + w - inset],
        15,
        constant_values=255,
    )
    args = TessArgs(data, "fas", OEM.DEFAULT, PSM.SINGLE_LINE)
    view = QtGui.QImage(
        tile.data,
        tile.shape[1],
        tile.shape[0],
        tile.strides[0],
        QtGui.QImage.Format.Format_Grayscale8,
    )
    try:
        words = tesseract.perform_ocr(cmd, view, args.as_list())
    except subprocess.CalledProcessError:
        logger.warning("Could not recognize PDF caption", exc_info=True)
        return None
    if len(words) < 2 or statistics.mean(w["conf"] for w in words) < 60:  # noqa: PLR2004
        return None
    return normalize_persian(" ".join(w["text"] for w in words))


def refine_amounts(
    image: QtGui.QImage, rows: list[list[str]], cmd: Path, data: Path | None
) -> list[list[str]]:
    """Require a matching numeric grid and more complete readings than page OCR."""
    if sum(bool(row and row[-1].endswith(("%", "٪"))) for row in rows) < _MIN_ROWS:
        return rows
    try:
        grid = _grid(image, len(rows[0]) - 1)
        if grid is None:
            return rows
        candidate = _rows(grid, cmd, data)
    except (cv2.error, subprocess.CalledProcessError):
        logger.warning("Column OCR failed; keeping page OCR", exc_info=True)
        return rows
    if len(candidate) < len(rows) or _value_count(
        [row[2:] for row in candidate]
    ) <= _value_count([row[1:] for row in rows]):
        return rows
    return candidate
