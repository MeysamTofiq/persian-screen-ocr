<!-- markdownlint-disable MD013 MD026 MD033 -->

# Persian Screen OCR

**Turn a screenshot of a Persian table into an editable Excel file.**

[🇮🇷 راهنمای فارسی، Word و Excel](README.fa.md) | Based on [NormCap](https://github.com/dynobo/normcap) by dynobo (GPL-3.0-or-later)

## Development update · 0.10.0

**Persian Screen OCR is actively being developed and updated.**

- **Available now:** select a table on screen, compare the detected cells with the source image, edit the result and save it as Excel (`.xlsx`).
- **Coming next:** full support for converting Persian PDFs to Excel. You can [try the experimental importer](#experimental-pdf-import) in this version. Check the output against the original, especially for scanned pages.

> [!WARNING]
> Check amounts and identifiers against the source image before using the spreadsheet. In a test with Persian digits, Tesseract read `۱۲۵۰۰` as `۳۵`. You can correct the cells in the **Table / Excel** tab before saving.

### Persian interface preview

![Persian Screen OCR — editable table and Excel export](docs/assets/persian-screen-ocr-table.png)

*The Table / Excel tab in the Persian interface, shown with sample data.*

This community fork builds on [NormCap](https://github.com/dynobo/normcap) by dynobo. It adds Persian text recognition, an editable right-to-left table, Word and Excel export, and Google search. The Persian launcher below is for Windows.

## ✨ Features

- **Persian OCR** — Full Farsi text recognition using Tesseract `fas+eng` models, with EasyOCR as an optional secondary engine for better digit accuracy.
- **Table to Excel** — Review rows, columns and numbers before export. Merged cells and wrapped text may need manual corrections.
- **Word Export** — Save captured text as an editable `.docx` document with proper RTL paragraph direction.
- **Result Dialog** — Review and edit text before copying, with tabs for plain text, table view, and source image preview.
- **Google Search** — Send selected text to Google with one click.
- **RTL Interface** — Persian labels, right-to-left layout, and a global Windows shortcut (`Win+Shift+O`).
- **Table Mode** — Toggle "Table / aligned text" in settings to use PSM 6 (single block) for structured data extraction.
- **Number Conversion** — The exporter turns a verified value such as `۱۲٬۵۰۰` into the numeric Excel value `12500`.

---

## 🚀 Quick Start (Windows)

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

### Optional: EasyOCR for Better Digits

> [!WARNING]
> EasyOCR currently pulls in Pillow 13.0.0, which is affected by [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). Until a patched version is available, use the default installation above. Screenshots, PDF previews and Office export work without EasyOCR.

EasyOCR reads Persian digits more accurately than Tesseract alone (tested: ۱٬۹۵۰٬۰۰۰ read correctly). It runs as a secondary engine — Tesseract handles text, EasyOCR handles digits when confident.

```powershell
uv sync --extra build --extra pdf --extra easyocr --no-dev
```

Without EasyOCR or when system memory is low, the app silently falls back to Tesseract only. Models download to `~/.EasyOCR` on first run.

---

## 📋 How It Works

1. Press `Win+Shift+O` (or click the tray icon) to start capture.
2. Draw a rectangle around the text or table you want.
3. The result dialog opens with three tabs:
   - **Text** — Editable plain text with RTL support.
   - **Table / Excel** — Reconstructed table with editable cells.
   - **Source Image** — The captured region for comparison.
4. Use the buttons to **Copy**, **Search Google**, **Save Word (.docx)**, or **Save Excel (.xlsx)**.
5. Click **Capture Again** for another region without restarting.

---

## 📊 Table to Excel

For best results with tables:

1. Enable **"Table / aligned text"** mode from the gear menu (uses Tesseract PSM 6 for aligned text).
2. Select only the table area, avoiding surrounding text.
3. In the Table tab, verify columns, empty cells, and numbers before saving.
4. Edit cells directly if needed, then click **Save Excel (.xlsx)**.

The table detection uses two approaches:
- **Bordered tables:** Cell boundaries are detected from visible lines in the image.
- **Borderless tables:** Rows and columns are inferred from word coordinates and spacing.

Persian numbers (e.g., `۱۲٬۵۰۰`) are converted to proper numeric Excel cells (`12500`). Leading zeros in IDs and phone numbers are preserved as text.

---

## Experimental PDF import

Choose **Add PDF file…** in the capture window, the result dialog or the tray menu. Select a PDF and choose where to save the `.xlsx` file. The importer creates a separate worksheet for each page with extracted content. It uses the PDF text layer when available and falls back to OCR when needed.

To review a single page, use the page number starting at 1:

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
