from PySide6 import QtCore, QtGui, QtWidgets

from normcap.detection.ocr.models import OcrTable, TableCell
from normcap.gui.result_dialog import ResultDialog


def test_uncertain_values_remain_marked_after_reversing(qtbot):
    table = OcrTable(
        1,
        2,
        [
            TableCell(0, 0, 0, 0, 40, 20, text="123", confidence=25),
            TableCell(0, 1, 40, 0, 40, 20, text="کالا", confidence=98),
        ],
    )
    dialog = ResultDialog("کالا 123", table=table, persian=True)
    qtbot.addWidget(dialog)
    flagged = dialog.table.item(0, 1)
    normal = dialog.table.item(0, 0)
    assert flagged is not None
    assert normal is not None
    assert flagged.toolTip()
    assert not normal.toolTip()
    dialog._reverse_columns()
    assert dialog.table.item(0, 0) is flagged
    assert flagged.text() == "123"
    assert flagged.toolTip()


def test_paragraphs_use_visual_alignment_without_changing_text(qtbot):
    text = "USB برای اتصال دستگاه استفاده می‌شود.\nEnglish line\nمدل HP LaserJet Pro"
    dialog = ResultDialog(text, persian=True)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)
    document = dialog.editor.document()
    for i, rtl in enumerate([True, False, True]):
        block = document.findBlockByNumber(i)
        option = block.layout().textOption()
        assert (option.textDirection() == QtCore.Qt.LayoutDirection.RightToLeft) == rtl
        rect = block.layout().lineAt(0).naturalTextRect()
        assert (rect.x() > dialog.editor.viewport().width() / 2) == rtl
    assert dialog.editor.toPlainText() == text
    assert not document.isUndoAvailable()
    dialog._copy()
    assert QtWidgets.QApplication.clipboard().text() == text


def test_direction_follows_edits_and_undo(qtbot):
    dialog = ResultDialog("USB برای اتصال\nEnglish", persian=True)
    qtbot.addWidget(dialog)
    editor = dialog.editor
    editor.moveCursor(QtGui.QTextCursor.MoveOperation.End)
    editor.insertPlainText("\nمتن فارسی")
    assert (
        editor.document().lastBlock().textDirection()
        == QtCore.Qt.LayoutDirection.RightToLeft
    )
    editor.undo()
    assert editor.toPlainText() == "USB برای اتصال\nEnglish"
    assert (
        editor.document().lastBlock().textDirection()
        == QtCore.Qt.LayoutDirection.LeftToRight
    )


def test_import_pdf_button_keeps_edited_result_open(qtbot):
    dialog = ResultDialog("متن اولیه", persian=True)
    qtbot.addWidget(dialog)
    dialog.editor.setPlainText("متن ویرایش شده")
    dialog.show()
    button = dialog.findChild(QtWidgets.QPushButton, "import_pdf")

    assert button is not None
    assert button.isVisible()
    assert "PDF" in button.text()
    with qtbot.waitSignal(dialog.on_import_pdf):
        qtbot.mouseClick(button, QtCore.Qt.MouseButton.LeftButton)
    assert dialog.isVisible()
    assert dialog.editor.toPlainText() == "متن ویرایش شده"


def test_result_copy_and_google_use_edited_text(qtbot, monkeypatch):
    dialog = ResultDialog("متن اولیه", persian=True)
    qtbot.addWidget(dialog)
    dialog.editor.setPlainText("کابل USB & قیمت")
    qtbot.mouseClick(
        dialog.findChild(QtWidgets.QPushButton, "copy_result"),
        QtCore.Qt.MouseButton.LeftButton,
    )
    assert QtWidgets.QApplication.clipboard().text() == "کابل USB & قیمت"
    opened = []
    monkeypatch.setattr(
        QtGui.QDesktopServices, "openUrl", lambda url: opened.append(url) or True
    )
    qtbot.mouseClick(
        dialog.findChild(QtWidgets.QPushButton, "search_google"),
        QtCore.Qt.MouseButton.LeftButton,
    )
    assert len(opened) == 1
    assert (
        QtCore.QUrlQuery(opened[0]).queryItemValue("q").replace("+", " ")
        == "کابل USB & قیمت"
    )


def test_excel_export_saves_edited_cells(qtbot, monkeypatch, tmp_path):
    from openpyxl import load_workbook

    dialog = ResultDialog("کالا\nUSB", persian=True)
    qtbot.addWidget(dialog)
    cell = dialog.table.item(1, 0)
    assert cell is not None
    cell.setText("۱۲۳")
    path = tmp_path / "edited.xlsx"
    monkeypatch.setattr(
        QtWidgets.QFileDialog, "getSaveFileName", lambda *a: (str(path), "")
    )
    dialog._save_excel()
    assert load_workbook(path).active["A2"].value == 123
    assert dialog.open_button.isEnabled()


def test_save_cancel_does_not_write(qtbot, monkeypatch):
    dialog = ResultDialog("متن")
    qtbot.addWidget(dialog)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a: ("", ""))
    dialog._save_word()
    assert dialog.last_file is None
