import logging
import time
from collections.abc import Callable
from pathlib import Path

from PySide6 import QtGui

from normcap.detection import codes, ocr
from normcap.detection.models import DetectionMode, DetectionResult
from normcap.detection.ocr import table as ocr_table
from normcap.detection.ocr.models import PSM, OcrResult

logger = logging.getLogger(__name__)


def _recognize_with_grid(
    *,
    image: QtGui.QImage,
    tesseract_bin_path: Path,
    tessdata_path: Path | None,
    language: str,
    table_mode: bool,
) -> OcrResult | None:
    """Read a ruled table cell by cell, or None to use the regular OCR path."""
    if not table_mode:
        return None
    try:
        grid = ocr_table.find_grid(image)
    except Exception:  # cv2 may reject unusual images; grid detection is optional.
        logger.warning(
            "Grid detection failed, falling back to plain OCR", exc_info=True
        )
        return None
    if grid is None:
        logger.debug("No ruled grid found in capture.")
        return None
    logger.debug(
        "Ruled grid found: %s rows x %s columns, %s cells",
        grid.row_count,
        grid.column_count,
        len(grid.cells),
    )
    return ocr_table.recognize_grid(
        image,
        grid,
        languages=language,
        tesseract_bin_path=tesseract_bin_path,
        tessdata_path=tessdata_path,
    )


def detect(
    image: QtGui.QImage,
    tesseract_bin_path: Path,
    tessdata_path: Path | None,
    language: str,
    *,
    detect_mode: DetectionMode,
    parse_text: bool,
    on_ocr_result: Callable[[OcrResult], None] | None = None,
    page_segmentation_mode: PSM = PSM.AUTO,
    table_mode: bool = False,
) -> list[DetectionResult]:
    ocr_result = None
    codes_result = None

    if DetectionMode.CODES in detect_mode:
        start_time = time.time()
        codes_result = codes.detector.detect_codes(image)
        logger.debug("Code detection took %s", f"{time.time() - start_time:.4f}s")

    if codes_result:
        logger.debug("Codes detected, skipping OCR.")
        return codes_result

    if DetectionMode.TESSERACT in detect_mode:
        start_time = time.time()
        structured_result = _recognize_with_grid(
            image=image,
            tesseract_bin_path=tesseract_bin_path,
            tessdata_path=tessdata_path,
            language=language,
            table_mode=table_mode,
        ) or ocr.recognize.get_result_from_image(
            languages=language,
            image=image,
            tesseract_bin_path=tesseract_bin_path,
            tessdata_path=tessdata_path,
            parse=parse_text,
            resize_factor=2,
            padding_size=80,
            page_segmentation_mode=page_segmentation_mode,
        )
        if on_ocr_result:
            on_ocr_result(structured_result)
        ocr_result = ocr.recognize.result_to_detections(
            structured_result, parse=parse_text
        )
        logger.debug("OCR detection took %s s", f"{time.time() - start_time:.4f}.")

    if ocr_result:
        logger.debug("Text detected.")
        return ocr_result

    logger.debug("No codes or text found!")
    return []
