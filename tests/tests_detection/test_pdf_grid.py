# ruff: noqa: RUF001 -- literal RTL PDF ligatures and Arabic-Indic digits.
from normcap.detection import pdf, pdf_grid


def test_visual_code_preserves_the_digit_and_separator_order():
    # The PDF emits the suffix first, but the prefix is physically on the left.
    positions = [80, 30, 40, 50, 60, 70, 10, 20]
    boxes = [(x, 10, x + 5, 18) for x in positions]
    assert pdf_grid.visual_token("Z003/1AB", boxes) == "AB003/1Z"
    assert pdf_grid.visual_token("X12", [(0, 0, 1, 1)] * 3) == "X12"
    assert pdf_grid.visual_token("۱۲۳۴۵۶۷۸", boxes) == "۱۲۳۴۵۶۷۸"


def test_implicit_word_boundary_at_ruling():
    class JoinedCells:
        def get_text_range(self):
            return ")١٠"

        def get_charbox(self, index):
            x = [108, 80, 88][index]
            return x, 158, x + 7, 166

    grid = pdf_grid.Grid([20, 100, 155, 240], [60, 90, 120, 150], False)
    words = pdf._page_words(JoinedCells(), 300, grid)
    assert [word["text"] for word in words] == [")", "١٠"]


def _rules():
    for x in (10, 340):
        yield x, 160, x + 1, 280
    for x in (85, 230, 300):
        yield x, 214, x + 1, 260
        yield x, 160, x + 1, 214
    for y in (280, 260, 214, 187):
        yield 10, y, 340, y + 1
    yield 10, 160, 230, 161
    yield 230, 160, 340, 161
    yield 10, 161, 340, 187  # A tinted row background, not a rule.


def _word(text, x, y):
    return {"text": text, "left": x, "top": y, "height": 6, "width": 8}


def test_ruled_price_list_keeps_title_multiline_header_and_empty_cell():
    grid = pdf_grid.find_grid(_rules(), 300)
    assert grid is not None
    assert grid.title
    words = [
        _word("فهرست", 280, 25),
        _word("کالا", 210, 25),
        _word("ردیف", 310, 60),
        _word("کد", 265, 50),
        _word("محصول", 265, 70),
        _word("نام کاال", 190, 60),
        _word("قیمت )لایر(", 40, 60),
        _word("1", 310, 91),
        _word("AB003/1Z", 250, 91),
        _word("کابل", 150, 91),
        _word(")بلند(", 150, 101),
        _word("12,500", 40, 91),
        _word("2", 310, 121),
        _word("0090", 250, 121),
        _word("10,000", 40, 121),
    ]
    table = pdf_grid.product_table(grid, words, 2)
    assert table is not None
    assert table.cells[0].column_span == 4
    assert table.rows(rtl=True) == [
        ["فهرست کالا", "", "", ""],
        ["ردیف", "کد محصول", "نام کالا", "قیمت (ریال)"],
        ["1", "AB003/1Z", "کابل (بلند)", "12,500"],
        ["2", "0090", "", "10,000"],
    ]
    # Do not override text/geometry fallbacks on grids without product headers.
    assert pdf_grid.product_table(grid, words[7:], 2) is None
    assert pdf_grid.find_grid([], 300) is None
