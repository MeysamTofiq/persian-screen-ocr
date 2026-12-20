from PySide6 import QtCore, QtGui, QtWidgets

from normcap.gui.result_dialog import ResultDialog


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
    dialog.table.item(1, 0).setText("۱۲۳")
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
