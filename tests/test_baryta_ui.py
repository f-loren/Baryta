"""Baryta's own interface (negpy/desktop/baryta): tokens, the ground and the contact sheet."""

import re
from pathlib import Path

import pytest
from PyQt6.QtCore import QModelIndex, Qt
from PyQt6.QtGui import QColor, QImage, QStandardItem, QStandardItemModel

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.ground import ground_gray, ground_image
from negpy.desktop.baryta.provino import ALL, KEPT, REJECTED, ContactSheet, NegativeScans, RollFilter, SelectionBar, actual_indices

PACKAGE = Path(__file__).resolve().parents[1] / "negpy" / "desktop" / "baryta"


def _luminance(c: QColor) -> float:
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(c.redF()) + 0.7152 * lin(c.greenF()) + 0.0722 * lin(c.blueF())


def _over(top: QColor, bottom: QColor) -> QColor:
    a = top.alphaF()
    return QColor.fromRgbF(*(a * t + (1 - a) * b for t, b in zip(top.getRgbF()[:3], bottom.getRgbF()[:3])))


def _contrast(a: QColor, b: QColor) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("appearance", ["night", "day"])
def test_captions_keep_4_5_to_1_over_a_white_frame(appearance):
    tk.use(appearance)
    try:
        brightest = ground_gray(255)
        assert brightest <= tk.GROUND_CAP
        panel = _over(tk.T.glass, QColor(brightest, brightest, brightest))
        assert _contrast(tk.T.ink3, panel) >= 4.5
    finally:
        tk.use("night")


def test_the_ground_is_gray_and_capped():
    frame = QImage(64, 40, QImage.Format.Format_RGB32)
    frame.fill(QColor(255, 255, 255))
    ground = ground_image(frame)
    assert ground.format() == QImage.Format.Format_Grayscale8
    assert ground.width() == tk.GROUND_BLUR_WIDTH
    assert QColor(ground.pixel(0, 0)).red() == ground_gray(255)


def test_every_color_and_type_size_is_a_token():
    hex_color = re.compile(r"#[0-9a-fA-F]{6}\b")
    size = re.compile(r"setPixelSize\(\d+\)|font-size:\s*\d+px")
    for path in PACKAGE.glob("*.py"):
        if path.name == "tokens.py":
            continue
        text = path.read_text(encoding="utf-8")
        assert not hex_color.search(text), path.name
        assert not size.search(text), path.name


def _roll(marks: list[str]) -> QStandardItemModel:
    model = QStandardItemModel()
    for i, mark in enumerate(marks):
        item = QStandardItem(f"frame {i}")
        item.setData({"keeper": mark == "keep", "excluded": mark == "reject"}, Qt.ItemDataRole.UserRole)
        model.appendRow(item)
    return model


def test_the_filter_shows_all_kept_or_rejected_frames():
    source = _roll(["keep", "", "reject", "keep"])
    roll = RollFilter()
    roll.setSourceModel(source)
    assert roll.rowCount(QModelIndex()) == 4
    roll.set_mode(KEPT)
    assert [roll.mapToSource(roll.index(r, 0)).row() for r in range(roll.rowCount())] == [0, 3]
    roll.set_mode(REJECTED)
    assert [roll.mapToSource(roll.index(r, 0)).row() for r in range(roll.rowCount())] == [2]
    roll.set_mode(ALL)
    assert roll.rowCount() == 4


@pytest.mark.parametrize("width", [700, 1386, 1910])
def test_the_cells_fill_the_width_in_whole_columns(width):
    sheet = ContactSheet(NegativeScans())
    sheet.setModel(_roll([""] * 30))
    sheet.resize(width, 600)
    sheet.show()
    sheet.doItemsLayout()
    columns = {sheet.visualRect(sheet.model().index(i, 0)).x() for i in range(30)}
    cell = sheet.cell_size().width()
    assert len(columns) > 1
    assert len(columns) * cell <= sheet.viewport().width() < (len(columns) + 1) * cell


def test_develop_counts_only_the_frames_that_are_not_rejected():
    bar = SelectionBar()
    bar.show_selection(5, 1)
    assert bar.develop.isEnabled() and "4" in bar.develop.text()
    bar.show_selection(2, 2)
    assert not bar.develop.isEnabled()
    bar.show_selection(0, 0)
    assert not bar.keep.isVisibleTo(bar) and not bar.develop.isEnabled()


def test_a_sheet_row_names_its_place_in_the_file_list_whatever_the_sort():
    from negpy.desktop.session import AppState, AssetListModel

    state = AppState()
    state.uploaded_files = [
        {"name": n, "path": f"/roll/{n}", "hash": n, "excluded": n == "b.tif"} for n in ("a.tif", "b.tif", "c.tif", "d.tif")
    ]
    assets = AssetListModel(state)
    assets.set_sort_descending(True)
    roll = RollFilter()
    roll.setSourceModel(assets)
    roll.set_mode(ALL)
    first = actual_indices(roll, [roll.index(0, 0)])
    assert [state.uploaded_files[i]["name"] for i in first] == ["d.tif"]
    roll.set_mode(REJECTED)
    assert actual_indices(roll, [roll.index(0, 0)]) == [1]
