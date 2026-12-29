"""Local, native Emerald styling shared by review and progress windows."""

from pathlib import Path

from PySide6 import QtGui, QtWidgets

STYLE = """
QDialog, QWidget#processing_overlay {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
        stop:0 #081209, stop:0.57 #102b1c, stop:1 #0a1a12);
    color: #e2f4e6;
}
QLabel, QCheckBox { color: #bfdcc6; background: transparent; }
QLabel#review_heading { color: #a5ffcd; font-size: 24px; font-weight: bold; }
QFrame#review_shell {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
        stop:0 #294d3b, stop:1 #163424);
    border: 1px solid #5d9c78; border-radius: 28px;
}
QTabWidget::pane { border: 0; background: transparent; }
QTabBar::tab {
    background: #0b241a; color: #d2e8da; padding: 10px 20px;
    margin: 4px; border-radius: 11px;
}
QTabBar::tab:selected {
    color: #10321f;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #f4fbf7,stop:1 #d0e8d8);
}
QPlainTextEdit, QTextEdit, QTableWidget, QScrollArea {
    background: #e7f7ec; alternate-background-color: #d2e9d9;
    color: #10321f; border: 1px solid #87b79a; border-radius: 12px;
    selection-background-color: #1f9d63; selection-color: white;
}
QPlainTextEdit, QTextEdit { padding: 12px; }
QHeaderView::section, QTableCornerButton::section {
    background: #17492f; color: #d8f5e2; padding: 8px;
    border: 1px solid #35694b;
}
QPushButton {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #f4fbf7,stop:1 #c9e6d2);
    color: #10321f; border: 1px solid #a9d8bb;
    border-radius: 12px; padding: 9px 12px;
}
QPushButton#export_excel, QPushButton#capture_again {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2ea86f,stop:1 #1f9d63);
    color: white; border-color: #7bd8a8;
}
QPushButton:hover { border-color: #6ef5b8; background: #b9e7cd; color: #10321f; }
QPushButton:focus { border: 2px solid #6ef5b8; }
QPushButton:disabled { background: #395747; color: #8ba697; border-color: #395747; }
QProgressBar { border: 1px solid #5d9c78; border-radius: 4px; background: #0b241a; }
QProgressBar::chunk { background: #33e890; border-radius: 3px; }
QToolTip { background: #dff0e4; color: #12271a; border: 1px solid #6ef5b8; }
"""


def apply(widget: QtWidgets.QWidget) -> None:
    """Load bundled OFL fonts once and apply a scoped native stylesheet."""
    if "Vazirmatn" not in QtGui.QFontDatabase.families():
        fonts = Path(__file__).resolve().parents[1] / "resources" / "fonts"
        for path in fonts.glob("Vazirmatn-*.ttf"):
            # Windows may reject a valid font filename containing Persian letters.
            QtGui.QFontDatabase.addApplicationFontFromData(path.read_bytes())
    widget.setFont(QtGui.QFont("Vazirmatn", 10))
    widget.setStyleSheet(STYLE)
