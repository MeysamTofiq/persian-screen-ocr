"""Check tiny Persian numeral cells against B Titr when installed locally."""

import os
import re
import statistics
from functools import cache
from pathlib import Path

import cv2
import numpy as np
from PySide6 import QtGui

_MIN_COUNT = 6
_MAX_COUNT = 24
_MIN_HEIGHT = 7
_MAX_HEIGHT = 15
_MAX_ERROR = 0.05
_MIN_MARGIN = 0.02
_ZERO = 0x06F0


def _normalize(ink: np.ndarray) -> np.ndarray | None:
    # Center each glyph by ink mass, preserving the aspect ratio and subpixel edges.
    y, x = np.nonzero(ink > 0.1)  # noqa: PLR2004
    if not len(y):
        return None
    weights = ink[y, x]
    cx = np.average(x, weights=weights)
    cy = np.average(y, weights=weights)
    spread = np.sqrt(np.average((y - cy) ** 2, weights=weights))
    if spread == 0:
        return None
    scale = 8 / spread
    transform = np.array(
        [[scale, 0, 16 - cx * scale], [0, scale, 16 - cy * scale]], np.float32
    )
    return cv2.warpAffine(ink, transform, (32, 32))


@cache
def _references() -> list[np.ndarray]:
    # Only read an installed typeface. The font and its glyphs never enter a build.
    directory = os.getenv("WINDIR")
    if not directory:
        return []
    path = Path(directory) / "Fonts/BTitrBd.ttf"
    if not path.is_file():
        return []
    font = QtGui.QRawFont(str(path), 75.0)
    if not font.isValid():
        return []
    refs = []
    for i in range(1, 10):
        glyph = font.glyphIndexesForString(chr(_ZERO + i))[0]
        image = font.alphaMapForGlyph(
            glyph, QtGui.QRawFont.AntialiasingType.PixelAntialiasing
        )
        if image.isNull():
            return []
        alpha = np.frombuffer(image.constBits(), np.uint8).reshape(
            image.height(), image.bytesPerLine()
        )[:, : image.width()]
        ref = _normalize(alpha.astype(np.float32) / 255)
        if ref is None:
            return []
        refs.append(cv2.GaussianBlur(ref, (5, 5), 1.3))
    return refs


def _digit(tile: np.ndarray) -> str | None:
    shape = _normalize(tile)
    if shape is None:
        return None
    scores = sorted(
        (float(np.square(ref - shape).mean()), i)
        for i, ref in enumerate(_references(), 1)
    )
    if (
        not scores
        or scores[0][0] > _MAX_ERROR
        or scores[1][0] - scores[0][0] < _MIN_MARGIN
    ):
        return None
    return chr(_ZERO + scores[0][1])


def _glyph(ink: np.ndarray, box: np.ndarray, baseline: float) -> str | None:
    x, y, w, h, _ = box
    if h < _MIN_HEIGHT:
        if y + h > baseline and w < h:
            return ","
        if y + h < baseline and min(h, w) >= 3 and abs(w - h) <= 1:  # noqa: PLR2004
            return chr(_ZERO)
        return None
    return _digit(ink[y - 1 : y + h + 1, x - 1 : x + w + 1])


def _split_separator(ink: np.ndarray, box: np.ndarray, baseline: float) -> str | None:
    """Separate a low comma touching the next digit only if both shapes match."""
    x, y, w, h, _ = box
    if y + h <= baseline or w < h * 0.7:
        return None
    patch = ink[y : y + h, x : x + w]
    split = next((i for i in range(w) if patch[: h // 2, i].max() > 0.5), 0)  # noqa: PLR2004
    if split < 2 or split > w // 2:  # noqa: PLR2004
        return None
    comma = patch[:, :split]
    if comma[: h // 2].max() > 0.4 or comma[-1].max() < 0.5:  # noqa: PLR2004
        return None
    digit = _digit(ink[y - 1 : y + h, x + split - 1 : x + w + 1])
    return f",{digit}" if digit else None


def read_cell(gray: np.ndarray, *, short_label: bool = False) -> str | None:
    """Require a complete run of matching shapes, including the separator pattern."""
    if not QtGui.QGuiApplication.instance() or not _references():
        return None
    _, _, stats, _ = cv2.connectedComponentsWithStats((gray < 135).astype(np.uint8))  # noqa: PLR2004
    boxes = sorted(stats[1:], key=lambda box: box[0])
    minimum = 3 if short_label else _MIN_COUNT
    if not minimum <= len(boxes) <= _MAX_COUNT:
        return None
    full = [b for b in boxes if b[3] >= _MIN_HEIGHT]
    if not full or max(b[3] for b in full) > _MAX_HEIGHT:
        return None
    baseline = statistics.median(int(b[1] + b[3]) for b in full)
    ink = 1 - np.clip((gray.astype(np.float32) - 10) / 225, 0, 1)
    value = ""
    right = 0
    for box in boxes:
        x, y, w, _height, _area = box
        if min(x, y) < 1 or x < right or (right and x - right > _MIN_HEIGHT):
            return None
        char = _glyph(ink, box, baseline)
        if not char and "," in value and len(value.rsplit(",", 1)[1]) == 3:  # noqa: PLR2004
            char = _split_separator(ink, box, baseline)
        if not char:
            return None
        value += char
        right = x + w
    pattern = r"\d{3,}" if short_label else r"\d{1,3}(,\d{3})+|\d{6,}"
    return value if re.fullmatch(pattern, value) else None
