# ruff: noqa: RUF001 -- Persian glyphs are intentional OCR regression inputs.

from urllib.parse import parse_qs, urlparse

import pytest
from docx import Document
from openpyxl import load_workbook

from normcap.office import (
    excel_value,
    google_search_url,
    normalize_persian,
    save_excel,
    save_excel_pages,
    save_word,
    table_from_words,
)


def word(text, x, y, width=60):
    return {"text": text, "left": x, "top": y, "width": width, "height": 20}


def test_table_keeps_empty_cells_and_rtl_column_order():
    words = [
        word("کالا", 450, 0),
        word("تعداد", 250, 0),
        word("مبلغ", 50, 0),
        word("کابل", 450, 40),
        word("USB", 390, 40, 45),
        word("۲", 250, 40),
        word("۱۲٬۵۰۰", 50, 40),
        word("شارژر", 450, 80),
        word("۴۰۰", 50, 80),
    ]
    assert table_from_words(words, rtl=True) == [
        ["کالا", "تعداد", "مبلغ"],
        ["کابل USB", "۲", "۱۲٬۵۰۰"],
        ["شارژر", "", "۴۰۰"],
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("۱۲٬۵۰۰", 12500),
        ("−۱۲٫۵", -12.5),
        ("۲۵٪", 0.25),
        ("٠٩١٢٣٤٥٦٧٨٩", "٠٩١٢٣٤٥٦٧٨٩"),
        ("0012", "0012"),
        ("1234567890123456", "1234567890123456"),
        ("12,34", "12,34"),
        ("HP-240", "HP-240"),
        ("=SUM(A1:A2)", "=SUM(A1:A2)"),
    ],
)
def test_numeric_conversion_preserves_identifiers(text, expected):
    assert excel_value(text) == expected


def test_workbook_roundtrip_numeric_types_rtl_and_literal_formula(tmp_path):
    path = tmp_path / "table.xlsx"
    save_excel(path, [["کابل USB", "۱۲٬۵۰۰", "۰۹۱۲۳۴۵۶۷۸۹", "=1+1", "۲۵٪"]], rtl=True)
    workbook = load_workbook(path)
    sheet = workbook.active
    assert sheet.sheet_view.rightToLeft
    assert sheet["B1"].value == 12500
    assert sheet["B1"].data_type == "n"
    assert sheet["C1"].value == "۰۹۱۲۳۴۵۶۷۸۹"
    assert sheet["D1"].value == "=1+1"
    assert sheet["D1"].data_type == "s"
    assert sheet["E1"].value == 0.25
    assert sheet["E1"].number_format == "0.##%"


def test_multipage_workbook_keeps_product_codes_as_text_and_prices_numeric(tmp_path):
    path = tmp_path / "pages.xlsx"
    pages = [
        (
            "Page 1",
            [
                ["ردیف", "کد محصول", "قیمت (ریال)"],
                ["1", "001230", "4,250,000"],
            ],
            True,
        ),
        ("Page 2", [["ردیف", "کد محصول"], ["2", "30005006"]], True),
    ]

    save_excel_pages(path, pages)

    workbook = load_workbook(path)
    sheet = workbook["Page 1"]
    assert sheet.sheet_view.rightToLeft
    assert sheet["B2"].value == "001230"
    assert sheet["B2"].data_type == "s"
    assert sheet["C2"].value == 4250000
    assert sheet["C2"].data_type == "n"
    assert workbook["Page 2"]["B2"].value == "30005006"


@pytest.mark.parametrize("header", ["کد محصول", "شناسه", "Product Code", "SKU"])
def test_screenshot_export_keeps_identifiers_as_text(tmp_path, header):
    path = tmp_path / "codes.xlsx"
    save_excel(path, [[header, "مبلغ"], ["۳۰۰۵۰۰۶", "۱۲۵۰۰"]], rtl=True)
    sheet = load_workbook(path).active
    assert sheet["A2"].value == "۳۰۰۵۰۰۶"
    assert sheet["A2"].data_type == "s"
    assert sheet["B2"].value == 12500


@pytest.mark.parametrize("multiple", [True, False])
def test_price_sheet_with_title_keeps_both_ids_literal(tmp_path, multiple):
    rows = [
        ["فهرست آزمایشی", "", "", "", ""],
        ["ردیف", "کد", "کد محصول", "تعداد", "قیمت"],
        ["1", "235", "AB003/1Z", "١٢", "۲۳٬۰۰۰"],
        ["2", "003", "=1+2", "۵", "12,000"],
    ]
    path = tmp_path / "items.xlsx"
    if multiple:
        save_excel_pages(path, [("Items", rows, True)])
    else:
        save_excel(path, rows, rtl=True)
    book = load_workbook(path)
    sheet = book.active
    assert sheet.sheet_view.rightToLeft
    assert str(sheet.merged_cells) == "A1:E1"
    assert sheet.freeze_panes == "A3"
    assert sheet.auto_filter.ref == "A2:E4"
    assert sheet["B3"].value == "235"
    assert sheet["C3"].value == "AB003/1Z"
    assert sheet["C3"].alignment.readingOrder == 1
    assert sheet["C4"].data_type == "s"
    assert sheet["D3"].value == 12
    assert sheet["E3"].value == 23000
    assert sheet["E3"].data_type == "n"
    book.close()


def test_docx_roundtrip_keeps_mixed_text_and_paragraph_direction(tmp_path):
    path = tmp_path / "text.docx"
    text = "مدل HP و USB در PDF ثبت شد\nEnglish text 123\nHP-240 برای چاپ آماده است"
    save_word(path, text)
    document = Document(path)
    assert "\n".join(p.text for p in document.paragraphs) == text
    assert "bidi" in document.paragraphs[0]._p.xml
    assert "bidi" not in document.paragraphs[1]._p.xml
    assert "bidi" in document.paragraphs[2]._p.xml


def test_docx_table_keeps_cells_and_direction(tmp_path):
    path = tmp_path / "table.docx"
    rows = [["کالا", "تعداد"], ["USB", "۲"]]
    save_word(path, "", rows=rows, rtl=True)
    document = Document(path)
    assert [[c.text for c in r.cells] for r in document.tables[0].rows] == rows
    assert "bidiVisual" in document.tables[0]._tbl.xml


def test_search_url_encodes_exact_unicode_query():
    text = "کابل USB & قیمت #۱۲؟"
    parsed = urlparse(google_search_url(text))
    assert parsed.netloc == "www.google.com"
    assert parse_qs(parsed.query)["q"] == [text]


def test_normalize_keeps_half_spaces_and_latin_words():
    assert normalize_persian("كابل USB مي‌رود") == "کابل USB می‌رود"


@pytest.mark.parametrize("export", [save_word, save_excel])
def test_empty_exports_fail_without_creating_file(tmp_path, export):
    path = tmp_path / "empty"
    with pytest.raises(ValueError, match="empty"):
        export(path, "" if export is save_word else [])
    assert not path.exists()
