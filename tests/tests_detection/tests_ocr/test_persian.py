# ruff: noqa: RUF001 -- Persian OCR regression examples
import pytest
from PySide6 import QtCore, QtGui

from normcap.detection.ocr import bold_numbers, enhance, persian, persian_digits, table
from normcap.detection.ocr.models import OcrTable, TableCell
from normcap.system.info import get_resources_path


def _word(text, x, conf=96, *, width=40, top=0):
    return {
        "text": text,
        "conf": conf,
        "left": x,
        "top": top,
        "width": width,
        "height": 32,
        "block_num": 1,
        "par_num": 1,
        "line_num": 1,
    }


def _read(primary, fas=(), eng=(), *, joined=False, isolated=None):
    options: dict[str, list[dict]] = {"fas": list(fas), "eng": list(eng)}
    result = persian.reconcile(
        primary,
        options.__getitem__,
        read_code=lambda _: None,
        read_persian=lambda _: isolated,
        joined=lambda _: joined,
    )
    return [w["text"] for w in result]


def test_match_by_position_and_restore_mixed_order():
    primary = [
        _word("LaserJet", 100),
        _word("HP", 50),
        _word("مدل", 200),
        _word("Pro", 150),
        _word("gl", 0, 50),
    ]
    assert _read(primary, [_word("آن", 0), _word("اینجا", 300)]) == [
        "مدل",
        "HP",
        "LaserJet",
        "Pro",
        "آن",
    ]
    assert primary[-1]["text"] == "gl"
    assert _read(primary, [_word("آنجا", 300)])[-1] == "gl"


def test_joined_digits_require_evidence_and_keep_code_suffix():
    primary = [
        _word("مدل", 250),
        _word("برای", 200),
        _word("ثبت", 150),
        _word("و", 100),
        _word("35", 50),
        _word("۸۳-120", 0, 70),
    ]
    fas = [_word("کد", 50, 83)]
    assert _read(primary, fas, [_word("AB-120", 0)], joined=True)[-2:] == [
        "کد",
        "AB-120",
    ]
    assert _read(primary, fas, [_word("AB-124", 0)])[-2:] == ["35", "۸۳-120"]


def test_low_confidence_number_needs_two_persian_readings():
    line = [
        _word("آزمون", 200),
        _word("دوم", 150),
        _word(".ABS/USB", 100),
        _word("463", 50, 40),
        _word("مهم", 0),
    ]
    args = (line, [_word("نكتةٌ", 50, 17)], [_word("aiSi", 50, 55)])
    assert _read(*args, joined=True, isolated="نکته")[-2] == "نکته"
    assert _read(*args, joined=True, isolated="دیگر")[-2] == "463"
    assert _read(*args, isolated="نکته")[-2] == "463"


def test_fused_label_requires_same_number_and_confident_acronym():
    parts = [_word("TLS", 0), _word(".", 44, width=5), _word("443", 55)]
    word = _word("715۰4435", 0, 45, width=100)
    persian._recover_split_label(word, [*parts[:2], _word("445", 55)])
    assert word["text"] == "715۰4435"
    persian._recover_split_label(word, parts)
    assert word["text"] == "443. TLS"


def test_english_identifiers_and_decimals_remain_literal():
    words = [_word("USB", 0), _word("AB-120", 50, 55), _word("example.com", 100)]
    assert _read(words) == ["USB", "AB-120", "example.com"]
    assert _read([_word(".2", 100), _word("میلی", 50), _word("متر", 0)])[0] == ".2"
    assert table._clean_persian_noise("\u200fOMG-auto-New-007") == "OMG-auto-New-007"


def test_recheck_only_short_weak_latin_fragments_in_prose():
    assert table._weak_latin_in_prose([_word("مدل", 50), _word("xyz", 0, 30)])
    assert not table._weak_latin_in_prose([_word("مدل", 50), _word("USB", 0, 98)])
    assert not table._weak_latin_in_prose([_word("مدل", 50), _word("AB-120", 0, 10)])
    assert not table._same_digits([_word("۱۲", 50)], [_word("۱۳", 50)])


def test_font_check_keeps_codes_and_marks_changed_prices(monkeypatch):
    grid = OcrTable(
        2,
        2,
        [
            TableCell(0, 0, 0, 0, 40, 20, text="کد"),
            TableCell(0, 1, 40, 0, 40, 20, text="قیمت"),
            TableCell(1, 0, 0, 20, 40, 20, text="AB-001", confidence=30),
            TableCell(1, 1, 40, 20, 40, 20, text="۱ FA ۲", confidence=90),
        ],
    )
    image = QtGui.QImage(80, 40, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtCore.Qt.GlobalColor.white)
    monkeypatch.setattr(bold_numbers, "read_cell", lambda *_args, **_kwargs: "۱۲۳,۴۵۰")
    table._check_bold_columns(image, grid)
    assert grid.rows()[1] == ["AB-001", "۱۲۳,۴۵۰"]
    assert grid.cells[-1].confidence == 0


def test_optional_font_missing_keeps_original(monkeypatch, qapp):
    import numpy as np

    monkeypatch.setattr(bold_numbers, "_references", lambda: [])
    assert bold_numbers.read_cell(np.full((16, 60), 255, np.uint8)) is None


@pytest.mark.parametrize(
    ("shown", "ocr", "expected"),
    [
        ("۱۲۵۰۰", "۳۵", "۱۲۵۰۰"),
        ("۴۰۰۰۰", "۴۹۰", "۴۰۰۰۰"),
        ("12500", "12500", "12500"),
        ("۴۰۰۰۰", "A-001", "A-001"),
        ("۴۰۰۰۰", "۴۰۰۰۰", "۴۰۰۰۰"),
        ("12500", "۳۵", "۳۵"),
    ],
)
def test_missing_digits_require_a_clear_glyph_match(qapp, shown, ocr, expected):
    path = get_resources_path() / "fonts/Vazirmatn-Regular.ttf"
    font_id = QtGui.QFontDatabase.addApplicationFontFromData(path.read_bytes())
    font = QtGui.QFont(QtGui.QFontDatabase.applicationFontFamilies(font_id)[0])
    font.setPixelSize(30)
    image = QtGui.QImage(200, 80, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtCore.Qt.GlobalColor.white)
    with QtGui.QPainter(image) as painter:
        painter.setFont(font)
        painter.drawText(image.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, shown)
    _, smooth = enhance.prepare_persian_capture(image, 2, 0)
    pixels = persian_digits._pixels(smooth)
    import numpy as np

    y, x = np.nonzero(pixels < 140)
    box = {
        "text": ocr,
        "left": int(x.min()),
        "top": int(y.min()),
        "width": int(x.max() - x.min() + 1),
        "height": int(y.max() - y.min() + 1),
    }
    assert persian_digits.recover(smooth, box) == expected
