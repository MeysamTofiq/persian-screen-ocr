"""Detect OCR tool & language and perform OCR on selected part of image."""

import logging
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable
from dataclasses import replace
from os import PathLike
from pathlib import Path

from PySide6 import QtGui

from normcap.detection.models import DetectionResult, TextDetector, TextType
from normcap.detection.ocr import (
    enhance,
    persian,
    persian_digits,
    tesseract,
    transformer,
)
from normcap.detection.ocr.models import OEM, PSM, OcrResult, TessArgs

logger = logging.getLogger(__name__)


def _save_image_in_temp_folder(image: QtGui.QImage, postfix: str = "") -> None:
    """For debugging it can be useful to store the cropped image."""
    if logger.getEffectiveLevel() != logging.DEBUG:
        return

    temp_dir = Path(tempfile.gettempdir()) / "normcap"
    temp_dir.mkdir(exist_ok=True)

    now_str = time.strftime("%Y-%m-%d_%H-%M-%S", time.gmtime())
    file_name = f"{now_str}{postfix}.png"

    logger.debug("Save debug image as %s", temp_dir / file_name)
    image.save(str(temp_dir / file_name))


def _recheck_capture(
    words: list[dict],
    binary: QtGui.QImage,
    smooth: QtGui.QImage,
    tesseract_bin_path: PathLike,
    args: TessArgs,
) -> list[dict]:
    def read(view: QtGui.QImage, lang: str, mode: PSM) -> list[dict]:
        options = replace(args, lang=lang, psm=mode).as_list()
        try:
            return tesseract.perform_ocr(
                tesseract_bin_path, view, [*options, "-c", "textord_noise_rejrows=0"]
            )
        except subprocess.CalledProcessError:
            logger.warning("OCR recheck failed for %s", lang, exc_info=True)
            return []

    def recheck(lang: str) -> list[dict]:
        view = smooth
        if lang == "fas" and len(words) > 12:  # noqa: PLR2004
            view = enhance.persian_detail_view(smooth)
        return read(view, lang, PSM.SINGLE_BLOCK)

    def read_code(word: dict) -> str | None:
        tile = smooth.copy(
            word["left"] - 3, word["top"] - 3, word["width"] + 6, word["height"] + 6
        )
        result = read(enhance.add_padding(tile, 12), "eng", PSM.SINGLE_LINE)
        if len(result) == 1 and result[0]["conf"] >= 85:  # noqa: PLR2004
            return result[0]["text"]
        return None

    def read_persian(word: dict) -> str | None:
        tile = smooth.copy(
            word["left"] - 4, word["top"] - 4, word["width"] + 8, word["height"] + 8
        )
        result = read(enhance.add_padding(tile, 16), "fas", PSM.SINGLE_LINE)
        return result[0]["text"] if len(result) == 1 else None

    checked = persian.reconcile(
        words,
        recheck,
        read_code=read_code,
        read_persian=read_persian,
        joined=lambda w: enhance.joined_ink(binary, w),
    )
    for word in checked:
        word["text"] = persian_digits.recover(smooth, word)
    return checked


def get_result_from_image(
    languages: str | Iterable[str],
    image: QtGui.QImage,
    tesseract_bin_path: PathLike,
    tessdata_path: PathLike | str | None = None,
    *,
    parse: bool = True,
    resize_factor: float | None = None,
    padding_size: int | None = None,
    page_segmentation_mode: PSM = PSM.AUTO,
) -> OcrResult:
    """Apply OCR on selected image section."""
    language = languages if isinstance(languages, str) else "+".join(languages)
    bilingual = set(language.split("+")) == {"fas", "eng"}
    second_view = None
    if bilingual and page_segmentation_mode in (PSM.AUTO, PSM.SINGLE_BLOCK):
        image, second_view = enhance.prepare_persian_capture(
            image, resize_factor, padding_size
        )
    else:
        image = enhance.preprocess(
            image,
            resize_factor=resize_factor,
            padding=padding_size,
            thicken="fas" in language.split("+"),
        )
    _save_image_in_temp_folder(image, postfix="_enhanced")

    # TODO: Improve handling of tesseract_cmd and tessdata_path
    if sys.platform == "win32" and tessdata_path:
        tessdata_path = tesseract.get_short_path(str(tessdata_path))

    tess_args = TessArgs(
        tessdata_path=tessdata_path,
        lang=language,
        oem=OEM.DEFAULT,
        psm=page_segmentation_mode,
    )
    logger.debug(
        "Run Tesseract on image of size %s with args:\n%s",
        (image.width(), image.height()),
        tess_args,
    )
    ocr_result_data = tesseract.perform_ocr(
        tesseract_bin_path=tesseract_bin_path, image=image, args=tess_args.as_list()
    )
    if second_view is not None:
        if not ocr_result_data:
            # Tesseract's noise filter can reject a whole row of Persian dots.
            ocr_result_data = tesseract.perform_ocr(
                tesseract_bin_path=tesseract_bin_path,
                image=second_view,
                args=[*tess_args.as_list(), "-c", "textord_noise_rejrows=0"],
            )

        ocr_result_data = _recheck_capture(
            ocr_result_data, image, second_view, tesseract_bin_path, tess_args
        )
    result = OcrResult(tess_args=tess_args, words=ocr_result_data, image=image)
    logger.debug("OCR detections:\n%s", ",\n".join(str(w) for w in result.words))

    if parse:
        result = transformer.apply(result)
        logger.debug("Parsed text:\n%s", result.parsed)
    return result


def result_to_detections(result: OcrResult, *, parse: bool) -> list[DetectionResult]:
    """Expose text while retaining word coordinates for table export."""
    if not parse:
        return [
            DetectionResult(
                text=result.text,
                text_type=TextType.SINGLE_LINE,
                detector=TextDetector.OCR_RAW,
            )
        ]

    text_type = (
        TextType[result.best_scored_transformer.value]
        if result.best_scored_transformer
        else TextType.SINGLE_LINE
    )

    detections = [
        DetectionResult(
            text=s,
            text_type=text_type,
            detector=TextDetector.OCR_PARSED,
        )
        for s in result.parsed
    ]
    return detections


def get_text_from_image(
    languages: str | Iterable[str],
    image: QtGui.QImage,
    tesseract_bin_path: PathLike,
    tessdata_path: PathLike | str | None = None,
    *,
    parse: bool = True,
    resize_factor: float | None = None,
    padding_size: int | None = None,
) -> list[DetectionResult]:
    """Recognize text using the same structured result as the export workflow."""
    result = get_result_from_image(
        languages=languages,
        image=image,
        tesseract_bin_path=tesseract_bin_path,
        tessdata_path=tessdata_path,
        parse=parse,
        resize_factor=resize_factor,
        padding_size=padding_size,
    )
    return result_to_detections(result, parse=parse)
