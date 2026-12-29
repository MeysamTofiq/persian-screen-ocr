"""Extract usable PDF text and page images without sending good text to OCR."""

import re
import statistics
from bisect import bisect_right
from dataclasses import dataclass
from importlib import import_module
from os import PathLike
from pathlib import Path
from types import ModuleType
from typing import Protocol

from PySide6 import QtGui

from normcap.detection import pdf_grid
from normcap.detection.ocr.models import OcrTable

_MIN_TEXT_LENGTH = 20
_MIN_RTL_LETTERS = 3
_CONTROL_CHARACTER_LIMIT = 32
_MAX_CONTROL_CHARACTER_SHARE = 0.02


class _TextPage(Protocol):
    def get_text_range(self) -> str: ...

    def get_charbox(self, index: int, /) -> tuple[float, float, float, float]: ...


class _GridPage(_TextPage, Protocol):
    def get_text_bounded(
        self, left: float, bottom: float, right: float, top: float, /
    ) -> str: ...


class GridSource(Protocol):
    """Subset of an optional PDFium page needed for numeric extraction."""

    def get_height(self) -> float: ...

    def get_rotation(self) -> int: ...

    def get_textpage(self) -> _GridPage: ...


@dataclass
class PdfPageData:
    """Text, word geometry and a preview image for one PDF page."""

    text: str
    words: list[dict]
    image: QtGui.QImage
    text_layer_used: bool
    table: OcrTable | None = None
    table_rows: list[list[str]] | None = None


def _text_layer_is_usable(text: str, *, require_rtl: bool = True) -> bool:
    visible = [char for char in text if not char.isspace()]
    if len(visible) < _MIN_TEXT_LENGTH:
        return False
    rtl_letters = [
        char
        for char in visible
        if "\u0600" <= char <= "\u06ff"
        and not ("\u0660" <= char <= "\u0669")
        and not ("\u06f0" <= char <= "\u06f9")
    ]
    # Python treats U+001C through U+001F as whitespace. Count them before filtering.
    control_count = sum(
        ord(char) < _CONTROL_CHARACTER_LIMIT and char not in "\r\n\t" for char in text
    )
    if require_rtl and len(rtl_letters) < _MIN_RTL_LETTERS:
        return False
    return control_count / len(visible) < _MAX_CONTROL_CHARACTER_SHARE


def _page_words(
    text_page: _TextPage, page_height: float, grid: pdf_grid.Grid | None = None
) -> list[dict]:
    text = text_page.get_text_range()
    words: list[dict] = []
    chars: list[str] = []
    boxes: list[tuple[float, float, float, float]] = []
    line_number = 1

    def flush() -> None:
        nonlocal chars, boxes
        if not chars:
            return
        left = min(box[0] for box in boxes)
        right = max(box[2] for box in boxes)
        top_pdf = max(box[3] for box in boxes)
        bottom_pdf = min(box[1] for box in boxes)
        token = "".join(chars)
        words.append(
            {
                "text": pdf_grid.visual_token(token, boxes) if grid else token,
                "left": round(left),
                "top": round(page_height - top_pdf),
                "width": max(1, round(right - left)),
                "height": max(1, round(top_pdf - bottom_pdf)),
                "conf": 100.0,
                "block_num": 1,
                "par_num": 1,
                "line_num": line_number,
            }
        )
        chars, boxes = [], []

    column = None
    for index, char in enumerate(text):
        if char in "\r\n":
            flush()
            if char == "\n":
                line_number += 1
            continue
        if char.isspace():
            flush()
            continue
        box = text_page.get_charbox(index)
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        if grid:
            # An adjacent description and quantity can have no PDF whitespace.
            current = bisect_right(grid.xs, (box[0] + box[2]) / 2)
            y = page_height - (box[1] + box[3]) / 2
            if column != current and grid.ys[int(grid.title)] <= y < grid.ys[-1]:
                flush()
            column = current
        chars.append(char)
        boxes.append(box)
    flush()
    return words


_PRICE_LIST_COLUMNS = (
    (548, 575),
    (497, 548),
    (445, 497),
    (280, 445),
    (250, 280),
    (210, 250),
    (150, 210),
    (110, 150),
    (80, 110),
)
_PRICE_LIST_HEADERS = [
    "ردیف",
    "کد محصول",
    "نام خودرو",
    "عنوان محصول",
    "تعداد در بسته",
    "تعداد در کارتن مادر",
    "قیمت (ریال)",
    "گروه کالا",
    "تغییر قیمت جدید",
]
_PRICE_LIST_NUMERIC_COLUMNS = {0, 4, 5, 6, 7}
_DIGIT_TRANSLATION = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_PRICE_LIST_ROW_TOP = 690
_PRICE_LIST_ROW_BOTTOM = 25
_PRICE_LIST_ANCHOR_X = 548
_PRICE_LIST_ROW_TOLERANCE = 4
_PDF_TABLE_COLUMN_TOLERANCE = 18
_PDF_TABLE_MIN_NUMERIC_ROWS = 5
_PDF_MIN_NUMBER_DIGITS = 4
_PDF_OCR_ROW_TOLERANCE = 28
_PDF_OCR_COLUMN_TOLERANCE = 35
_PDF_OCR_MIN_ROW_VALUES = 4
_PDF_NUMERIC_CHARS = set(
    "0123456789\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u066c,\u066b.%+-"
)


def _numeric_cell_text(value: str) -> str:
    """Keep only a clean numeric token in columns that are numeric by design."""
    normalized = value.translate(_DIGIT_TRANSLATION).replace("٬", ",").strip()
    if not normalized:
        return ""
    if any(char not in "0123456789,.+- " for char in normalized):
        return ""
    return "".join(normalized.split())


def _price_list_table_rows(text_page: _GridPage) -> list[list[str]] | None:
    """Extract a recurring Persian price-list grid from its text geometry."""
    text = text_page.get_text_range()
    if not all(label in text for label in ("ردیف", "کد", "عنوان", "قیمت")):
        return None

    anchors: list[tuple[str, float]] = []
    for index, char in enumerate(text):
        if not char.isdigit():
            continue
        x0, y0, x1, y1 = text_page.get_charbox(index)
        center_y = (y0 + y1) / 2
        if (
            x0 >= _PRICE_LIST_ANCHOR_X
            and _PRICE_LIST_ROW_BOTTOM < center_y < _PRICE_LIST_ROW_TOP
            and x1 > x0
            and y1 > y0
        ):
            anchors.append((char, center_y))

    bands: list[list[tuple[str, float]]] = []
    for anchor in sorted(anchors, key=lambda item: -item[1]):
        if (
            bands
            and abs(statistics.mean(item[1] for item in bands[-1]) - anchor[1])
            < _PRICE_LIST_ROW_TOLERANCE
        ):
            bands[-1].append(anchor)
        else:
            bands.append([anchor])
    centers = [statistics.mean(item[1] for item in band) for band in bands]
    rows = [_PRICE_LIST_HEADERS]
    for index, center_y in enumerate(centers):
        top = (centers[index - 1] + center_y) / 2 if index else _PRICE_LIST_ROW_TOP
        bottom = (
            (centers[index + 1] + center_y) / 2
            if index + 1 < len(centers)
            else _PRICE_LIST_ROW_BOTTOM
        )
        values = [
            " ".join(
                text_page.get_text_bounded(left, bottom, right, top)
                .replace("\r", " ")
                .replace("\n", " ")
                .replace("\uf050", "✓")
                .split()
            )
            for left, right in _PRICE_LIST_COLUMNS
        ]
        if values[0].isdigit():
            for column in _PRICE_LIST_NUMERIC_COLUMNS:
                values[column] = _numeric_cell_text(values[column])
            rows.append(values)
    return rows if len(rows) > 1 else None


def table_rows_from_geometry(words: list[dict]) -> list[list[str]] | None:
    """Rebuild aligned PDF tables from repeated numeric column coordinates."""
    by_line: dict[int, list[dict]] = {}
    for word in words:
        if word["text"].strip():
            by_line.setdefault(word["line_num"], []).append(word)
    numeric_rows = {
        line: [
            word
            for word in row
            if set(word["text"].strip()) <= _PDF_NUMERIC_CHARS
            and sum(char.isdigit() for char in word["text"]) >= _PDF_MIN_NUMBER_DIGITS
        ]
        for line, row in by_line.items()
    }
    profiles = {
        line: sorted((word["left"] + word["width"] / 2 for word in row), reverse=True)
        for line, row in numeric_rows.items()
        if row
    }
    if len(profiles) < _PDF_TABLE_MIN_NUMERIC_ROWS:
        return None

    main_profile = max(profiles.values(), key=len)
    if len(main_profile) < _PDF_MIN_NUMBER_DIGITS:
        return None

    def matched_main_columns(profile: list[float]) -> int:
        return sum(
            any(
                abs(center - main_center) <= _PDF_TABLE_COLUMN_TOLERANCE
                for main_center in main_profile
            )
            for center in profile
        )

    rows = []
    for line in sorted(by_line):
        nearest_profile_line = min(
            profiles, key=lambda candidate: abs(candidate - line)
        )
        profile = profiles.get(line, profiles[nearest_profile_line])
        use_main_profile = matched_main_columns(profile) >= min(3, len(profile))
        centers = main_profile if use_main_profile else profile
        label_boundary = centers[0] + _PDF_TABLE_COLUMN_TOLERANCE * 2
        cells = [[] for _ in range(len(centers) + 1)]
        for word in by_line[line]:
            center = word["left"] + word["width"] / 2
            if center > label_boundary and word not in numeric_rows[line]:
                column = 0
            else:
                column = (
                    min(
                        range(len(centers)),
                        key=lambda index: abs(center - centers[index]),
                    )
                    + 1
                )
            cells[column].append(word)
        rows.append(
            [
                " ".join(
                    word["text"]
                    for word in sorted(
                        cell, key=lambda item: item["left"], reverse=True
                    )
                )
                for cell in cells
            ]
        )
    return rows


def table_rows_from_ocr_words(words: list[dict]) -> list[list[str]] | None:
    """Align OCR amounts by their image coordinates when PDF text is unusable."""
    numeric_rows = _group_ocr_numeric_rows(words)
    if sum(len(row) >= _PDF_OCR_MIN_ROW_VALUES for row in numeric_rows) < (
        _PDF_TABLE_MIN_NUMERIC_ROWS
    ):
        return None

    column_centers = _ocr_numeric_column_centers(numeric_rows)
    if len(column_centers) < _PDF_OCR_MIN_ROW_VALUES:
        return None
    percent_column = _ocr_percent_column(numeric_rows, column_centers)
    rows = [
        cells
        for numeric_row in numeric_rows
        if (cells := _ocr_row_cells(words, numeric_row, column_centers, percent_column))
        is not None
    ]
    return rows if len(rows) >= _PDF_TABLE_MIN_NUMERIC_ROWS else None


def _is_ocr_numeric_word(word: dict) -> bool:
    text = word["text"].strip().strip("|[]{};:")
    return (
        set(text) <= _PDF_NUMERIC_CHARS
        and sum(char.isdigit() for char in text) >= _PDF_MIN_NUMBER_DIGITS
    ) or (text.endswith(("%", "٪")) and any(char.isdigit() for char in text))


def _is_ocr_percent_word(word: dict) -> bool:
    text = word["text"].strip().strip("|[]{};:")
    return text.endswith(("%", "٪")) and any(char.isdigit() for char in text)


def _group_ocr_numeric_rows(words: list[dict]) -> list[list[dict]]:
    numeric_words = [word for word in words if _is_ocr_numeric_word(word)]
    numeric_rows: list[list[dict]] = []
    for word in sorted(numeric_words, key=_ocr_center_y):
        if (
            numeric_rows
            and abs(
                _ocr_center_y(word)
                - statistics.mean(_ocr_center_y(item) for item in numeric_rows[-1])
            )
            <= _PDF_OCR_ROW_TOLERANCE
        ):
            numeric_rows[-1].append(word)
        else:
            numeric_rows.append([word])
    return numeric_rows


def _ocr_center_y(word: dict) -> float:
    return word["top"] + word["height"] / 2


def _ocr_center_x(word: dict) -> float:
    return word["left"] + word["width"] / 2


def _ocr_numeric_column_centers(numeric_rows: list[list[dict]]) -> list[float]:
    x_clusters: list[list[float]] = []
    for center in sorted(_ocr_center_x(word) for row in numeric_rows for word in row):
        if (
            x_clusters
            and center - statistics.mean(x_clusters[-1]) <= _PDF_OCR_COLUMN_TOLERANCE
        ):
            x_clusters[-1].append(center)
        else:
            x_clusters.append([center])
    column_centers = []
    for cluster in x_clusters:
        cluster_center = statistics.median(cluster)
        support = sum(
            any(
                abs(_ocr_center_x(word) - cluster_center) <= _PDF_OCR_COLUMN_TOLERANCE
                for word in row
            )
            for row in numeric_rows
        )
        if support >= _PDF_TABLE_MIN_NUMERIC_ROWS:
            column_centers.append(cluster_center)
    return sorted(column_centers, reverse=True)


def _ocr_percent_column(
    numeric_rows: list[list[dict]], column_centers: list[float]
) -> int | None:
    counts = [0] * len(column_centers)
    for row in numeric_rows:
        for word in row:
            if _is_ocr_percent_word(word):
                column = min(
                    range(len(column_centers)),
                    key=lambda index: abs(_ocr_center_x(word) - column_centers[index]),
                )
                if abs(_ocr_center_x(word) - column_centers[column]) <= (
                    _PDF_OCR_COLUMN_TOLERANCE
                ):
                    counts[column] += 1
    best = max(range(len(counts)), key=counts.__getitem__)
    return best if counts[best] >= _PDF_TABLE_MIN_NUMERIC_ROWS else None


def _ocr_row_cells(
    words: list[dict],
    numeric_row: list[dict],
    column_centers: list[float],
    percent_column: int | None,
) -> list[str] | None:
    matching = [
        word
        for word in numeric_row
        if min(abs(_ocr_center_x(word) - center) for center in column_centers)
        <= _PDF_OCR_COLUMN_TOLERANCE
    ]
    if len(matching) < _PDF_OCR_MIN_ROW_VALUES:
        return None
    row_y = statistics.mean(_ocr_center_y(word) for word in numeric_row)
    cells: list[list[str]] = [[] for _ in range(len(column_centers) + 1)]
    label_boundary = column_centers[0] + _PDF_OCR_COLUMN_TOLERANCE
    for word in words:
        if abs(_ocr_center_y(word) - row_y) > _PDF_OCR_ROW_TOLERANCE:
            continue
        text = word["text"].strip()
        if not text or text.strip("|[]{};:") == "":
            continue
        center_x = _ocr_center_x(word)
        if center_x > label_boundary:
            cells[0].append(text)
        elif any(
            abs(center_x - center) <= _PDF_OCR_COLUMN_TOLERANCE
            for center in column_centers
        ):
            column = min(
                range(len(column_centers)),
                key=lambda index: abs(center_x - column_centers[index]),
            )
            cleaned = text.strip("|[]{};:")
            is_percent = _is_ocr_percent_word(word)
            if percent_column == column and not is_percent:
                continue
            if is_percent and percent_column != column:
                continue
            if _is_ocr_numeric_word(word) or cleaned in {"*", "-", "—"}:
                cells[column + 1].append(cleaned)
    return [" ".join(cell) for cell in cells]


def load_pdfium() -> ModuleType:
    """Load PDF support on demand so screenshots work without the extra."""
    try:
        return import_module("pypdfium2")
    except ImportError as error:
        raise RuntimeError(
            "PDF support is not installed. Install the optional 'pdf' dependency."
        ) from error


def _bounded_number(raw: str) -> str | None:
    # Some PDF writers wrap the last digit of a grouped amount onto its own line.
    # Never concatenate two complete numbers from a multi-line text box.
    lines = raw.strip().splitlines()
    if not lines:
        return None
    value = "".join(lines)
    if len(lines) > 1 and not (
        len(lines) == 2  # noqa: PLR2004
        and re.search(r",\d{1,2}$", lines[0])
        and re.fullmatch(r"\d{1,3}(,\d{3})+", value)
    ):
        return None
    if not re.fullmatch(
        r"[+-]?(?:\d{1,3}(?:[,٬]\d{3})+|\d+)(?:[.\u066b]\d+)?[%٪]?", value
    ):
        return None
    return value


def grid_rows_with_numbers(
    grid: OcrTable, text_page: _GridPage, page_height: float, scale: float
) -> list[list[str]]:
    """Reuse intact numeric runs in a PDF whose prose required OCR."""
    rows = grid.rows(rtl=True)
    numbers = []
    for cell in grid.cells:
        if cell.row_span != 1 or cell.column_span != 1:
            continue
        raw = text_page.get_text_bounded(
            cell.left / scale,
            page_height - (cell.top + cell.height) / scale,
            (cell.left + cell.width) / scale,
            page_height - cell.top / scale,
        )
        number = _bounded_number(raw)
        if number is not None:
            numbers.append((cell.row, grid.column_count - 1 - cell.column, number))
    # Require repeated evidence of well-formed amounts; a corrupted text layer
    # may contain isolated digits that are actually parts of Persian words.
    if (
        sum("," in value or "٬" in value for _, _, value in numbers)
        >= _PDF_OCR_MIN_ROW_VALUES
    ):
        for row, column, value in numbers:
            rows[row][column] = value
    return rows


def extract_page(
    path: PathLike[str] | str,
    page_index: int,
    *,
    require_rtl: bool = True,
    render_scale: float = 2.0,
) -> PdfPageData:
    """Extract one page, raising a clear error when PDF support is unavailable."""
    pdf_path = Path(path)
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)
    pdfium = load_pdfium()
    document = pdfium.PdfDocument(str(pdf_path))
    try:
        if page_index < 0 or page_index >= len(document):
            raise IndexError(f"PDF page must be between 1 and {len(document)}")
        page = document[page_index]
        text_page = page.get_textpage()
        text = text_page.get_text_range()
        bitmap = page.render(
            scale=render_scale,
            force_bitmap_format=pdfium.raw.FPDFBitmap_BGRA,
            rev_byteorder=True,
        )
        # Copy the RGBA pixels while PDFium still owns the backing buffer.
        image = QtGui.QImage(
            memoryview(bitmap.buffer).cast("B"),
            bitmap.width,
            bitmap.height,
            bitmap.stride,
            QtGui.QImage.Format.Format_RGBA8888,
        ).copy()
        if not _text_layer_is_usable(text, require_rtl=require_rtl):
            return PdfPageData(text="", words=[], image=image, text_layer_used=False)
        page_height = float(page.get_size()[1])
        grid = None
        if not page.get_rotation():
            paths = page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_PATH])
            grid = pdf_grid.find_grid((obj.get_bounds() for obj in paths), page_height)
        words = _page_words(text_page, page_height, grid)
        table = pdf_grid.product_table(grid, words, render_scale) if grid else None
        table_rows = (
            table.rows(rtl=True) if table else _price_list_table_rows(text_page)
        )
        if grid and table and table_rows and all(map(grid.contains, words)):
            # Only replace the page text if the table covers the entire page.
            text = "\n".join("\t".join(row).rstrip() for row in table_rows)
        return PdfPageData(
            text=text.replace("\r\n", "\n").replace("\r", "\n").strip(),
            words=words,
            image=image,
            text_layer_used=True,
            table=table,
            table_rows=table_rows,
        )
    finally:
        document.close()
