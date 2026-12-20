from types import SimpleNamespace

import pytest
from PySide6 import QtGui, QtWidgets

from normcap.detection import ocr
from normcap.gui.result_dialog import ResultDialog
from normcap.gui.settings import Settings
from normcap.system.models import Rect


def test_debug_language_manager_is_deactivated(qapp):
    assert not qapp._DEBUG_LANGUAGE_MANAGER


def test_capture_keeps_word_geometry_and_opens_review(qapp, monkeypatch):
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
        assert recorded == {
            "psm": PSM.SINGLE_BLOCK,
            "table": [["کالا"]],
            "capture": True,
        }
    finally:
        settings.clear()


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
        qapp.settings = settings
        qapp.installed_languages = available
        qapp._sanitize_language_setting()
        assert settings.value("language") == sanitized
    finally:
        for k in settings.allKeys():
            settings.remove(k)
