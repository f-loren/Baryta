"""Baryta's own interface (negpy/desktop/baryta): tokens, the ground and the contact sheet."""

import os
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


class _Repo:
    def __init__(self, store=None):
        self.store = dict(store or {})

    def get_global_setting(self, key, default=None):
        return self.store.get(key, default)

    read_global_setting = get_global_setting

    def save_global_setting(self, key, value):
        self.store[key] = value


def _import_sheet(repo):
    from types import SimpleNamespace

    from PyQt6.QtCore import QObject, pyqtSignal
    from PyQt6.QtWidgets import QWidget

    from negpy.desktop.baryta.import_sheet import ImportSheet

    class Worker(QObject):
        progress = pyqtSignal(int, int, str)
        finished = pyqtSignal(list)
        error = pyqtSignal(str)

    class Controller(QObject):
        thumbnail_activity_changed = pyqtSignal(str)

        def __init__(self):
            super().__init__()
            self.session = SimpleNamespace(repo=repo)
            self.state = SimpleNamespace(uploaded_files=[])
            self.discovery_worker = Worker()
            self._thumbnail_queue_active = False
            self.opened, self.rigs, self.refreshed = [], [], []

        def open_library_folder(self, path):
            self.opened.append(path)

        def apply_scan_setup(self, capture, light):
            self.rigs.append((capture, light))

        def refresh_thumbnails_for(self, hashes):
            self.refreshed.append(hashes)

    window = QWidget()
    window.resize(1200, 800)
    controller = Controller()
    toasts = []
    return ImportSheet(controller, toasts.append, window), controller, toasts, window


def _scans(folder, n):
    folder.mkdir()
    for i in range(n):
        (folder / f"f{i}.tif").write_bytes(b"")
    return str(folder)


def test_import_names_the_scans_or_reopens_a_known_roll(tmp_path):
    repo = _Repo()
    sheet, _controller, _toasts, _window = _import_sheet(repo)
    assert not sheet.go.isEnabled()
    sheet.folder_page.set_folder(_scans(tmp_path / "empty", 0))
    assert not sheet.go.isEnabled()
    roll = _scans(tmp_path / "roll", 3)
    sheet.folder_page.set_folder(roll)
    assert sheet.go.isEnabled() and "3" in sheet.go.text()
    from negpy.services.assets.rolls import ROLLS_KEY

    repo.store[ROLLS_KEY] = {"r1": {"kind": "folder", "folder_path": roll}}
    sheet.folder_page.set_folder(roll)
    assert sheet.go.isEnabled() and sheet.go.text() == "Open Roll"


def test_a_new_roll_imports_takes_its_rig_after_the_load_and_converts(tmp_path):
    repo = _Repo({"scan_setup": {"capture": "auto", "light": "white"}})
    sheet, controller, toasts, _window = _import_sheet(repo)
    sheet.open_sheet()
    sheet.folder_page.set_folder(_scans(tmp_path / "roll", 2))
    sheet.folder_page.light.set_value("narrowband")
    sheet.start_import()
    assert controller.opened and not sheet.cancel.isEnabled() and not controller.rigs
    sheet.close_sheet()
    assert not sheet.isHidden()
    controller.discovery_worker.finished.emit([{"path": "/elsewhere/x.tif"}])
    assert not sheet.isHidden() and not controller.rigs
    controller._thumbnail_queue_active = True
    controller.state.uploaded_files = [{"hash": "a"}, {"hash": "b"}]
    controller.discovery_worker.finished.emit([{"path": os.path.join(controller.opened[0], "f0.tif")}])
    assert controller.rigs == [("auto", "narrowband")] and sheet.isHidden() and toasts
    assert not controller.refreshed
    controller._thumbnail_queue_active = False
    controller.thumbnail_activity_changed.emit("")
    assert controller.refreshed == [["a", "b"]]


def test_a_known_roll_opens_without_converting_again(tmp_path):
    from negpy.services.assets.rolls import ROLLS_KEY

    roll = _scans(tmp_path / "roll", 2)
    repo = _Repo({ROLLS_KEY: {"r1": {"kind": "folder", "folder_path": roll}}})
    sheet, controller, _toasts, _window = _import_sheet(repo)
    sheet.folder_page.set_folder(roll)
    sheet.start_import()
    controller.state.uploaded_files = [{"hash": "a"}]
    controller.discovery_worker.finished.emit([])
    controller.thumbnail_activity_changed.emit("")
    assert not controller.refreshed and not controller.rigs


def test_sub_headers_take_sentence_case_and_keep_acronyms():
    from negpy.desktop.baryta.dress import sentence_case

    assert sentence_case("LED LEVELS") == "LED levels"
    assert sentence_case("ESPOSIZIONE FOTOCAMERA") == "Esposizione fotocamera"
    assert sentence_case("LED-PEGEL", nouns_capitalized=True) == "LED-Pegel"


def test_a_device_page_dresses_negpy_rows_and_folds_second_level_settings():
    from PyQt6.QtCore import QObject, pyqtSignal
    from PyQt6.QtWidgets import QVBoxLayout, QWidget

    from negpy.desktop.baryta.dress import dress
    from negpy.desktop.baryta.import_sheet import DevicePage
    from negpy.desktop.view.styles.templates import field_row, section_subheader

    class Panel(QObject):
        cards_changed = pyqtSignal()

        def __init__(self):
            super().__init__()
            self.footer = QWidget()

    panel = Panel()
    group = QWidget()
    rows = QVBoxLayout(group)
    rows.addLayout(field_row("A very long field name", QWidget()))
    header = section_subheader("LED LEVELS")
    rows.addWidget(header)
    log = QWidget()
    page = DevicePage(panel, [("Device", group)], [("Diagnostics", "A log", [log])])
    dress(page)
    caption = rows.itemAt(0).layout().itemAt(0).widget()
    assert caption.width() > tk.FIELD_LABEL_WIDTH and caption.alignment() & Qt.AlignmentFlag.AlignLeft
    assert header.text() == "LED levels"
    fold = page.folds[0]
    assert not fold.isHidden() and fold.content.isHidden()
    fold.setChecked(True)
    assert not fold.content.isHidden()
    log.hide()
    panel.cards_changed.emit()
    assert fold.isHidden() and fold.content.isHidden()


def test_negpy_controls_paint_with_kit_colors_and_get_the_theme_back():
    from negpy.desktop.baryta.dress import kit_theme
    from negpy.desktop.view.styles.theme import THEME

    before = THEME.slider_track
    with kit_theme():
        assert QColor(THEME.slider_track) == tk.T.track and QColor(THEME.bg_selected) == tk.T.sel
    assert THEME.slider_track == before
