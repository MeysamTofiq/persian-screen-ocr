"""Optional EasyOCR recognizer for cells where Tesseract misreads digits.

EasyOCR is not a hard dependency: without it the table workflow keeps the
Tesseract text. Only the light recognizer is used, because the table grid
already provides exact cell boxes and the CRAFT detector needs far more RAM.
"""

import functools
import logging
from importlib import import_module
from typing import Protocol

import cv2
import numpy as np
from PySide6 import QtGui

logger = logging.getLogger(__name__)

_ARABIC_TO_PERSIAN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹")


def _qimage_to_array(image: QtGui.QImage) -> np.ndarray:
    gray = image.convertToFormat(QtGui.QImage.Format.Format_Grayscale8)
    return (
        np.frombuffer(gray.constBits(), dtype=np.uint8)
        .reshape(gray.height(), gray.bytesPerLine())[:, : gray.width()]
        .copy()
    )


class _LineReader(Protocol):
    def recognize(
        self, image: np.ndarray, *, horizontal_list: list[list[int]], free_list: list
    ) -> list[tuple[object, str, float]]: ...


@functools.lru_cache(maxsize=2)
def _reader(languages: tuple[str, ...]) -> _LineReader | None:
    """Load the shared recognizer once; None when unavailable or out of memory.

    A failed load is cached as None too: retrying on every cell would only
    repeat the same warning and memory spike.
    """
    try:
        torch = import_module("torch")
        torch.set_num_threads(1)  # keep the footprint small on low-memory machines
        easyocr = import_module("easyocr")

        return easyocr.Reader(
            list(languages),
            gpu=False,
            detector=False,
            recognizer=True,
            verbose=False,
        )
    except ImportError:
        logger.info("EasyOCR is not installed; using Tesseract for digits")
        return None
    except Exception:
        # Missing model files or too little RAM: keep the Tesseract reading.
        logger.warning(
            "EasyOCR unavailable; digits keep the Tesseract reading", exc_info=True
        )
        return None


def read_line(image: QtGui.QImage, *, languages: list[str]) -> tuple[str, float] | None:
    """Recognize one text line, returning (text, confidence) or None."""
    reader = _reader(tuple(languages))
    if reader is None:
        return None
    gray = _qimage_to_array(image)
    if not gray.size:
        return None
    big = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_LANCZOS4)
    _, binary = cv2.threshold(big, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    height, width = binary.shape
    try:
        outputs = reader.recognize(
            binary, horizontal_list=[[0, width, 0, height]], free_list=[]
        )
    except RuntimeError:
        logger.warning("EasyOCR inference failed", exc_info=True)
        return None
    if not outputs:
        return None
    _box, text, confidence = outputs[0]
    text = text.strip().translate(_ARABIC_TO_PERSIAN).strip("~|_`^ ")
    return text, float(confidence)
