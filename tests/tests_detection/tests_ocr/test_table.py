"""Unit tests for grid detection and OCR table reconstruction."""

import numpy as np
import pytest
from PySide6 import QtGui

from normcap.detection.ocr import table as ocr_table
from normcap.detection.ocr.models import OcrTable, TableCell


def _make_grid_image(
    rows: int,
    cols: int,
    cell_w: int = 100,
    cell_h: int = 40,
    line_thick: int = 2,
    margin: int = 10,
    merge: list[tuple[int, int, int, int]] | None = None,
) -> QtGui.QImage:
    """Create a clean ruled table image.

    merge entries are (row_start, col_start, row_end, col_end), end-exclusive,
    matching the span convention of TableCell.
    """
    h = margin * 2 + rows * cell_h + (rows + 1) * line_thick
    w = margin * 2 + cols * cell_w + (cols + 1) * line_thick
    img = np.full((h, w), 255, dtype=np.uint8)
    for r in range(rows + 1):
        y = margin + r * (cell_h + line_thick)
        img[y : y + line_thick, :] = 0
    for c in range(cols + 1):
        x = margin + c * (cell_w + line_thick)
        img[:, x : x + line_thick] = 0
    for r0, c0, r1, c1 in merge or []:
        for r in range(r0 + 1, r1):
            y = margin + r * (cell_h + line_thick)
            x0 = margin + c0 * (cell_w + line_thick) + line_thick
            x1 = margin + c1 * (cell_w + line_thick)
            img[y : y + line_thick, x0:x1] = 255
        for c in range(c0 + 1, c1):
            x = margin + c * (cell_w + line_thick)
            y0 = margin + r0 * (cell_h + line_thick) + line_thick
            y1 = margin + r1 * (cell_h + line_thick)
            img[y0:y1, x : x + line_thick] = 255
    return QtGui.QImage(img.data, w, h, w, QtGui.QImage.Format.Format_Grayscale8).copy()


def test_find_grid_basic():
    img = _make_grid_image(3, 4)
    grid = ocr_table.find_grid(img)
    assert grid is not None
    assert grid.row_count == 3
    assert grid.column_count == 4
    assert len(grid.cells) == 12
    for cell in grid.cells:
        assert cell.row_span == 1
        assert cell.column_span == 1
        assert cell.width > 0
        assert cell.height > 0


def test_find_grid_with_row_span():
    img = _make_grid_image(4, 3, merge=[(0, 0, 3, 1)])
    grid = ocr_table.find_grid(img)
    assert grid is not None
    assert grid.row_count == 4
    assert grid.column_count == 3
    merged = [c for c in grid.cells if c.row_span > 1]
    assert len(merged) == 1
    assert merged[0].row == 0
    assert merged[0].column == 0
    assert merged[0].row_span == 3
    assert merged[0].column_span == 1


def test_find_grid_with_col_span():
    img = _make_grid_image(3, 4, merge=[(1, 1, 2, 3)])
    grid = ocr_table.find_grid(img)
    assert grid is not None
    merged = [c for c in grid.cells if c.column_span > 1]
    assert len(merged) == 1
    assert merged[0].row == 1
    assert merged[0].column == 1
    assert merged[0].column_span == 2


def test_find_grid_banner_skipped():
    img = _make_grid_image(3, 4)
    banner_h = 30
    plain = img.convertToFormat(QtGui.QImage.Format.Format_Grayscale8)
    table = np.frombuffer(plain.constBits(), dtype=np.uint8).reshape(
        plain.height(), plain.bytesPerLine()
    )[:, : plain.width()]
    canvas = np.full((table.shape[0] + banner_h, table.shape[1]), 255, np.uint8)
    canvas[banner_h:] = table
    canvas[10:13, :] = 0  # full-width banner line with no internal dividers
    big = QtGui.QImage(
        canvas.data,
        canvas.shape[1],
        canvas.shape[0],
        canvas.shape[1],
        QtGui.QImage.Format.Format_Grayscale8,
    ).copy()
    grid = ocr_table.find_grid(big)
    assert grid is not None
    assert grid.row_count == 3  # banner row excluded


def test_find_grid_rejects_plain_text():
    canvas = np.full((120, 400), 255, np.uint8)
    for row in range(5):  # short strokes, like lines of text
        y = 15 + row * 20
        canvas[y : y + 3, 30:130] = 0
        canvas[y : y + 3, 180:330] = 0
    img = QtGui.QImage(
        canvas.data,
        canvas.shape[1],
        canvas.shape[0],
        canvas.shape[1],
        QtGui.QImage.Format.Format_Grayscale8,
    ).copy()
    assert ocr_table.find_grid(img) is None


def test_ocr_table_rows_rtl():
    grid = OcrTable(
        row_count=2,
        column_count=3,
        cells=[
            TableCell(0, 0, 0, 0, 10, 10, text="A"),
            TableCell(0, 1, 0, 0, 10, 10, text="B"),
            TableCell(0, 2, 0, 0, 10, 10, text="C"),
            TableCell(1, 0, 0, 0, 10, 10, text="1"),
            TableCell(1, 1, 0, 0, 10, 10, text="2"),
            TableCell(1, 2, 0, 0, 10, 10, text="3"),
        ],
    )
    assert grid.rows(rtl=False) == [["A", "B", "C"], ["1", "2", "3"]]
    assert grid.rows(rtl=True) == [["C", "B", "A"], ["3", "2", "1"]]


def test_ocr_table_rows_with_spans():
    grid = OcrTable(
        row_count=3,
        column_count=2,
        cells=[
            TableCell(0, 0, 0, 0, 10, 10, row_span=2, text="MERGED"),
            TableCell(0, 1, 0, 0, 10, 10, text="X"),
            TableCell(1, 1, 0, 0, 10, 10, text="Y"),
            TableCell(2, 0, 0, 0, 10, 10, text="Z"),
            TableCell(2, 1, 0, 0, 10, 10, text="W"),
        ],
    )
    assert grid.rows(rtl=False) == [
        ["MERGED", "X"],
        ["", "Y"],
        ["Z", "W"],
    ]


def test_digit_share():
    assert ocr_table._digit_share("۱۲۳") == 1
    assert ocr_table._digit_share("۱۲۳ ab") == 0.6
    assert ocr_table._digit_share("") == 0


@pytest.mark.parametrize(
    ("tesseract_text", "easy", "expected"),
    [
        ("متن", None, "متن"),
        ("متن", ("", 0.9), "متن"),
        ("۳۴۰", ("١٤٠٢٩٢١٥", 0.2), "۳۴۰"),  # low confidence keeps Tesseract
        ("۳۴۰", ("١٤٠٢٩٢١٥", 0.5), "١٤٠٢٩٢١٥"),  # more digits wins
        ("آینه جانبی", ("آبنه جانبی", 0.8), "آینه جانبی"),  # no digits: text keeps
        ("", ("٥١٢٢٢٠٠٠٣", 0.3), "٥١٢٢٢٠٠٠٣"),  # fills unreadable cells
        ("", ("", 0.3), ""),
    ],
)
def test_choose_line_text(tesseract_text, easy, expected):
    text, _confidence = ocr_table._choose_line_text(tesseract_text, easy)
    assert text == expected


def test_split_lines_separates_two_rows():
    canvas = np.full((60, 200), 255, np.uint8)
    canvas[10:20, 20:120] = 0  # first text line
    canvas[40:50, 20:160] = 0  # second text line
    image = QtGui.QImage(
        canvas.data, 200, 60, 200, QtGui.QImage.Format.Format_Grayscale8
    ).copy()
    lines = ocr_table._split_lines(image)
    assert len(lines) == 2
    assert lines[0][1] == 10
    assert lines[1][1] == 40
    assert lines[1][2] == 140
