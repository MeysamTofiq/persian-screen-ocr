"""Reconstruct simple tables and export editable, local Office documents."""

import re
import statistics
import unicodedata
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlencode

if TYPE_CHECKING:
    from openpyxl.worksheet.worksheet import Worksheet

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NUMBER = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\Z")
_EXCEL_PRECISION = 15


def normalize_persian(text: str) -> str:
    """Normalize character variants without dropping Latin words or half spaces."""
    return unicodedata.normalize("NFC", text).translate(str.maketrans("يك", "یک"))


# Post-OCR fixes for common misreadings on bold Persian fonts (B Titr, etc.)
# Applied after normalize_persian so we work with canonical codepoints.
_BTITR_FIXES = [
    # In B Titr, the digit 9 glyph closely resembles 6; Tesseract confuses them.
    # Context-aware: only fix when surrounded by other digits.
    ("6", "9"),  # handled contextually in _fix_btitr_digits
    # Comma (,) is read as zero (0) in B Titr because of its dot shape.
    # Only fix when between digits: e.g. "1,234" not "hello, world"
    # Handled contextually in _fix_btitr_comma
    # The letter چ (U+0686) is often read as ج (U+062C) because the dots merge.
    ("\u062c", "\u0686"),  # ج -> چ (contextual, see below)
]


def _fix_btitr_nine_six(text: str) -> str:
    """In B Titr font, Tesseract reads 9 as 6. Fix isolated 6s among digits."""
    result = list(text)
    for i, ch in enumerate(result):
        if ch == "6":
            before_is_digit = i > 0 and result[i - 1].isdigit()
            after_is_digit = i < len(result) - 1 and result[i + 1].isdigit()
            if before_is_digit or after_is_digit:
                result[i] = "9"
    return "".join(result)


def _fix_btitr_comma_as_zero(text: str) -> str:
    """In B Titr, comma-like separators are read as 0. Fix 0 between digits."""
    result = list(text)
    for i, ch in enumerate(result):
        if ch == "0":
            before_is_digit = i > 0 and result[i - 1].isdigit()
            after_is_digit = i < len(result) - 1 and result[i + 1].isdigit()
            if before_is_digit and after_is_digit:
                result[i] = ","
    return "".join(result)


def fix_btitr_ocr_errors(text: str) -> str:
    """Apply post-OCR corrections for bold Persian fonts like B Titr.

    Fixes three known issues:
    - Digit 9 misread as 6
    - Comma separator misread as 0
    - Letter چ misread as ج
    """
    text = _fix_btitr_nine_six(text)
    text = _fix_btitr_comma_as_zero(text)
    # For چ/ج: only replace ج with چ when it appears in a Persian word context
    # (surrounded by Persian characters), to avoid breaking Arabic text.
    chars = list(text)
    for i, ch in enumerate(chars):
        if ch == "\u062c":  # ج
            before_persian = i > 0 and "\u0600" <= chars[i - 1] <= "\u06ff"
            after_persian = i < len(chars) - 1 and "\u0600" <= chars[i + 1] <= "\u06ff"
            if before_persian or after_persian:
                chars[i] = "\u0686"  # چ
    return "".join(chars)


def is_rtl(text: str) -> bool:
    """Recognize a Persian sentence even when a Latin name comes first."""
    directions = []
    for word in text.split():
        for char in word:
            if char.isalpha():
                directions.append(unicodedata.bidirectional(char) in {"R", "AL"})
                break
    return bool(directions) and (
        directions[0] or directions.count(True) > directions.count(False)
    )


def google_search_url(text: str) -> str:
    if not text.strip():
        raise ValueError("Search text is empty.")
    return "https://www.google.com/search?" + urlencode({"q": text.strip()})


def _group_rows(words: list[dict]) -> list[list[dict]]:
    rows: list[list[dict]] = []
    for word in sorted(words, key=lambda w: w["top"] + w["height"] / 2):
        center = word["top"] + word["height"] / 2
        if rows:
            row = rows[-1]
            row_center = statistics.median(w["top"] + w["height"] / 2 for w in row)
            tolerance = statistics.median(w["height"] for w in row) * 0.6
            if abs(center - row_center) <= max(tolerance, word["height"] * 0.6):
                row.append(word)
                continue
        rows.append([word])
    return rows


def _row_cells(row: list[dict]) -> list[list[dict]]:
    ordered = sorted(row, key=lambda w: w["left"])
    char_width = statistics.median(w["width"] / max(len(w["text"]), 1) for w in row)
    gap_threshold = max(char_width * 2.5, statistics.median(w["height"] for w in row))
    cells: list[list[dict]] = [[ordered[0]]]
    for previous, word in pairwise(ordered):
        gap = word["left"] - (previous["left"] + previous["width"])
        if gap > gap_threshold:
            cells.append([])
        cells[-1].append(word)
    return cells


def table_from_words(words: list[dict], *, rtl: bool = False) -> list[list[str]]:
    """Infer aligned columns from word boxes, preserving empty cells.

    Suitable for simple tables with visible gaps and one text line per row.
    The result is a draft: merged cells and wrapped rows need manual review.
    OCR reading order within a cell is retained instead of reversing characters.
    """
    indexed = [
        dict(w, source_index=i) for i, w in enumerate(words) if w["text"].strip()
    ]
    if not indexed:
        return []
    rows = _group_rows(indexed)
    segmented = [_row_cells(row) for row in rows]
    template = max(segmented, key=len)
    boundaries = [
        (max(w["left"] + w["width"] for w in left) + min(w["left"] for w in right)) / 2
        for left, right in pairwise(template)
    ]
    result = []
    for row in rows:
        cells: list[list[dict]] = [[] for _ in range(len(boundaries) + 1)]
        for word in row:
            center = word["left"] + word["width"] / 2
            column = sum(center > boundary for boundary in boundaries)
            cells[column].append(word)
        values = [
            normalize_persian(
                " ".join(
                    w["text"] for w in sorted(cell, key=lambda w: w["source_index"])
                )
            )
            for cell in cells
        ]
        result.append(values[::-1] if rtl else values)
    return result


def excel_value(text: str) -> str | int | float:
    """Convert unambiguous numbers; preserve identifiers and Excel precision."""
    value = text.strip().translate(_DIGITS)
    value = value.replace("\u066c", ",").replace("\u066b", ".").replace("\u2212", "-")
    percent = value.endswith(("%", "٪"))
    number = value[:-1].strip() if percent else value
    if not _NUMBER.fullmatch(number):
        return text
    plain = number.replace(",", "")
    unsigned = plain.lstrip("+-")
    integer = unsigned.split(".")[0]
    if len(integer) > 1 and integer.startswith("0"):
        return text
    if len(unsigned.replace(".", "")) > _EXCEL_PRECISION:
        return text
    if percent:
        return float(plain) / 100
    return float(plain) if "." in plain else int(plain)


def _identifier_columns(headers: list[str]) -> set[int]:
    return {
        i
        for i, header in enumerate(headers, start=1)
        if re.search(r"\b(?:کد|شناسه|code|id|sku)\b", normalize_persian(header), re.I)
    }


def _header_row(rows: list[list[str]]) -> int:
    """Account for a full-width title above a product table's column labels."""
    if (
        len(rows) > 2  # noqa: PLR2004
        and rows[0]
        and rows[0][0].strip()
        and not any(value.strip() for value in rows[0][1:])
        and _identifier_columns(rows[1])
        and sum(bool(value.strip()) for value in rows[1]) >= 3  # noqa: PLR2004
    ):
        return 2
    return 1


def save_excel(path: Path, rows: list[list[str]], *, rtl: bool = False) -> None:
    """Write a real workbook with typed numbers and literal untrusted strings."""
    if not rows or not any(any(cell.strip() for cell in row) for row in rows):
        raise ValueError("The table is empty.")
    save_excel_pages(path, [("OCR", rows, rtl)])


def _write_sheet(sheet: "Worksheet", rows: list[list[str]], *, rtl: bool) -> None:
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    sheet.sheet_view.rightToLeft = rtl
    header = _header_row(rows)
    sheet.freeze_panes = f"A{header + 1}"
    identifier_columns = _identifier_columns(rows[header - 1])
    has_filter = bool(identifier_columns) and len(rows) > header
    for row_index, row in enumerate(rows, start=1):
        heading = has_filter and row_index <= header
        for column, text in enumerate(row, start=1):
            is_code = column in identifier_columns and row_index > header
            value = text if is_code or heading else excel_value(text)
            cell = sheet.cell(row_index, column, value)
            if isinstance(value, str):
                # An OCR string starting with '=' must never become a formula.
                cell.data_type = "s"
                if is_code:
                    cell.number_format = "@"
            elif text.strip().endswith(("%", "٪")):
                cell.number_format = "0.##%"
            elif isinstance(value, int):
                cell.number_format = "#,##0"
            cell.font = Font(name="Arial", size=11, bold=heading)
            cell.alignment = Alignment(
                horizontal="right" if rtl else "left",
                vertical="top",
                wrap_text=True,
                readingOrder=2 if rtl and not is_code else 1,
            )
    if header > 1:
        sheet.merge_cells(
            start_row=1, end_row=1, start_column=1, end_column=sheet.max_column
        )
        sheet["A1"].alignment = Alignment(
            horizontal="center", readingOrder=2 if rtl else 1
        )
    if has_filter:
        right = get_column_letter(sheet.max_column)
        sheet.auto_filter.ref = f"A{header}:{right}{sheet.max_row}"
    for column in range(1, sheet.max_column + 1):
        width = max(
            len(row[column - 1]) if len(row) >= column else 0
            for row in rows[header - 1 :]
        )
        sheet.column_dimensions[get_column_letter(column)].width = min(
            60, max(12, width + (6 if has_filter else 3))
        )


def save_excel_pages(
    path: Path, pages: list[tuple[str, list[list[str]], bool]]
) -> None:
    """Write one editable worksheet per PDF page."""
    from openpyxl import Workbook

    nonempty_pages = [
        (name, rows, rtl)
        for name, rows, rtl in pages
        if rows and any(any(cell.strip() for cell in row) for row in rows)
    ]
    if not nonempty_pages:
        raise ValueError("The PDF contains no extractable text or table.")

    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows, rtl in nonempty_pages:
        sheet = workbook.create_sheet(title=name[:31])
        _write_sheet(sheet, rows, rtl=rtl)
    workbook.save(path)


def save_word(
    path: Path, text: str, *, rows: list[list[str]] | None = None, rtl: bool = False
) -> None:
    """Save Unicode text as editable DOCX with per-paragraph writing direction."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    if not text.strip() and not rows:
        raise ValueError("The text is empty.")
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(12)
    for line in [] if rows is not None else text.splitlines():
        paragraph = document.add_paragraph()
        if is_rtl(line):
            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            bidi = OxmlElement("w:bidi")
            bidi.set(qn("w:val"), "1")
            paragraph._p.get_or_add_pPr().append(bidi)
        paragraph.add_run(line)
    if rows:
        table = document.add_table(rows=0, cols=max(map(len, rows)))
        table.style = "Table Grid"
        if rtl:
            bidi = OxmlElement("w:bidiVisual")
            table._tbl.tblPr.append(bidi)
        for row in rows:
            cells = table.add_row().cells
            for cell, value in zip(cells, row, strict=False):
                cell.text = value
                if rtl:
                    paragraph = cell.paragraphs[0]
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    bidi = OxmlElement("w:bidi")
                    paragraph._p.get_or_add_pPr().append(bidi)
    document.save(str(path))
