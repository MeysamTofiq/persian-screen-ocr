<!-- markdownlint-disable MD013 MD026 MD033 -->

# Persian Screen OCR

**Extract text and tables from your screen — with first-class Persian (Farsi) support.**

[🇮🇷 راهنمای فارسی، Word و Excel](README.fa.md) | Based on [NormCap](https://github.com/dynobo/normcap) by dynobo (GPL-3.0-or-later)

**_OCR-powered screen-capture tool to capture information instead of images. For Linux, macOS and Windows._**

This project is a **community fork of [NormCap](https://github.com/dynobo/normcap)** that adds Persian language support, table-to-Excel conversion, Word export, Google search integration, and a full right-to-left UI. All original NormCap features are preserved.

[![Screencast](https://user-images.githubusercontent.com/11071876/189767585-8bc45c18-8392-411d-84dc-cef1cb5dbc47.gif)](https://raw.githubusercontent.com/dynobo/normcap/main/assets/normcap.gif)

## ✨ What's New in This Fork (v0.7.0)

- **Persian OCR** — Full Farsi text recognition using Tesseract `fas+eng` models, with EasyOCR as an optional secondary engine for better digit accuracy.
- **Table to Excel** — Select a table on screen; the app reconstructs rows, columns, and merged cells, then exports a real `.xlsx` file with typed numbers.
- **Word Export** — Save captured text as an editable `.docx` document with proper RTL paragraph direction.
- **Result Dialog** — Review and edit text before copying, with tabs for plain text, table view, and source image preview.
- **Google Search** — Send selected text to Google with one click.
- **RTL Interface** — Full Persian translation (114 strings), right-to-left layout, and Persian keyboard shortcut (`Win+Shift+O`).
- **Table Mode** — Toggle "Table / aligned text" in settings to use PSM 6 (single block) for structured data extraction.
- **Number Conversion** — Persian digits (۱۲٬۵۰۰) are correctly converted to numeric Excel cells (12500).

> ⚠️ **Known limitation:** Tesseract occasionally misreads Persian digits (especially zero) and mixed Persian/Latin text. Table output should be reviewed before use in financial contexts. See [README.fa.md](README.fa.md) for details.

---

## 🚀 Quick Start (Windows)

### From Source

Requires Python 3.11+, [uv](https://docs.astral.sh/uv/), and Tesseract with `fas` + `eng` models.

```powershell
git clone https://github.com/MeysamTofiq/persian-screen-ocr.git
cd persian-screen-ocr
uv sync --extra build --no-dev
uv run --no-sync python bundle/persian_translations.py
uv run --no-sync python start_persian.py
```

Or double-click `Start-Persian.cmd` after setup.

If Tesseract isn't auto-detected:

```powershell
uv run --no-sync python start_persian.py --tesseract-dir "C:\Program Files\Tesseract-OCR"
```

### Optional: EasyOCR for Better Digits

EasyOCR reads Persian digits more accurately than Tesseract alone (tested: ۱٬۹۵۰٬۰۰۰ read correctly). It runs as a secondary engine — Tesseract handles text, EasyOCR handles digits when confident.

```powershell
uv sync --extra easyocr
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

## 🔧 Original NormCap Features

All original NormCap capabilities are preserved:

- **Modern desktop UI** — Built with PySide6, dark theme, native RTL for Persian
- **Drag-and-drop** — Open images directly (Windows)
- **PDF & image support** — PNG, JPG, BMP, and PDF with per-page progress
- **Export formats** — Plain text (`.txt`), Word (`.docx`), Excel (`.xlsx`), and PDF
- **OCR quality modes** — Fast (lighter model) or Accurate (best Persian model)
- **Image enhancement** — Upscale, grayscale, contrast, denoise, deskew, binarization
- **Smart layout** — Auto-detect page layout (PSM) or choose manually
- **Persian text cleanup** — Normalizes common OCR character errors (ي→ی, ك→ک, …)
- **Saved settings** — Language, OCR options, and export format persist between sessions
- **Keyboard shortcuts** — `Ctrl+O` open · `Ctrl+C` copy · `Ctrl+S` save
- **Bundled Tesseract 5.x** — No separate installation required (in release builds)
- **Fully offline** — All processing runs locally; no internet needed (except optional Google search)
- **Bilingual UI** — Switch between English and Persian

See the [original NormCap README](https://github.com/dynobo/normcap) for full documentation.

---

## 🏗️ Build a Single Windows `.exe`

```powershell
.\build_exe.bat
```

Output: `dist\PersianOCR.exe` — share this single file; users do not need Python or Tesseract installed.

For a smaller build (~10 MB less):

```powershell
.\build_exe.ps1 -Lite
```

---

## 🔒 Privacy

- All OCR processing happens **locally** on your machine. No data is sent anywhere.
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
- **Persian translators** who contributed via Weblate.

</content>