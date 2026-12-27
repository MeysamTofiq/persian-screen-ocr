from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6 import QtCore, QtGui, QtWidgets

from normcap.detection import ocr, pdf
from normcap.gui import application
from normcap.gui.application import _pdf_text_rows
from normcap.gui.result_dialog import ResultDialog
from normcap.gui.settings import Settings
from normcap.system.models import Rect


def test_debug_language_manager_is_deactivated(qapp):
    assert not qapp._DEBUG_LANGUAGE_MANAGER


def test_gui_tests_do_not_use_live_application_settings(qapp):
    live_settings = QtCore.QSettings("normcap", "settings")

    assert qapp.settings.fileName() != live_settings.fileName()
    assert qapp.settings.organizationName() == "normcap_tests"


def test_first_capture_menu_sees_discovered_languages(qapp, monkeypatch):
    languages = ["eng"]
    monkeypatch.setattr(qapp, "installed_languages", languages)
    monkeypatch.setattr(ocr.tesseract, "get_languages", lambda **kw: ["eng", "fas"])
    monkeypatch.setattr(qapp, "_sanitize_language_setting", lambda: None)
    qapp._update_installed_languages()
    assert languages == ["eng", "fas"]


def test_tray_pdf_import_opens_picker_before_conversion(qapp, monkeypatch):
    events = []
    monkeypatch.setattr(qapp, "_close_windows", lambda: events.append("close_capture"))

    def choose_file(*args):
        events.append("choose_pdf")
        assert args[3] == "PDF files (*.pdf)"
        return "", ""

    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", choose_file)
    action = qapp.tray.tray_menu.findChild(QtGui.QAction, "import_pdf")

    assert action.isVisible()
    action.trigger()

    assert events == ["close_capture", "choose_pdf"]


def test_tray_pdf_import_stays_available_without_capture(qapp):
    tray = qapp.tray
    previous = tray.keep_in_tray
    try:
        tray.apply_setting_change("tray", False)
        tray._update_context_menu_entries()

        assert not tray.capture_action.isVisible()
        assert tray.import_pdf_action.isVisible()
        assert tray.import_pdf_action.isEnabled()
    finally:
        tray.apply_setting_change("tray", previous)


def test_pdf_import_cancel_preserves_review_and_parents_picker(
    qapp, qtbot, monkeypatch
):
    review = ResultDialog("متن ویرایش شده", persian=True)
    qtbot.addWidget(review)
    review.show()
    calls = []

    def choose_file(parent, *args):
        calls.append(parent)
        return "", ""

    monkeypatch.setattr(qapp, "activeModalWidget", lambda: review)
    monkeypatch.setattr(qapp, "_close_windows", lambda: None)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", choose_file)
    review.on_import_pdf.connect(qapp._convert_pdf_to_excel)
    button = review.findChild(QtWidgets.QPushButton, "import_pdf")
    assert button is not None
    button.click()

    assert calls == [review]
    assert review.isVisible()
    assert review.editor.toPlainText() == "متن ویرایش شده"


def test_pdf_import_chooses_output_and_starts_worker(qapp, monkeypatch, tmp_path):
    events = []
    source = tmp_path / "sample.pdf"
    output = tmp_path / "converted.xlsx"

    class Worker(QtCore.QObject):
        progress = QtCore.Signal(int, int)
        finished = QtCore.Signal(object)
        failed = QtCore.Signal(str)

        def __init__(self, *args):
            super().__init__()
            events.append(args)

        def start(self):
            events.append("started")

    monkeypatch.setattr(qapp, "_close_windows", lambda: None)
    monkeypatch.setattr(
        QtWidgets.QFileDialog, "getOpenFileName", lambda *a: (str(source), "")
    )
    monkeypatch.setattr(
        QtWidgets.QFileDialog, "getSaveFileName", lambda *a: (str(output), "")
    )
    monkeypatch.setattr(application, "PdfExcelWorker", Worker)
    monkeypatch.setattr(
        application.info, "get_tesseract_bin_path", lambda **kw: Path("tesseract.exe")
    )
    monkeypatch.setattr(
        application.info, "get_tessdata_path", lambda **kw: Path("tessdata")
    )
    monkeypatch.setattr(
        application.ProcessingOverlay, "show_near_tray", lambda self: None
    )

    qapp._convert_pdf_to_excel()

    assert qapp._pdf_excel_output_path == output
    assert events[0][0] == str(source)
    assert events[0][1:3] == (Path("tesseract.exe"), Path("tessdata"))
    assert events[-1] == "started"
    qapp._close_processing_overlay()


def test_capture_keeps_word_geometry_and_opens_review(qapp, qtbot, monkeypatch):
    from normcap.detection import detector
    from normcap.detection.models import DetectionResult, TextDetector, TextType
    from normcap.detection.ocr.models import PSM

    words = [{"text": "کالا", "left": 10, "top": 10, "width": 40, "height": 20}]
    recorded = {}

    def detect(**kwargs):
        recorded["psm"] = kwargs["page_segmentation_mode"]
        kwargs["on_ocr_result"](SimpleNamespace(words=words))
        return [DetectionResult("کالا", TextType.SINGLE_LINE, TextDetector.OCR_RAW)]

    def review(dialog):
        recorded["table"] = dialog.table_rows()
        return ResultDialog.CAPTURE_AGAIN

    settings = Settings(organization="normcap_REVIEW_TEST")
    settings.setValue("language", ["fas", "eng"])
    settings.setValue("notification", False)
    settings.setValue("show-result", True)
    settings.setValue("table-mode", True)
    image = QtGui.QImage(120, 60, QtGui.QImage.Format.Format_RGB32)
    image.fill("white")
    monkeypatch.setattr(qapp, "settings", settings)
    monkeypatch.setattr(qapp, "display_screens", [SimpleNamespace(screenshot=image)])
    monkeypatch.setattr(qapp, "_copy_to_clipboard", lambda **kw: None)
    monkeypatch.setattr(
        qapp, "_show_windows", lambda **kw: recorded.update(capture=True)
    )
    monkeypatch.setattr(detector, "detect", detect)
    monkeypatch.setattr(ResultDialog, "exec", review)
    try:
        qapp._run_detection(Rect(0, 0, 100, 50), 0)
        qtbot.waitUntil(lambda: recorded.get("capture", False), timeout=5000)
        assert recorded == {
            "psm": PSM.SINGLE_BLOCK,
            "table": [["کالا"]],
            "capture": True,
        }
    finally:
        settings.clear()


def test_pdf_text_rows_keeps_non_tabular_paragraphs_in_one_column():
    image = QtGui.QImage(10, 10, QtGui.QImage.Format.Format_RGB32)
    data = pdf.PdfPageData(
        text="بند اول با متن فارسی\nEnglish paragraph with 123",
        words=[
            {"text": "بند", "left": 400, "top": 0, "width": 30, "height": 12},
            {"text": "اول", "left": 360, "top": 0, "width": 25, "height": 12},
            {"text": "English", "left": 10, "top": 20, "width": 45, "height": 12},
            {"text": "paragraph", "left": 65, "top": 20, "width": 60, "height": 12},
            {"text": "123", "left": 130, "top": 20, "width": 20, "height": 12},
        ],
        image=image,
        text_layer_used=True,
    )

    assert _pdf_text_rows(data, rtl=True) == [
        ["بند اول با متن فارسی"],
        ["English paragraph with 123"],
    ]


def test_capture_reports_engine_failure(qapp, monkeypatch):
    messages = []

    def fail(*args):
        raise OSError("engine missing")

    monkeypatch.setattr(qapp, "_process_capture", fail)
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "warning", lambda *args: messages.append(args)
    )
    monkeypatch.setattr(qapp, "_minimize_to_tray_or_exit", lambda **kwargs: None)
    qapp._run_detection(Rect(0, 0, 100, 50), 0)
    assert len(messages) == 1


@pytest.mark.parametrize(
    ("active", "available", "sanitized"),
    [
        ("eng", ["eng"], ["eng"]),
        (["eng"], ["deu"], ["deu"]),
        (["eng"], ["afr", "eng"], ["eng"]),
        (["eng"], ["afr", "deu"], ["afr"]),
        (["deu", "eng"], ["afr", "deu"], ["deu"]),
        (["afr", "deu", "eng"], ["afr", "ben", "deu"], ["afr", "deu"]),
    ],
)
def test_sanitize_active_language(qapp, monkeypatch, active, available, sanitized):
    monkeypatch.setattr(ocr.tesseract, "get_languages", lambda **kwargs: available)
    settings = Settings(organization="normcap_TEST")
    try:
        settings.setValue("language", active)
        monkeypatch.setattr(qapp, "settings", settings)
        monkeypatch.setattr(qapp, "installed_languages", available)
        qapp._sanitize_language_setting()
        assert settings.value("language") == sanitized
    finally:
        for k in settings.allKeys():
            settings.remove(k)
