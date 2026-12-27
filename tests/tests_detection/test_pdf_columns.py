from pathlib import Path

import numpy as np
import pytest
from PySide6 import QtGui

from normcap.detection import pdf_columns


@pytest.mark.parametrize(
    ("text", "percent", "expected"),
    [
        ("1,234,567", False, "1,234,567"),
        ("12%", True, "12%"),
        ("12%", False, ""),
        ("12", True, ""),
        ("*", False, "*"),
        ("12,34", False, ""),
        ("40 متن", False, ""),
    ],
)
def test_keep_numeric_columns_clean(text, percent, expected):
    assert pdf_columns._amount(text, percent=percent) == expected


def test_dark_and_light_backgrounds():
    dark = np.full((40, 60), 120, np.uint8)
    dark[12:18, 20:35] = 255
    for tile, inverted in [(dark, True), (255 - dark, False)]:
        clean, light = pdf_columns._clean(tile)
        assert light is inverted
        assert clean[0, 0] == 255
        assert clean[14, 25] == 0


def test_column_refinement_requires_matching_grid_and_improvement(monkeypatch):
    pixels = np.full((350, 700), 255, np.uint8)
    for x in [10, 50, 140, 230, 320, 410, 640, 682]:
        pixels[:, x : x + 2] = 0
    for y in range(20, 341, 50):
        pixels[y : y + 2, 10:684] = 0
    image = QtGui.QImage(
        pixels.data, 700, 350, 700, QtGui.QImage.Format.Format_Grayscale8
    )
    rows = [["عنوان", "1000", "2000", "3000", "4000", "10%"] for _ in range(5)]
    better = [[str(i), *r] for i, r in enumerate(rows)]
    better.append(["", "جمع", "5000", "10000", "15000", "20000", ""])
    monkeypatch.setattr(pdf_columns, "_rows", lambda *_: better)
    assert pdf_columns.refine_amounts(image, rows, Path(), None) == better
    assert pdf_columns.refine_amounts(QtGui.QImage(), rows, Path(), None) == rows
    monkeypatch.setattr(pdf_columns, "_rows", lambda *_: better[:3])
    assert pdf_columns.refine_amounts(image, rows, Path(), None) == rows
