"""Optimizes the captured image for OCR."""

import logging
import random
from collections import Counter
from collections.abc import Iterable

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

logger = logging.getLogger(__name__)


def thicken_strokes(image: QImage, kernel_size: int = 2) -> QImage:
    """Morphological closing to thicken thin font strokes (Arial, etc.).

    Converts to grayscale, inverts so text is white, applies a small closing
    kernel to bridge gaps in thin glyphs, then inverts back. This makes
    Tesseract significantly more accurate on light/thin Persian fonts.
    """
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    ptr = gray.constBits()
    h, w, bpl = gray.height(), gray.width(), gray.bytesPerLine()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape(h, bpl)[:, :w].copy()

    _, binary = cv2.threshold(arr, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
    closed = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    result = 255 - closed

    out = QImage(result.data, w, h, result.strides[0], QImage.Format.Format_Grayscale8)
    return out.copy()


def _get_pixels(
    image: QImage, points: Iterable[tuple[int, int]]
) -> list[tuple[int, ...]]:
    pixel_size = 4  # One pixel consists of 4 values: R,G,B,A
    ptr = image.bits()
    width = image.width()

    pixel = []
    for left, top in points:
        start = (left + width * top) * pixel_size
        rgb = tuple(ptr[x] for x in range(start + 2, start - 1, -1))
        pixel.append(rgb)

    return pixel


def _identify_most_frequent_edge_color(img: QImage) -> tuple[int, ...]:
    """Heuristically find color for padding."""
    points = [(x, 0) for x in range(img.width())]  # top
    points += [(x, img.height() - 1) for x in range(img.width())]  # bottom
    points += [(0, x) for x in range(img.height())]  # left
    points += [(img.width() - 1, x) for x in range(img.height())]  # right

    # cap points as trade-off between certainty and compute
    max_sample_size = 400
    sample_size = min(len(points), max_sample_size)

    points = random.sample(points, sample_size)
    edge_pixels = _get_pixels(image=img, points=points)

    color_count = Counter(edge_pixels)
    return color_count.most_common()[0][0]


def add_padding(img: QImage, padding: int = 80) -> QImage:
    """Pad the selected part of the image.

    Tesseract is optimized for e.g. scans or documents and therefore
    works better with a certain amount of padding around the content.

    Uses the most frequent edge color as background color.
    """
    logger.debug("Pad image by %spx", padding)
    img = img.convertToFormat(QImage.Format.Format_RGB32)

    padded_img = QImage(
        img.width() + padding * 2,
        img.height() + padding * 2,
        QImage.Format.Format_RGB32,
    )

    bg_col = _identify_most_frequent_edge_color(img)
    padded_img.fill(QColor(*bg_col))

    painter = QPainter(padded_img)
    painter.drawImage(padding, padding, img)

    return padded_img


def resize_image(image: QImage, factor: float) -> QImage:
    """Resize image to get equivalent of 300dpi.

    According to various sources, it seems like tesseract performs best when with
    capital letter of height 20px-50px. => A resize factor of 2 seems reasonable.

    References:
    https://groups.google.com/g/tesseract-ocr/c/Wdh_JJwnw94/m/24JHDYQbBQAJ
    https://willus.com/blog.shtml?tesseract_accuracy
    """
    logger.debug("Scale image x%s", factor)

    return image.scaled(
        int(image.width() * factor),
        int(image.height() * factor),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def prepare_persian_capture(
    image: QImage, resize_factor: float | None, padding: int | None
) -> tuple[QImage, QImage]:
    """Prepare two aligned views, preserving fine dots in the second reading."""
    if image.isNull():
        raise ValueError("Cannot recognize an empty image.")
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    pixels = np.frombuffer(gray.constBits(), dtype=np.uint8).reshape(
        gray.height(), gray.bytesPerLine()
    )[:, : gray.width()]
    if np.median(pixels[::4, ::4]) < 128:  # noqa: PLR2004
        pixels = 255 - pixels
    if resize_factor:
        pixels = cv2.resize(
            pixels,
            None,
            fx=resize_factor,
            fy=resize_factor,
            interpolation=cv2.INTER_CUBIC,
        )
    # On dark desktops a global threshold tends to lose small, thin glyphs.
    binary = cv2.adaptiveThreshold(
        pixels, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 45, 12
    )
    smooth = cv2.GaussianBlur(pixels, (5, 5), 1)

    def to_image(view: np.ndarray) -> QImage:
        if padding:
            view = np.pad(view, padding, constant_values=int(np.median(view[::4, ::4])))
        view = np.ascontiguousarray(view)
        height, width = view.shape
        return QImage(
            view.data, width, height, view.strides[0], QImage.Format.Format_Grayscale8
        ).copy()

    return to_image(binary), to_image(smooth)


def persian_detail_view(image: QImage) -> QImage:
    """Separate dots from their surroundings for the Persian-only reading."""
    pixels = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(
        image.height(), image.bytesPerLine()
    )[:, : image.width()]
    binary = cv2.adaptiveThreshold(
        pixels, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 10
    )
    return QImage(
        binary.data,
        image.width(),
        image.height(),
        binary.strides[0],
        QImage.Format.Format_Grayscale8,
    ).copy()


def joined_ink(image: QImage, word: dict) -> bool:
    """A connected stroke spanning the box is evidence against separate digits."""
    tile = image.copy(word["left"], word["top"], word["width"], word["height"])
    pixels = np.frombuffer(tile.constBits(), dtype=np.uint8).reshape(
        tile.height(), tile.bytesPerLine()
    )[:, : tile.width()]
    _, _, stats, _ = cv2.connectedComponentsWithStats(255 - pixels)
    return any(width == tile.width() for width in stats[1:, cv2.CC_STAT_WIDTH])


def preprocess(
    image: QImage,
    resize_factor: float | None,
    padding: int | None,
    thicken: bool = False,
) -> QImage:
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    if resize_factor:
        image = resize_image(image, factor=resize_factor)
    if thicken:
        image = thicken_strokes(image)
    if padding:
        image = add_padding(image, padding=padding)
    return image
