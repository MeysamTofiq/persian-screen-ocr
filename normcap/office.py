"""Reconstruct simple tables and export editable, local Office documents."""

import re
import statistics
import unicodedata
from itertools import pairwise
from pathlib import Path
from urllib.parse import urlencode

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NUMBER = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\Z")
_EXCEL_PRECISION = 15


def normalize_persian(text: str) -> str:
    """Normalize character variants without dropping Latin words or half spaces."""
    return unicodedata.normalize("NFC", text).translate(str.maketrans("يك", "یک"))


def is_rtl(text: str) -> bool:
    """Use the first strong character, keeping digits and punctuation neutral."""
    for char in text:
        direction = unicodedata.bidirectional(char)
        if direction in {"R", "AL"}:
            return True
        if direction == "L":
            return False
    return False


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


def save_excel(path: Path, rows: list[list[str]], *, rtl: bool = False) -> None:
    """Write a real workbook with typed numbers and literal untrusted strings."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    if not rows or not any(any(cell.strip() for cell in row) for row in rows):
        raise ValueError("The table is empty.")
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "OCR"
    sheet.sheet_view.rightToLeft = rtl
    sheet.freeze_panes = "A2"
    for row_index, row in enumerate(rows, start=1):
        for column, text in enumerate(row, start=1):
            value = excel_value(text)
            cell = sheet.cell(row_index, column, value)
            if isinstance(value, str):
                # An OCR string starting with '=' must never become a formula.
                cell.data_type = "s"
            elif text.strip().endswith(("%", "٪")):
                cell.number_format = "0.##%"
            cell.font = Font(name="Arial", size=11)
            cell.alignment = Alignment(
                horizontal="right" if rtl else "left",
                vertical="top",
                wrap_text=True,
                readingOrder=2 if rtl else 1,
            )
    for column in range(1, sheet.max_column + 1):
        width = max(
            len(str(row[column - 1])) if len(row) >= column else 0 for row in rows
        )
        sheet.column_dimensions[get_column_letter(column)].width = min(
            60, max(12, width + 3)
        )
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
    document.save(path)
