"""Recover missing Persian digits only when each separate glyph is recognizable."""

from functools import cache
from pathlib import Path

import cv2
import numpy as np
from PySide6 import QtGui

_ZERO = 0x06F0
_MIN_GLYPHS = 4
_MIN_HEIGHT = 24
_MAX_ERROR = 0.16
_MIN_MARGIN = 0.08
_ZERO_HEIGHT_RANGE = (0.34, 0.6)
_MIN_FULL_HEIGHT = 0.8


def _pixels(image: QtGui.QImage) -> np.ndarray:
    return np.frombuffer(image.constBits(), dtype=np.uint8).reshape(
        image.height(), image.bytesPerLine()
    )[:, : image.width()]


def _shape(mask: np.ndarray) -> tuple[np.ndarray, float]:
    height, width = mask.shape
    return cv2.resize(
        mask.astype(np.float32), (22, 32), interpolation=cv2.INTER_AREA
    ), width / height


@cache
def _references() -> list[tuple[np.ndarray, float]]:
    # Keep only arrays: a QRawFont belongs to the thread that created it.
    path = Path(__file__).resolve().parents[2] / "resources/fonts/Vazirmatn-Regular.ttf"
    font = QtGui.QRawFont(str(path), 60.0)
    if not font.isValid():
        return []
    references = []
    for i in range(10):
        glyph = font.glyphIndexesForString(chr(_ZERO + i))[0]
        image = font.alphaMapForGlyph(
            glyph, QtGui.QRawFont.AntialiasingType.PixelAntialiasing
        )
        if image.isNull():
            return []
        mask = (_pixels(image) > 115).astype(np.uint8)  # noqa: PLR2004
        x, y, w, h = cv2.boundingRect(mask)
        references.append(_shape(mask[y : y + h, x : x + w]))
    return references


def _digit(mask: np.ndarray, relative_height: float) -> str | None:
    shape, ratio = _shape(mask)
    scores = sorted(
        (float(np.abs(shape - ref).mean()) + abs(ratio - aspect) / 4, i)
        for i, (ref, aspect) in enumerate(_references())
    )
    if not scores:
        return None
    error, index = scores[0]
    if error > _MAX_ERROR or scores[1][0] - error < _MIN_MARGIN:
        return None
    if index == 0:
        if not _ZERO_HEIGHT_RANGE[0] <= relative_height <= _ZERO_HEIGHT_RANGE[1]:
            return None
    elif relative_height < _MIN_FULL_HEIGHT:
        return None
    return chr(_ZERO + index)


def recover(image: QtGui.QImage, word: dict) -> str:
    """Check short readings against the image, never adding zeros by arithmetic."""
    original = word["text"]
    if (
        not original
        or not all(_ZERO <= ord(c) < _ZERO + 10 for c in original)
        or word["height"] < _MIN_HEIGHT
        or not QtGui.QGuiApplication.instance()
    ):
        return original
    tile = image.copy(
        word["left"] - 2, word["top"] - 2, word["width"] + 4, word["height"] + 4
    )
    tile = tile.convertToFormat(QtGui.QImage.Format.Format_Grayscale8)
    mask = (_pixels(tile) < 140).astype(np.uint8)  # noqa: PLR2004
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    parts = sorted(enumerate(stats[1:], 1), key=lambda part: part[1][0])
    if len(parts) < _MIN_GLYPHS or len(parts) <= len(original):
        return original
    height = max(part[3] for _, part in parts)
    end = 0
    digits = []
    for label, (x, y, w, h, _) in parts:
        if x < end or x - end > height / 2:
            return original
        digit = _digit(labels[y : y + h, x : x + w] == label, h / height)
        if digit is None:
            return original
        if digit == chr(_ZERO) and (y < height / 5 or y + h > height):
            return original
        digits.append(digit)
        end = x + w
    # A missing dotted zero is the failure mode this check can corroborate.
    return "".join(digits) if chr(_ZERO) in digits else original
