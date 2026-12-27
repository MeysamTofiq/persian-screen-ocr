# ruff: noqa: RUF001 -- Persian numerals are intentional PDF regression inputs.

import pytest
from PySide6 import QtGui

from normcap.detection import pdf
from normcap.detection.ocr.models import OcrTable, TableCell


class FakeTextPage:
    def __init__(self, text: str) -> None:
        self.text = text

    def get_text_range(self) -> str:
        return self.text

    def get_charbox(self, index: int) -> tuple[float, float, float, float]:
        return (100 - index * 10, 700, 108 - index * 10, 720)


def test_text_layer_requires_persian_letters_not_only_persian_digits():
    assert not pdf._text_layer_is_usable("۱۲۳۴۵۶۷۸۹۰ " * 4)
    assert pdf._text_layer_is_usable("این یک متن فارسی آزمایشی است " * 2)


@pytest.mark.parametrize("control", ["\x01", "\x1c", "\x1d", "\x1e", "\x1f"])
def test_text_layer_rejects_control_character_corruption(control):
    text = "این یک متن فارسی آزمایشی است\r\n\t" * 2
    assert pdf._text_layer_is_usable(text)
    assert not pdf._text_layer_is_usable(text + control * 15)


def test_pdf_preview_keeps_colors_after_document_closes(tmp_path, qapp):
    pytest.importorskip("pypdfium2")
    path = tmp_path / "preview.pdf"
    writer = QtGui.QPdfWriter(str(path))
    writer.setResolution(72)
    painter = QtGui.QPainter(writer)
    painter.fillRect(0, 0, writer.width(), writer.height(), QtGui.QColor("red"))
    painter.end()
    del writer

    page = pdf.extract_page(path, 0, render_scale=1.0)
    assert not page.text_layer_used
    image = page.image
    assert image.pixelColor(image.width() // 2, image.height() // 2).getRgb() == (
        255,
        0,
        0,
        255,
    )


def test_page_words_keeps_text_and_converts_pdf_coordinates():
    words = pdf._page_words(FakeTextPage("سلام دنیا\n"), page_height=800)

    assert [word["text"] for word in words] == ["سلام", "دنیا"]
    assert words[0]["top"] == 80
    assert words[0]["height"] == 20
    assert words[0]["conf"] == 100.0


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("12,345,67\r\n8", "12,345,678"),
        ("۱۲٬۳۴۵", "۱۲٬۳۴۵"),
        ("0032", "0032"),
        ("۳۳0۲000۱", "۳۳0۲000۱"),
        ("10%", "10%"),
        ("12,34", None),
        ("12\n345", None),
        ("123\x1c45", None),
        ("123 متن", None),
        ("=12", None),
        ("3-24", None),
    ],
)
def test_recover_only_unambiguous_pdf_numbers(token, expected):
    assert pdf._bounded_number(token) == expected


def test_partial_pdf_text_layer_reuses_intact_numeric_cells_only():
    cells = [TableCell(0, i, i * 30, 30, 30, 30, text="OCR") for i in range(6)]
    grid = OcrTable(1, 6, cells)
    values = ["1,000", "2,000", "3,000", "4,000", "\x02bad", "0012"]

    class PartialPage(FakeTextPage):
        def get_text_bounded(self, left, bottom, right, top):
            assert bottom == 80
            assert top == 90
            assert right - left == 10
            return values[int(left / 10)]

    page = PartialPage("")
    assert pdf.grid_rows_with_numbers(grid, page, 100, 3) == [
        ["0012", "OCR", "4,000", "3,000", "2,000", "1,000"]
    ]
    values[0] = "wrong"
    assert pdf.grid_rows_with_numbers(grid, page, 100, 3) == [["OCR"] * 6]


def test_geometry_table_uses_repeated_amount_columns_in_rtl_order():
    words = []
    amounts = [
        ["۷۰۰۰۰۰", "۸۰۰۰۰۰", "۹۰۰۰۰۰", "۱۰۰۰۰۰۰"],
        ["۱۱۰۰۰۰", "۲۲۰۰۰۰", "۳۳۰۰۰۰", "۴۴۰۰۰۰"],
        ["۱۲۳۰۰۰", "۲۳۴۰۰۰", "۳۴۵۰۰۰", "۴۵۶۰۰۰"],
        ["۱۳۴۰۰۰", "۲۴۵۰۰۰", "۳۵۶۰۰۰", "۴۶۷۰۰۰"],
        ["۱۴۵۰۰۰", "۲۵۶۰۰۰", "۳۶۷۰۰۰", "۴۷۸۰۰۰"],
    ]
    for line, row in enumerate(amounts, start=1):
        words.append(
            {
                "text": f"عنوان{line}",
                "left": 500,
                "top": line * 20,
                "width": 40,
                "height": 12,
                "line_num": line,
            }
        )
        for index, text in enumerate(row):
            words.append(
                {
                    "text": text,
                    "left": 400 - index * 60,
                    "top": line * 20,
                    "width": 40,
                    "height": 12,
                    "line_num": line,
                }
            )

    result = pdf.table_rows_from_geometry(words)

    assert result is not None
    assert result[0] == ["عنوان1", "۷۰۰۰۰۰", "۸۰۰۰۰۰", "۹۰۰۰۰۰", "۱۰۰۰۰۰۰"]
    assert len(result) == 5


def test_ocr_table_uses_vertical_rows_and_discards_separator_noise():
    words = []
    for line in range(5):
        top = line * 30
        words.append(
            {"text": f"عنوان{line}", "left": 500, "top": top, "width": 40, "height": 12}
        )
        for column, text in enumerate(("100000", "200000", "300000", "400000")):
            words.append(
                {
                    "text": text,
                    "left": 400 - column * 70,
                    "top": top,
                    "width": 40,
                    "height": 12,
                }
            )
        words.append(
            {"text": "|10%", "left": 100, "top": top, "width": 40, "height": 12}
        )
        words.append({"text": "|", "left": 330, "top": top, "width": 4, "height": 12})

    result = pdf.table_rows_from_ocr_words(words)

    assert result is not None
    assert result[0] == ["عنوان0", "100000", "200000", "300000", "400000", "10%"]
    assert len(result) == 5


def test_price_list_table_keeps_numeric_columns_free_of_persian_letters():
    class FakePriceListTextPage:
        def __init__(self) -> None:
            self.text = "ردیف کد عنوان قیمت 1"
            self.cells = {
                555: "1",
                520: "30005006",
                470: "PRIDE",
                360: "عنوان محصول فارسی",
                265: "١٠",
                230: "٥٠",
                180: "4,250,000",
                130: "۲ الف",
                90: "\uf050",
            }

        def get_text_range(self) -> str:
            return self.text

        def get_charbox(self, index: int) -> tuple[float, float, float, float]:
            if self.text[index] == "1":
                return (555, 650, 560, 660)
            return (0, 0, 0, 0)

        def get_text_bounded(
            self, left: float, bottom: float, right: float, top: float
        ) -> str:
            return next(value for x, value in self.cells.items() if left <= x <= right)

    rows = pdf._price_list_table_rows(FakePriceListTextPage())

    assert rows is not None
    assert rows[1] == [
        "1",
        "30005006",
        "PRIDE",
        "عنوان محصول فارسی",
        "10",
        "50",
        "4,250,000",
        "",
        "✓",
    ]
