"""Exercise actual OCR and exports with a generated, non-private table image."""

# ruff: noqa: S101, PLR2004, T201 -- Standalone regression check with assertions.

import argparse
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from normcap.detection.ocr import recognize
from normcap.detection.ocr.models import PSM
from normcap.gui.result_dialog import ResultDialog
from normcap.office import save_excel, save_word, table_from_words


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tesseract", type=Path, required=True)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--font-size", type=int, default=22)
    parser.add_argument("--latin-digits", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QtWidgets.QApplication([])
    font_path = (
        Path("C:/Windows/Fonts") / args.font
        if args.font
        else Path(__file__).resolve().parents[1]
        / "normcap/resources/fonts/Vazirmatn-Regular.ttf"
    )
    font_id = QtGui.QFontDatabase.addApplicationFont(str(font_path))
    if font_id < 0:
        raise RuntimeError(f"Cannot load test font: {font_path}")
    family = QtGui.QFontDatabase.applicationFontFamilies(font_id)[0]
    app.setFont(QtGui.QFont(family, 12))
    image = QtGui.QImage(1200, 340, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtCore.Qt.GlobalColor.white)
    painter = QtGui.QPainter(image)
    painter.setPen(QtCore.Qt.GlobalColor.black)
    painter.setFont(QtGui.QFont(family, args.font_size))
    rows = [
        ["کالا", "تعداد", "مبلغ"],
        ["کابل USB", "۲", "۱۲۵۰۰"],
        ["شارژر", "۳", "۴۰۰۰۰"],
    ]
    if args.latin_digits:
        rows = [
            [cell.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) for cell in row]
            for row in rows
        ]
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            rect = QtCore.QRect(800 - c * 380, 20 + r * 95, 350, 70)
            painter.drawText(
                rect,
                QtCore.Qt.AlignmentFlag.AlignRight
                | QtCore.Qt.AlignmentFlag.AlignVCenter,
                value,
            )
    painter.end()
    image.save(str(args.output / "source-table.png"))
    result = recognize.get_result_from_image(
        languages=["fas", "eng"],
        image=image,
        tesseract_bin_path=args.tesseract,
        tessdata_path=args.tesseract.parent / "tessdata",
        parse=False,
        resize_factor=2,
        padding_size=80,
        page_segmentation_mode=PSM.SINGLE_BLOCK,
    )
    table = table_from_words(result.words, rtl=True)
    (args.output / "recognized.txt").write_text(repr(table), encoding="utf-8")
    print("Recognized table:", table)
    save_excel(args.output / "captured-table.xlsx", table, rtl=True)
    save_word(args.output / "captured-text.docx", result.text)
    save_word(args.output / "captured-table.docx", "", rows=table, rtl=True)
    dialog = ResultDialog(result.text, result.words, persian=True)
    dialog.tabs.setCurrentIndex(1)
    dialog.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    dialog.show()
    app.processEvents()
    dialog.grab().save(str(args.output / "result-window.png"))
    assert len(table) == 3, table
    assert all(len(row) == 3 for row in table), table
    from openpyxl import load_workbook

    sheet = load_workbook(args.output / "captured-table.xlsx").active
    assert sheet["B2"].value == 2, sheet["B2"].value
    assert sheet["C2"].value == 12500, sheet["C2"].value
    assert sheet["B3"].value == 3, sheet["B3"].value
    assert sheet["C3"].value == 40000, sheet["C3"].value
    dialog.close()


if __name__ == "__main__":
    main()
