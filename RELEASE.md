# Persian Screen OCR 0.11.1 · Windows x64

این نسخهٔ جامعهٔ کاربری بر پایهٔ [NormCap](https://github.com/dynobo/normcap) اثر dynobo، با مجوز GPL-3.0-or-later ساخته شده است. این بسته را تیم اصلی NormCap منتشر نکرده است.

۱. در نسخهٔ نصبی، پس از خوشامدگویی «بعدی» را بزنید و با «مرور» یک پوشهٔ جدید یا خالی انتخاب کنید. در نسخهٔ پرتابل، فایل ZIP را کامل استخراج کنید. `PersianScreenOCR.exe` باید در کنار دو پوشهٔ `_internal` و `tesseract` بماند.
۲. اگر قبلاً برنامه را باز کرده‌اید، ابتدا از منوی کنار ساعت از آن خارج شوید. تنها یک نسخه در هر لحظه اجرا می‌شود.
۳. فایل اجرایی را باز کنید. با `Win+Shift+O` دوباره یک ناحیه بگیرید. برای ویرایش و خروجی به زبانهٔ متن یا جدول بروید. برای PDF از دکمهٔ «افزودن فایل PDF…» استفاده کنید.

تبدیل PDF به Excel آزمایشی است. ستون‌ها، کدها، ارقام فارسی و صفحه‌های اسکن‌شده را با اصل سند تطبیق دهید. بسته بدون نصب پایتون و Office کار می‌کند. امضای دیجیتال ویندوز ندارد.

در این نسخه، خانه‌های کم‌اطمینان جدول خط‌دار با رنگ زرد مشخص می‌شوند. تطبیق شکل ارقام ریز با قلم B Titr فقط در صورت نصب فایل `BTitrBd.ttf` در پوشهٔ فونت‌های ویندوز انجام می‌شود. این قلم در بسته توزیع نمی‌شود. سایر مسیرها با مدل‌های داخلی و قلم وزیرمتن کار می‌کنند.

## Release notes

- 0.11.1: Read grid lines and character positions in recognized digital Persian product tables. Keep the title, multi-line column labels, empty cells and Latin product codes in the right cells. Repair mixed-script part-number order from glyph positions. Excel keeps code columns as text and prices and quantities as numbers, with RTL layout, filters and frozen headings.
- Offline Persian/English Windows Setup with a selectable installation folder, shortcuts and an uninstaller; a portable ZIP is also available. OCR models and bundled fonts load from folders with Persian names even without short path aliases. The offline smoke test explicitly releases Qt before interpreter teardown.
- Persian and English screen capture, editable text and tables, Word and Excel export. The PDF importer is experimental.
- Builds on 0.10.0 with additional checks for mixed-script words, Persian digits and numeric columns in ruled PDFs. Review OCR results before using them. Optional EasyOCR and Pillow are excluded from the Windows ZIP.
- Based on NormCap by dynobo, modified by the Persian Screen OCR community. License: GPL-3.0-or-later, see `LICENSE`. Distribute the matching source archive alongside this ZIP. Source: https://github.com/MeysamTofiq/persian-screen-ocr

See [full bilingual release notes](docs/releases/v0.11.1.md). Always review OCR-derived amounts and identifiers against the original. The packages are not digitally signed; Windows may show a SmartScreen warning.

## Build on Windows

Use Python 3.13 x64, uv and 7-Zip. From the matching source directory:

```powershell
uv sync --python 3.13 --locked --no-dev --group windows-build --extra pdf --extra build
uv run --no-sync python bundle/build_windows.py --output dist
```

The build verifies the Tesseract installer and language models, then runs a local check of the packaged Qt dialog, OCR, PDF, DOCX and XLSX before creating the ZIP. Use a fresh output directory for each build.

Third-party components include [Tesseract 5.4.0](https://github.com/UB-Mannheim/tesseract/releases/tag/v5.4.0.20240606), `tessdata_best` (fas) and `tessdata_fast` (eng) 4.1.0 under Apache-2.0, [Vazirmatn](https://github.com/rastikerdar/vazirmatn) under the SIL OFL, [Qt for Python](https://www.qt.io/qt-for-python) and [pypdfium2](https://github.com/pypdfium2-team/pypdfium2). See the bundled notices, `tesseract/doc`, `_internal/normcap/resources` and `uv.lock` in the source archive.
