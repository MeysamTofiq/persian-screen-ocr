import pytest

from normcap.system.shortcut import parse_shortcut


@pytest.mark.parametrize(
    ("shortcut", "expected"),
    [
        ("win+shift+o", (0x0004 | 0x0008, ord("O"))),
        ("ctrl+alt+s", (0x0001 | 0x0002, ord("S"))),
        ("Control+Shift+F5", (0x0001 | 0x0004, 0x74)),
        ("", None),
        ("   ", None),
    ],
)
def test_parse_shortcut(shortcut, expected):
    assert parse_shortcut(shortcut) == expected


@pytest.mark.parametrize(
    ("shortcut", "match"),
    [
        ("shift", "modifier"),
        ("ctrl+hyper+s", "hyper"),
        ("ctrl+alt+", "alt"),
    ],
)
def test_parse_shortcut_rejects_invalid(shortcut, match):
    with pytest.raises(ValueError, match=match):
        parse_shortcut(shortcut)
