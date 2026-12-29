<!-- markdownlint-disable MD013 MD026 MD033 -->

# Persian Screen OCR

**Convert Persian/English screen captures and PDF tables into editable Word and Excel files.**

[🇮🇷 راهنمای فارسی، Word و Excel](README.fa.md) | Based on [NormCap](https://github.com/dynobo/normcap) by dynobo (GPL-3.0-or-later)

**[Windows x64 Setup · نصب‌کنندهٔ ۰٫۱۱٫۱](https://github.com/MeysamTofiq/persian-screen-ocr/releases/download/v0.11.1/PersianScreenOCR-0.11.1-Setup-x64.exe)** · [Portable ZIP](https://github.com/MeysamTofiq/persian-screen-ocr/releases/download/v0.11.1/PersianScreenOCR-0.11.1-windows-x64.zip) · [Release notes, source and SHA-256 checksums](https://github.com/MeysamTofiq/persian-screen-ocr/releases/tag/v0.11.1)

## What's new in 0.11.1

- **Multi-page PDF to Excel:** one worksheet per page with extracted content, using the PDF text layer when usable and local OCR for scanned pages.
- **Better ruled product tables:** read the actual PDF rules and character positions, retaining empty cells, titles and multi-line headers instead of merging neighboring descriptions and quantities.
- **Mixed Persian/English repair:** reconstruct Latin part numbers from printed glyph positions, preserving letter/digit/separator order without reversing Persian sentences or rewriting identifiers.
- **Typed, RTL spreadsheets:** keep code columns as left-to-right text and prices/quantities as numbers, with header filters and frozen heading rows.
- **Offline Windows installer:** Persian/English setup, selectable destination, shortcuts and uninstaller; OCR models and bundled fonts now load from installation paths containing Persian letters.

[Full bilingual release notes](docs/releases/v0.11.1.md)

**Persian Screen OCR is actively being developed and updated.**

- **Screen captures:** select a region, compare and edit the text/table, then save Word (`.docx`) or Excel (`.xlsx`).
- **PDF files:** use [Add PDF file…](#experimental-pdf-import) to export all pages to an Excel workbook. PDF conversion remains experimental; check scans and complex layouts against the original.

> [!WARNING]
> Check amounts and identifiers against the source image before using the spreadsheet. Persian zeros, small type and mixed scripts can still cause errors. You can correct the cells in the **Table / Excel** tab before saving.

### Persian interface preview

![Persian Screen OCR — editable table and Excel export](docs/assets/persian-screen-ocr-table.png)

*The Table / Excel tab in the Persian interface, shown with sample data.*

This community fork builds on [NormCap](https://github.com/dynobo/normcap) by dynobo. It adds Persian text recognition, an editable right-to-left table, Word and Excel export, and Google search. The Persian launcher below is for Windows.

## ✨ Features

- **Persian OCR** — Local text recognition using Tesseract `fas+eng` models.
- **Table to Excel** — Review rows, columns and numbers before export. Merged cells and wrapped text may need manual corrections.
- **Word Export** — Save captured text as an editable `.docx` document with proper RTL paragraph direction.
- **Result Dialog** — Review and edit text before copying, with tabs for plain text, table view, and source image preview.
- **Google Search** — Send selected text to Google with one click.
- **RTL Interface** — Persian labels, right-to-left layout, and a global Windows shortcut (`Win+Shift+O`).
- **Table Mode** — Toggle "Table / aligned text" in settings to use PSM 6 (single block) for structured data extraction.
- **Number Conversion** — The exporter turns a verified value such as `۱۲٬۵۰۰` into the numeric Excel value `12500`.

---

## 🚀 Quick Start (Windows)

Run the Windows x64 Setup, click **Next** and choose a new or empty installation folder. Alternatively, extract the entire portable ZIP and run `PersianScreenOCR.exe`. Python, Tesseract and Microsoft Office do not need to be installed separately. See [release notes and build instructions](RELEASE.md).

### From Source

Requires Python 3.11+, [uv](https://docs.astral.sh/uv/), and Tesseract with `fas` + `eng` models.

```powershell
git clone https://github.com/MeysamTofiq/persian-screen-ocr.git
cd persian-screen-ocr
uv sync --extra build --extra pdf --no-dev
uv run --no-sync python bundle/persian_translations.py
uv run --no-sync python start_persian.py
```

Or double-click `Start-Persian.cmd` after setup.

If Tesseract isn't auto-detected:

```powershell
uv run --no-sync python start_persian.py --tesseract-dir "C:\Program Files\Tesseract-OCR"
```

### OCR dependencies

This release uses Tesseract and renders PDF pages directly with PDFium. The optional EasyOCR installation extra is temporarily unavailable because it requires Pillow ([GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)). The integration for existing source installations is retained.

---

## 📋 How It Works

1. Press `Win+Shift+O` (or click the tray icon) to start capture.
1. Draw a rectangle around the text or table you want.
1. The result dialog opens with three tabs:
    - **Text** — Editable plain text with RTL support.
    - **Table / Excel** — Reconstructed table with editable cells.
    - **Source Image** — The captured region for comparison.
1. Use the buttons to **Copy**, **Search Google**, **Save Word (.docx)**, or **Save Excel (.xlsx)**.
1. Click **Capture Again** for another region without restarting.

---

## 📊 Table to Excel

For best results with tables:

1. Enable **"Table / aligned text"** mode from the gear menu (uses Tesseract PSM 6 for aligned text).
1. Select only the table area, avoiding surrounding text.
1. In the Table tab, verify columns, empty cells, and numbers before saving.
1. Edit cells directly if needed, then click **Save Excel (.xlsx)**.

Yellow cells in ruled tables need review. The additional check for small Persian digits in bold price lists uses `BTitrBd.ttf` only when already installed in the Windows Fonts folder. This font is not redistributed. Vazirmatn is included for the interface and matching larger digits.

The table detection uses two approaches:

- **Bordered tables:** Cell boundaries are detected from visible lines in the image.
- **Borderless tables:** Rows and columns are inferred from word coordinates and spacing.

Persian numbers (e.g., `۱۲٬۵۰۰`) are converted to proper numeric Excel cells (`12500`). Leading zeros in IDs and phone numbers are preserved as text.

---

## Experimental PDF import

Choose **Add PDF file…** in the capture window, the result dialog or the tray menu. Select a PDF and choose where to save the `.xlsx` file. The importer creates a separate worksheet for each page with extracted content. It uses the PDF text layer when available and falls back to OCR when needed.

For recognized ruled product tables in digital PDFs, the importer assigns characters to real cell boundaries and repairs mixed-script part numbers such as `AB003/1Z` using their printed positions. Codes stay text; amounts and quantities become numeric cells. Titles and multi-line headers are retained, with RTL layout, filters and frozen headings. This does **not** guarantee accurate OCR for scanned pages, borderless tables or unusual layouts.

To review a single page and optionally save its text/table as Word, use the page number starting at 1. The GUI's all-page converter exports Excel:

```powershell
uv run --no-sync python start_persian.py --pdf "C:\path\file.pdf" --pdf-page 2
```

Check page coverage, columns, product codes and amounts before using the workbook. Some layouts may produce plain text rows.

---

## 🔒 Privacy

- OCR and file exports run **locally** on your machine.
- Google search is **only triggered when you click the button** — it sends the selected text to `google.com/search`.
- Output files are saved locally and never uploaded automatically.

---

## 🤝 Contributing

Contributions welcome! This fork focuses on:

- Improving Persian/Farsi OCR accuracy (especially digits and mixed-script text)
- Table reconstruction quality
- RTL UI polish

Please open issues or PRs on [this repository](https://github.com/MeysamTofiq/persian-screen-ocr).

For upstream NormCap contributions, see [dynobo/normcap](https://github.com/dynobo/normcap).

---

## 📄 License

**GPL-3.0-or-later** — Same as the original [NormCap](https://github.com/dynobo/normcap) project.

This fork preserves all original copyright notices and license terms.

---

## 🙏 Credits

- **[NormCap](https://github.com/dynobo/normcap)** by [dynobo](https://github.com/dynobo) — The foundation this project is built on.
- **[Tesseract OCR](https://github.com/tesseract-ocr/tesseract)** — The OCR engine.
- **[EasyOCR](https://github.com/JaidedAI/EasyOCR)** — Optional secondary OCR engine for improved digit recognition.
- **[Vazirmatn](https://github.com/rastikerdar/vazirmatn)** — Persian interface font, distributed under the [SIL Open Font License](normcap/resources/fonts/OFL.txt).
- **Persian translators** who contributed via Weblate.
