"""Persian UI catalog source for the community edition."""

# ruff: noqa: E501, RUF001 -- Keep translation keys exact and Persian glyphs intact.

from pathlib import Path

from babel.messages import mofile, pofile
from babel.messages.checkers import checkers

TRANSLATIONS = {
    "Check this value against the source image.": "این مقدار را با تصویر اصلی تطبیق دهید.",
    "Add PDF file…": "افزودن فایل PDF…",
    "PDF support requires the 'pdf' extra.": "برای پشتیبانی از PDF، وابستگی‌های اختیاری pdf را نصب کنید.",
    "Convert all PDF pages to an Excel workbook": "تبدیل همهٔ صفحه‌های PDF به فایل Excel",
    "Convert PDF to Excel…": "تبدیل PDF به Excel…",
    "Select a PDF file": "انتخاب فایل PDF",
    "Save Excel workbook": "ذخیرهٔ فایل Excel",
    "PDF to Excel": "تبدیل PDF به Excel",
    "Processed page {current} of {total}": "پردازش صفحهٔ {current} از {total}",
    "PDF conversion complete. Saved {pages} pages.": "تبدیل PDF پایان یافت. {pages} صفحه ذخیره شد.",
    "No table or text was found in the PDF.": "هیچ جدول یا متنی در PDF پیدا نشد.",
    "PDF conversion failed": "تبدیل PDF ناموفق بود",
    "Source image": "تصویر انتخاب‌شده",
    "Text recognition failed": "خطا در تشخیص متن",
    "Could not read this region. Check the OCR language and try again.": "خواندن این ناحیه انجام نشد. زبان تشخیص را بررسی و دوباره تلاش کنید.",
    "Table / aligned text": "حالت جدول و ستون‌بندی",
    "<small>If this doesn't resolve the issue, please <a href='{issues_url}'>report it as a bug</a> on GitHub.</small>": "<small>اگر مشکل برطرف نشد، آن را در گیت‌هاب <a href='{issues_url}'>گزارش کنید</a>.</small>",
    "{headline}<p>When launching NormCap for the first time, you should be prompted to grant permissions for taking or sharing a screenshot.</p><p>If you declined or the prompt didn't appear, you can try to reset screenshot permissions for <b><u>all</u></b> applications by running the following command in a terminal:</p>{command}": "{headline}<p>در نخستین اجرا باید درخواست دسترسی برای گرفتن یا اشتراک‌گذاری تصویر صفحه نمایش داده شود.</p><p>اگر درخواست را رد کرده‌اید یا نمایش داده نشده، با اجرای فرمان زیر در ترمینال، دسترسی تصویر صفحه را برای <b><u>همهٔ</u></b> برنامه‌ها بازنشانی کنید:</p>{command}",
    "{headline}<p>Grant it by running the following command in a terminal:</p>{command}": "{headline}<p>با اجرای فرمان زیر در ترمینال دسترسی را فعال کنید:</p>{command}",
    "<h3>'{application}' is missing the permission for 'Screen Recording'.</h3><p>Grant it via 'System Settings' → '<a href='x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'>Privacy & Security'</a>.</p>": "<h3>برنامهٔ «{application}» دسترسی ضبط صفحه را ندارد.</h3><p>از تنظیمات سیستم و بخش <a href='x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'>حریم خصوصی و امنیت</a> این دسترسی را فعال کنید.</p>",
    "Download error.": "خطا در دریافت فایل.",
    "Introduction to NormCap": "آشنایی با NormCap",
    "Show on startup": "نمایش هنگام شروع",
    "Ok": "تأیید",
    "Ctrl + v": "Ctrl + V",
    "Cmd + v": "Cmd + V",
    "1. Select area": "۱. انتخاب ناحیه",
    "Wait until a pink border appears around your screen, then select the desired capture area.": "پس از نمایش کادر صورتی دور صفحه، ناحیهٔ مورد نظر را انتخاب کنید.",
    "2. Wait for detection": "۲. منتظر تشخیص بمانید",
    "Processing takes time. Wait for a notification or a color change of the system tray icon.": "پردازش کمی زمان می‌برد. منتظر اعلان یا تغییر رنگ آیکون کنار ساعت بمانید.",
    "3. Paste from clipboard": "۳. چسباندن متن",
    "The detection result will be copied to your system's clipboard. Paste it into any application ({shortcut}).": "نتیجه در کلیپ‌بورد کپی می‌شود. با میانبر {shortcut} آن را در برنامهٔ دلخواه بچسبانید.",
    "Settings & more": "تنظیمات و امکانات بیشتر",
    "Open the menu using the gear icon in the upper right corner of corner your screen.": "با آیکون چرخ‌دنده در بالای صفحه منوی تنظیمات را باز کنید.",
    "Basic Usage": "راهنمای استفاده",
    "Manage Languages": "مدیریت زبان‌ها",
    "Installed:": "نصب‌شده:",
    "Delete": "حذف",
    "Available:": "قابل دریافت:",
    "Download": "دریافت",
    "Close": "بستن",
    "Close and view tessdata folder in file manager …": "بستن و باز کردن پوشهٔ مدل‌های زبان…",
    "Error": "خطا",
    "Language download failed!": "دریافت مدل زبان ناموفق بود!",
    "Information": "اطلاعات",
    "It is not possible to delete all languages. NormCap needs at least one to function correctly.": "حذف همهٔ زبان‌ها ممکن نیست. برای کار کردن برنامه دست‌کم یک زبان لازم است.",
    "This installation of NormCap uses the Tesseract binary installed on your system. To install additional languages, please refer to the documentation of that Tesseract installation.": "این نسخه از Tesseract نصب‌شده روی سیستم استفاده می‌کند. برای افزودن زبان، راهنمای همان نصب Tesseract را ببینید.",
    "Settings": "تنظیمات",
    "Detection": "تشخیص",
    "Post-processing": "پردازش نتیجه",
    "Languages": "زبان‌های تشخیص متن",
    "Application": "برنامه",
    "Show notification": "نمایش اعلان",
    "Show status information via your system's desktop\nnotification center.": "نمایش وضعیت در مرکز اعلان سیستم.",
    "Click on the notification to open the result": "برای باز کردن نتیجه روی اعلان بزنید",
    "Keep in system tray": "ماندن کنار ساعت ویندوز",
    "Keep NormCap running in the background. Another\ncapture can be triggered via the tray icon.": "برنامه در پس‌زمینه بماند. برای گرفتن تصویر تازه،\nروی آیکون کنار ساعت بزنید.",
    "Check for update": "بررسی به‌روزرسانی",
    "Frequently fetch NormCap's releases online and display\na message if a new version is available.": "بررسی اینترنتی نسخه‌های جدید و نمایش پیام\nهنگام انتشار به‌روزرسانی.",
    "Parse text": "مرتب‌سازی متن",
    "Tries to determine the text's type (e.g. line,\nparagraph, URL, email) and formats the output\naccordingly.\nTurn it off to return the text exactly as detected\nby the Optical Character Recognition Software.": "نوع متن مانند خط، پاراگراف، لینک یا ایمیل را\nتشخیص می‌دهد و خروجی را مرتب می‌کند.\nبرای دریافت متن خام OCR این گزینه را خاموش کنید.",
    "Text": "متن",
    "Tries to detect text in the selected region using OCR.": "استخراج متن از ناحیهٔ انتخاب‌شده با OCR.",
    "QR && Barcodes": "بارکد و کد QR",
    "Detects Barcodes and QR codes. If one or more codes are found,\ntext detection (OCR) is skipped and only the codes' data is returned.": "تشخیص بارکد و QR. اگر کدی پیدا شود،\nفقط محتوای آن برگردانده می‌شود و OCR اجرا نمی‌شود.",
    "add/remove …": "افزودن یا حذف…",
    "… need more?": "زبان‌های بیشتر…",
    "About": "دربارهٔ برنامه",
    "Introduction": "راهنمای شروع",
    "Website": "وب‌سایت",
    "FAQs": "پرسش‌های متداول",
    "Source code": "کد منبع",
    "Releases": "نسخه‌های منتشرشده",
    "Report a problem": "گزارش مشکل",
    "Donate for coffee": "حمایت از سازنده",
    "Exit NormCap, or minimize to system tray (if enabled).": "خروج یا بازگشت به آیکون کنار ساعت، در صورت فعال بودن.",
    "Nothing captured!": "متنی پیدا نشد!",
    "Please try again.": "دوباره تلاش کنید.",
    "Compose Email": "نوشتن ایمیل",
    "Call Number": "تماس با شماره",
    "Open in Browser": "باز کردن در مرورگر",
    "Import to Adressbook": "افزودن به مخاطبان",
    "Import to Calendar": "افزودن به تقویم",
    "Open in Editor": "باز کردن در ویرایشگر",
    "NormCap - Missing Permissions!": "NormCap — دسترسی لازم وجود ندارد!",
    "Exit": "خروج",
    "Capture": "انتخاب ناحیهٔ صفحه",
    "NormCap v{version} is available.": "نسخهٔ {version} برنامه منتشر شده است.",
    "You have v{version}": "نسخهٔ فعلی شما: {version}",
    "You can download the new version of NormCap for your operating system from GitHub.\n\nDo you want to visit the release website now?": "نسخهٔ جدید برنامه برای سیستم شما از گیت‌هاب قابل دریافت است.\n\nصفحهٔ دریافت باز شود؟",
    "You can upgrade NormCap via the command line, e.g. by running 'pip install normcap --upgrade'.\n\nDo you want to view the changelog on GitHub now?": "برای به‌روزرسانی می‌توانید فرمان «pip install normcap --upgrade» را اجرا کنید.\n\nفهرست تغییرات در گیت‌هاب باز شود؟",
    "Capture result — NormCap": "نتیجهٔ استخراج — NormCap فارسی",
    "Right-to-left table": "جدول راست‌به‌چپ",
    "Table detection is a draft. Check columns, empty cells and numbers before saving. Merged cells and wrapped rows may need correction.": "ستون‌ها، خانه‌های خالی و اعداد را پیش از ذخیره بررسی کنید. جدول‌های دارای خانهٔ ادغام‌شده یا متن چندخطی ممکن است به اصلاح نیاز داشته باشند.",
    "Reverse columns": "معکوس کردن ستون‌ها",
    "Add row": "افزودن ردیف",
    "Add column": "افزودن ستون",
    "Remove row": "حذف ردیف",
    "Remove column": "حذف ستون",
    "Table / Excel": "جدول / اکسل",
    "Copy": "کپی",
    "Search Google": "جستجو در گوگل",
    "Save Word (.docx)": "ذخیرهٔ Word",
    "Save Excel (.xlsx)": "ذخیرهٔ Excel",
    "Capture again": "انتخاب ناحیهٔ تازه",
    "OCR runs locally. Google receives text only when you click Search Google.": "تشخیص متن روی کامپیوتر انجام می‌شود. فقط با زدن «جستجو در گوگل»، متن به گوگل فرستاده می‌شود.",
    "Open saved file": "باز کردن فایل ذخیره‌شده",
    "Copied to clipboard.": "در کلیپ‌بورد کپی شد.",
    "No text to search.": "متنی برای جستجو وجود ندارد.",
    "Could not open the browser.": "مرورگر باز نشد.",
    "Save result": "ذخیرهٔ نتیجه",
    "Replace file?": "جایگزینی فایل؟",
    "This file already exists. Replace it?": "این فایل وجود دارد. جایگزین شود؟",
    "Could not save file": "فایل ذخیره نشد",
    "Saved: {path}": "ذخیره شد: {path}",
    "Could not open the saved file.": "فایل ذخیره‌شده باز نشد.",
    "Review result / Word / Excel": "نمایش نتیجه و خروجی Word و Excel",
}

PLURALS = {
    "1 QR code detected": ("یک کد QR پیدا شد", "{count} کد QR پیدا شد"),
    "1 barcode detected": ("یک بارکد پیدا شد", "{count} بارکد پیدا شد"),
    "1 code detected": ("یک کد پیدا شد", "{count} کد پیدا شد"),
    "1 paragraph captured": ("یک پاراگراف استخراج شد", "{count} پاراگراف استخراج شد"),
    "1 email captured": ("یک ایمیل استخراج شد", "{count} ایمیل استخراج شد"),
    "1 word captured": ("یک واژه استخراج شد", "{count} واژه استخراج شد"),
    "1 line captured": ("یک خط استخراج شد", "{count} خط استخراج شد"),
    "1 URL captured": ("یک لینک استخراج شد", "{count} لینک استخراج شد"),
    "1 character captured": ("یک نویسه استخراج شد", "{count} نویسه استخراج شد"),
}


def main() -> None:
    directory = (
        Path(__file__).resolve().parents[1] / "normcap/resources/locales/fa/LC_MESSAGES"
    )
    path = directory / "messages.po"
    with path.open(encoding="utf-8") as file:
        catalog = pofile.read_po(file, locale="fa")
    for message in catalog:
        if isinstance(message.id, (tuple, list)):
            message.string = PLURALS[message.id[0]]
        elif message.id in TRANSLATIONS:
            message.string = TRANSLATIONS[message.id]
    for key, value in TRANSLATIONS.items():
        if key not in catalog:
            catalog.add(key, value)
    for message in catalog:
        for checker in checkers:
            checker(catalog, message)
    with path.open("wb") as file:
        pofile.write_po(file, catalog, width=88)
    path.write_text(path.read_text(encoding="utf-8").rstrip() + "\n", encoding="utf-8")
    with (directory / "messages.mo").open("wb") as file:
        mofile.write_mo(file, catalog)
    missing = [message.id for message in catalog if message.id and not message.string]
    if missing:
        raise ValueError(f"Missing Persian translations: {missing}")


if __name__ == "__main__":
    main()
