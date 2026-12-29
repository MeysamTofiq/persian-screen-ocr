"""Offline Windows package smoke test. Never capture the desktop or edit settings."""

import json
import tempfile
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from PySide6 import QtCore, QtGui, QtWidgets

from normcap import __version__
from normcap.detection import pdf
from normcap.detection.ocr import recognize, tesseract
from normcap.detection.ocr.models import PSM
from normcap.gui.result_dialog import ResultDialog
from normcap.office import save_excel_pages, save_word
from normcap.system.info import get_resources_path


def _sample() -> QtGui.QImage:
    font = get_resources_path() / "fonts" / "Vazirmatn-Regular.ttf"
    font_id = QtGui.QFontDatabase.addApplicationFontFromData(font.read_bytes())
    families = QtGui.QFontDatabase.applicationFontFamilies(font_id)
    if not families:
        raise RuntimeError("Could not load the bundled Vazirmatn font")
    family = families[0]
    image = QtGui.QImage(820, 95, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtCore.Qt.GlobalColor.white)
    with QtGui.QPainter(image) as painter:
        face = QtGui.QFont(family)
        face.setPixelSize(24)
        painter.setFont(face)
        painter.drawText(
            image.rect(),
            QtCore.Qt.AlignmentFlag.AlignCenter,
            "برای دریافت فایل PDF به سایت مراجعه کنید",
        )
    return image


def _check_documents(folder: Path, image: QtGui.QImage, text: str) -> None:
    writer = QtGui.QPdfWriter(str(folder / "preview.pdf"))
    writer.setResolution(72)
    with QtGui.QPainter(writer) as painter:
        painter.drawImage(0, 0, image)
    del writer
    page = pdf.extract_page(folder / "preview.pdf", 0, render_scale=1)
    if page.image.isNull() or page.text_layer_used:
        raise RuntimeError("PDF rendering failed")
    save_word(folder / "test.docx", text)
    if Document(str(folder / "test.docx")).paragraphs[0].text != text:
        raise RuntimeError("Word round trip failed")
    rows = [["کد", "مبلغ"], ["0012", "۱۲٬۵۰۰"]]  # noqa: RUF001
    save_excel_pages(folder / "test.xlsx", [("Page 1", rows, True)])
    book = load_workbook(folder / "test.xlsx")
    sheet = book["Page 1"]
    if sheet["A2"].value != "0012" or sheet["B2"].value != 12_500:  # noqa: PLR2004
        raise RuntimeError("Excel round trip failed")
    book.close()


def _check_components(
    directory: Path, app: QtWidgets.QApplication
) -> dict[str, str | list[str]]:
    cmd = directory / "tesseract.exe"
    data = directory / "tessdata"
    languages = tesseract.get_languages(cmd, data)
    image = _sample()
    result = recognize.get_result_from_image(
        "fas+eng",
        image,
        cmd,
        data,
        resize_factor=2,
        padding_size=80,
        page_segmentation_mode=PSM.SINGLE_BLOCK,
    )
    text = result.text.strip()
    if "PDF" not in text or "فایل" not in text:
        raise RuntimeError(f"Mixed-language OCR failed: {text}")
    dialog = ResultDialog(text, result.words, persian=True, source_image=image)
    button = dialog.findChild(QtWidgets.QPushButton, "import_pdf")
    if (
        not button
        or "افزودن" not in button.text()
        or dialog.editor.toPlainText() != text
    ):
        raise RuntimeError("Persian review dialog failed")
    dialog.close()
    dialog.deleteLater()
    app.processEvents()
    with tempfile.TemporaryDirectory() as tmp:
        _check_documents(Path(tmp), image, text)
    return {
        "version": __version__,
        "languages": languages,
        "ocr": text,
        "checks": ["Qt", "PDF", "DOCX", "XLSX"],
    }


def check_installation(directory: Path, report: Path) -> None:
    app = QtWidgets.QApplication([])
    try:
        data = _check_components(directory, app)
    finally:
        # Release Qt's native plugins while their Python wrappers are still alive.
        # Interpreter teardown can otherwise fail intermittently on Windows.
        app.closeAllWindows()
        app.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        app.shutdown()
    with report.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False)
