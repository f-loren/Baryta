"""Baryta's own interface (negpy/desktop/baryta): tokens, the ground and the contact sheet."""

import os
import re
from pathlib import Path

import numpy as np
import pytest
from PyQt6.QtCore import QModelIndex, QRect, Qt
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


def test_the_focus_ring_of_a_cell_leaves_its_photo_uncovered(monkeypatch):
    from PyQt6.QtGui import QPainter
    from PyQt6.QtWidgets import QStyle, QStyleOptionViewItem

    sheet = ContactSheet(NegativeScans())
    sheet.setModel(_roll([""]))
    photo = QImage(64, 64, QImage.Format.Format_RGB32)
    photo.fill(QColor(200, 200, 200))
    monkeypatch.setattr(sheet, "picture", lambda *_args: photo)
    monkeypatch.setattr(sheet, "hasFocus", lambda: True)
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, 240, 160)
    option.state = QStyle.StateFlag.State_HasFocus
    shown = QImage(240, 160, QImage.Format.Format_RGB32)
    p = QPainter(shown)
    sheet.itemDelegate().paint(p, option, sheet.model().index(0, 0))
    p.end()
    assert shown.pixelColor(120, 80) == QColor(200, 200, 200)


def test_the_window_reads_the_profile_of_the_monitor_it_shows_on(monkeypatch):
    from unittest.mock import MagicMock

    from PyQt6.QtWidgets import QMainWindow

    from negpy.desktop.baryta import window as module

    monkeypatch.setattr(module, "detect_monitor_icc", lambda screen: b"icc")
    monkeypatch.setattr(module.BarytaWindow, "__init__", lambda self: QMainWindow.__init__(self))
    monkeypatch.setattr(module.BarytaWindow, "_restore", lambda self: None)
    monkeypatch.setattr(module.BarytaWindow, "resizeEvent", lambda self, event: None)
    window = module.BarytaWindow()
    window.controller, window._restore_checked = MagicMock(), False
    window.show()
    window.controller.set_monitor_detected.assert_called_once_with(b"icc")
    window.windowHandle().screenChanged.emit(window.screen())
    assert window.controller.set_monitor_detected.call_count == 2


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
            self.state = SimpleNamespace(uploaded_files=[], selected_indices=[0])
            self.discovery_worker = Worker()
            self._thumbnail_queue_active = False
            self.opened, self.rigs, self.refreshed = [], [], []

        def open_library_folder(self, path):
            self.opened.append(path)

        def apply_scan_setup(self, capture, light):
            self.rigs.append((capture, light, list(self.state.selected_indices)))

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
    repo = _Repo({"scan_setup": {"light": "white"}})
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
    assert controller.rigs == [(None, "narrowband", [0, 1])] and sheet.isHidden() and toasts
    assert controller.state.selected_indices == [0], "the roll opens with its first photo selected, not all of them"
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


def test_a_remembered_scanner_sets_up_new_rolls_and_leaves_known_ones(tmp_path):
    from negpy.services.assets.rolls import ROLLS_KEY

    new, known = _scans(tmp_path / "new", 1), _scans(tmp_path / "known", 1)
    repo = _Repo({"baryta_import_capture": "scanner", ROLLS_KEY: {"r1": {"kind": "folder", "folder_path": known}}})
    for folder, rigs in ((new, [("scanner", None, [0])]), (known, [])):
        sheet, controller, _toasts, _window = _import_sheet(repo)
        sheet.open_sheet()
        sheet.folder_page.set_folder(folder)
        sheet.start_import()
        controller.state.uploaded_files = [{"hash": "a"}]
        controller.discovery_worker.finished.emit([])
        assert controller.rigs == rigs


def test_the_strips_grow_lighter_or_harder_to_the_right_and_name_grades():
    from negpy.desktop.baryta.proof import DENSITY, GRADE, LADDERS, band_text, grade_number, nearest_band

    assert list(LADDERS[DENSITY]) == sorted(LADDERS[DENSITY], reverse=True)
    assert list(LADDERS[GRADE]) == sorted(LADDERS[GRADE], reverse=True)
    assert [grade_number(r) for r in LADDERS[GRADE]] == [0, 1, 2, 3, 4]
    assert band_text(GRADE, 95.0) == "Gr 3 · R95"
    assert band_text(DENSITY, 1.0) == "D 1.0" and band_text(DENSITY, 1.02) == "D 1.02"
    assert LADDERS[DENSITY][nearest_band(LADDERS[DENSITY], 0.75)] == 0.7


def test_next_answers_each_question_with_a_panel_then_the_next_photo():
    from negpy.desktop.baryta.develop import QUESTIONS, next_step

    assert next_step(QUESTIONS, "density", 0, 3) == ("contrast", 0)
    assert next_step(QUESTIONS, "contrast", 0, 3) == ("color", 0)
    assert next_step(QUESTIONS, "dodging", 0, 3) == ("density", 1)
    assert next_step(QUESTIONS, "framing", 1, 3) == ("density", 1), "Framing is off the way: Next starts at Density"
    assert next_step(QUESTIONS, "dodging", 2, 3) is None


def test_an_inverted_slider_runs_low_to_the_right_and_resets_on_a_double_click():
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QKeyEvent, QMouseEvent

    from negpy.desktop.baryta.kit import Slider

    slider = Slider("Grade", "", 50.0, 180.0, step=1.0, text=str, inverted=True)
    slider.resize(300, slider.height())
    slider.set_value(110.0, 110.0)
    assert slider._x(180.0) < slider._x(50.0)
    committed = []
    slider.committed.connect(committed.append)
    slider.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier))
    assert committed == [109.0] and slider.edited()
    point = QPointF(5, 5)
    slider.mouseDoubleClickEvent(
        QMouseEvent(
            QMouseEvent.Type.MouseButtonDblClick,
            point,
            point,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert committed[-1] == 110.0 and not slider.edited()
    slider.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier))
    reset = slider._reset_rect().center()
    for kind in (QMouseEvent.Type.MouseButtonPress, QMouseEvent.Type.MouseButtonRelease):
        event = QMouseEvent(kind, reset, reset, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        (slider.mousePressEvent if kind == QMouseEvent.Type.MouseButtonPress else slider.mouseReleaseEvent)(event)
    assert committed[-2:] == [109.0, 110.0] and not slider.edited()


def test_the_question_bar_writes_every_answer_and_marks_the_edited_ones():
    from dataclasses import replace

    from negpy.desktop.baryta.develop import QuestionBar
    from negpy.domain.models import WorkspaceConfig
    from negpy.features.local.models import LocalMask

    bar = QuestionBar()
    config = WorkspaceConfig()
    bar.show_answers(config, {"density": 1.02})
    assert bar.cells["density"].answer == "D 1.02" and not bar.cells["density"].edited
    assert all(cell.isEnabled() for cell in bar.cells.values())
    assert bar.cells["color"].answer == "Y 0 · M 0" and not bar.cells["color"].edited
    edited = replace(
        config,
        exposure=replace(config.exposure, wb_yellow=0.2, shadow_magenta=-0.1),
        retouch=replace(config.retouch, dust_remove=True),
        local=replace(config.local, masks=(LocalMask(), LocalMask())),
    )
    bar.show_answers(edited, {})
    assert bar.cells["color"].answer == "Y +4 · M 0" and bar.cells["color"].edited, "a shadow filter edits Color too"
    assert bar.cells["cleanup"].edited and bar.cells["dodging"].answer == "2"
    bar.open("contrast")
    assert bar.cells["contrast"].isChecked() and not bar.cells["density"].isChecked()
    bar.show_next(("contrast", 0), 0)
    assert bar.next.text() == "Next: Contrast"
    bar.show_next(("density", 1), 0)
    assert bar.next.text() == "Next: photo 2"


def test_develop_names_negpy_canvas_views_with_its_own_tag():
    from negpy.desktop.view.canvas.overlay import CanvasOverlay

    # DevelopPage replaces these on its canvas, so a NegPy rename must fail here.
    for name in (
        "_draw_peek_badge",
        "_draw_compare_hold",
        "_compare_before_qimage",
        "_compare_before_src",
        "_compare_hold_target_rect",
        "_content_view_rect",
        "_gpu_compare_active",
    ):
        assert callable(getattr(CanvasOverlay, name, None)), name


def test_a_click_on_the_strip_names_its_band():
    from PyQt6.QtCore import QPointF

    from negpy.desktop.baryta.proof import StripView

    view = StripView()
    view.resize(560, 400)
    image = QImage(500, 300, QImage.Format.Format_RGB32)
    view.show_strip(image, ["a", "b", "c", "d", "e"], 2)
    rect = view.picture_rect()
    assert view.band_at(QPointF(rect.left() + 1, rect.center().y())) == 0
    assert view.band_at(QPointF(rect.right() - 1, rect.center().y())) == 4
    assert view.band_at(QPointF(1, 1)) == -1


def _printer():
    from dataclasses import replace
    from types import SimpleNamespace

    import numpy as np
    from PyQt6.QtCore import QObject, pyqtSignal

    from negpy.desktop.baryta.proof import ProofPrinter
    from negpy.domain.models import WorkspaceConfig

    class Worker(QObject):
        strip_finished = pyqtSignal(object, object, object)
        error = pyqtSignal(str)

    class Controller(QObject):
        strip_requested = pyqtSignal(object)

        def __init__(self):
            super().__init__()
            self.render_worker = Worker()
            self.state = SimpleNamespace(
                config=WorkspaceConfig(),
                preview_raw=np.zeros((4, 4, 3), np.float32),
                current_file_hash="h",
                test_strip_pending=False,
                gpu_enabled=False,
                preview_ir=None,
                preview_detect=None,
                preview_orientation=1,
            )
            self.tasks = []
            self._pool_overwrites = 0
            self.strip_requested.connect(self.tasks.append)

        def _shared_texture_taken(self):
            self.taken = self._pool_overwrites

        def _render_memo_key(self, config):
            return repr(config.exposure)

        def _effective_cam_xyz(self):
            return None, None

        def display_transform_params(self):
            from negpy.infrastructure.display.color_spaces import WORKING_COLOR_SPACE

            return WORKING_COLOR_SPACE, None, None

    controller = Controller()
    return ProofPrinter(controller), controller, replace


def test_a_strip_prints_once_per_edit_that_changes_it():
    import numpy as np

    from negpy.desktop.baryta.proof import DENSITY, GRADE, LADDERS

    printer, controller, replace = _printer()
    printer.want(DENSITY)
    assert len(controller.tasks) == 1
    assert controller.taken == 1, "NegPy must know the strip overwrote the photo's texture"
    task = controller.tasks[0]
    assert task.grid == (1, 5) and [o[DENSITY] for o in task.overrides] == list(LADDERS[DENSITY])
    assert printer.image() is None
    controller.render_worker.strip_finished.emit((np.zeros((4, 10, 3), np.float32),) * 4, None, None)
    assert printer.image() is not None
    state = controller.state
    state.config = replace(state.config, exposure=replace(state.config.exposure, density=0.7))
    printer.refresh()
    assert len(controller.tasks) == 1 and printer.image() is not None
    state.config = replace(state.config, exposure=replace(state.config.exposure, grade=95.0))
    printer.refresh()
    assert len(controller.tasks) == 2 and printer.image() is None
    printer.want(GRADE)
    assert len(controller.tasks) == 2, "one print at a time"


def test_a_strip_ignores_results_it_did_not_ask_for():
    import numpy as np

    printer, controller, _replace = _printer()
    controller.render_worker.strip_finished.emit((np.zeros((4, 10, 3), np.float32),) * 4, None, None)
    assert printer.image() is None


def test_a_failed_strip_does_not_stop_the_next_one():
    import numpy as np

    from negpy.desktop.baryta.proof import DENSITY

    printer, controller, _replace = _printer()
    printer.want(DENSITY)
    controller.render_worker.error.emit("boom")
    printer.refresh()
    assert len(controller.tasks) == 2
    controller.render_worker.strip_finished.emit((np.zeros((4, 10, 3), np.float32),) * 4, None, None)
    assert printer.image() is not None


def test_paste_carries_the_look_and_leaves_what_belongs_to_one_frame():
    from negpy.desktop.baryta.develop import paste_rows

    fields = {(row.section, f) for row in paste_rows() for f in row.fields}
    for kept in (("exposure", "density"), ("exposure", "grade"), ("exposure", "wb_yellow"), ("exposure", "paper_profile")):
        assert kept in fields
    assert ("geometry", "autocrop_ratio") not in fields and ("retouch", "dust_remove") in fields
    for own in ("crop_rect", "rotation", "manual_dust_spots", "masks", "local_floors"):
        assert not any(f == own for _section, f in fields), own


def test_the_color_square_moves_by_one_unit_and_resets_on_a_double_click():
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QKeyEvent, QMouseEvent

    from negpy.desktop.baryta.questions import CC_STEP, ColorSquare, filters_text

    square = ColorSquare()
    square.resize(348, 348)
    committed = []
    square.committed.connect(lambda y, m: committed.append((round(y, 4), round(m, 4))))
    square.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier))
    square.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier))
    assert committed[-1] == (CC_STEP, -CC_STEP) and filters_text(square.yellow, square.magenta) == "Y +1 · M −1"
    moved = []
    square.moved.connect(lambda y, m: moved.append((y, m)))
    corner = QPointF(347, 1)
    square.mousePressEvent(
        QMouseEvent(
            QMouseEvent.Type.MouseButtonPress,
            corner,
            corner,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert moved[-1][0] > 0.9 and moved[-1][1] > 0.9, "top right is yellow and magenta"
    square.mouseDoubleClickEvent(
        QMouseEvent(
            QMouseEvent.Type.MouseButtonDblClick,
            corner,
            corner,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert committed[-1] == (0.0, 0.0)


def test_a_segmented_value_with_no_segment_leaves_none_chosen():
    from negpy.desktop.baryta.kit import Segmented

    seg = Segmented([("a", "A", ""), ("b", "B", "")])
    said = []
    seg.changed.connect(said.append)
    seg.set_value("b")
    assert seg.value() == "b" and said == ["b"]
    seg.set_value("z")
    assert seg.value() is None and said == ["b"]


def test_the_paper_strip_prints_each_paper_of_the_film():
    from negpy.desktop.baryta.proof import PAPER, band_text, nearest_band

    printer, controller, _replace = _printer()
    controller.paper_strip_keys = lambda: ["neutral", "ilford_fb_classic"]
    printer.want(PAPER)
    task = controller.tasks[-1]
    assert task.grid == (1, 2) and [o[PAPER] for o in task.overrides] == ["neutral", "ilford_fb_classic"]
    assert band_text(PAPER, "ilford_fb_classic") == "MG FB"
    assert nearest_band(("neutral", "ilford_fb_classic"), "ilford_fb_classic") == 1
    assert nearest_band(("neutral",), "gone") == -1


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

    before = THEME.border_input
    with kit_theme():
        assert QColor(THEME.border_input) == tk.T.track and QColor(THEME.bg_selected) == tk.T.sel
    assert THEME.border_input == before


def test_the_laboratory_dresses_negpy_cards_in_the_kit_look():
    from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    from negpy.desktop.baryta.dress import dress_cards
    from negpy.desktop.view.styles.templates import labeled_toggle, section_subheader
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection
    from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice

    root = QWidget()
    column = QVBoxLayout(root)
    card = CollapsibleSection("Tone")
    body = QWidget()
    rows = QVBoxLayout(body)
    setting = labeled_toggle("", "Half Frame", False, "")
    rows.addWidget(setting)
    tools = QHBoxLayout()
    tool = labeled_toggle("", "Draw", False, "")
    tools.addWidget(tool)
    tools.addWidget(labeled_toggle("", "Oval", False, ""))
    rows.addLayout(tools)
    header = section_subheader("MASKS · 0")
    rows.addWidget(header)
    rows.addWidget(SegmentedChoice((("", "Global"), ("", "Shadows")), ""))
    card.set_content(body)
    column.addWidget(card)
    dress_cards(root)
    root.resize(420, 600)
    root.grab()
    assert card.toggle_button.height() == tk.FOLD_HEIGHT
    assert setting.property("switch") and not tool.property("switch")
    header.setText("MASKS · 2")
    root.grab()


def test_next_keeps_one_width_whatever_it_names():
    from negpy.desktop.baryta.develop import QUESTIONS, QuestionBar

    bar = QuestionBar()
    width = bar.next.minimumWidth()
    for question in QUESTIONS:
        bar.show_next((question.key, 0), 0)
        assert bar.next.minimumWidth() == bar.next.maximumWidth() == width
    bar.show_next(("density", 11), 0)
    assert bar.next.maximumWidth() == width


def test_a_waiting_primary_is_gray_and_a_menu_groups_its_commands():
    from negpy.desktop.baryta.commands import Command, build_menu
    from negpy.desktop.baryta.kit import Pill

    go = Pill("Go", kind="primary")
    go.setEnabled(False)
    assert go._colors()[0] == tk.T.ctl
    menu = build_menu([Command("a", print, menu=True), Command("b", print, menu=True, group=True), Command("c", print)], None)
    assert [a.isSeparator() for a in menu.actions()] == [False, True, False]


def test_hover_eases_in_and_reduce_motion_skips_it(monkeypatch):
    from PyQt6.QtWidgets import QWidget

    from negpy.desktop.baryta import motion

    assert motion.blend(None, None, 0.5) is None
    half = motion.blend(None, QColor(200, 100, 0), 0.5)
    assert (half.red(), half.alpha()) == (200, 128)
    widget = QWidget()
    fade = motion.HoverFade(widget)
    monkeypatch.setattr(motion, "reduce_motion", lambda: True)
    fade.go(True)
    assert fade.value == 1.0 and motion.duration(150) == 0
    widget.show()
    widget.hide()
    assert fade.value == 0.0
    monkeypatch.setattr(motion, "reduce_motion", lambda: False)
    fade.go(True)
    assert fade.value < 1.0 and motion.duration(150) == 150


def test_a_negpy_default_button_is_never_amber():
    from negpy.desktop.baryta.dress import sheet_qss

    primary = re.search(r'QPushButton\[primary="true"\] \{\{?([^}]*)\}', sheet_qss()).group(1)
    assert tk.css(tk.T.accent) not in primary


def test_develop_keeps_no_native_window_on_windows(qapp, monkeypatch):
    """A native window under a sheet takes its clicks on Windows, so nothing in Develop is native."""
    from unittest.mock import MagicMock

    from PyQt6.QtWidgets import QWidget

    from negpy.desktop.baryta.develop import DevelopPage
    from negpy.desktop.session import AppState
    from negpy.desktop.view.canvas import widget as canvas_widget

    monkeypatch.setattr(canvas_widget.sys, "platform", "win32")
    controller = MagicMock()
    controller.state = AppState()
    page = DevelopPage(controller, lambda text: None)
    assert not [w for w in [page, *page.findChildren(QWidget)] if w.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)]


def _develop_page():
    from unittest.mock import MagicMock

    from negpy.desktop.baryta.develop import DevelopPage
    from negpy.desktop.session import AppState

    controller = MagicMock()
    controller.state = AppState()
    controller.display_transform_params.return_value = ("Adobe RGB", None, None)
    return DevelopPage(controller, lambda text: None), controller


def test_develop_turns_the_whole_film_on_the_canvas_as_negpy_does(qapp, monkeypatch):
    from types import SimpleNamespace

    from negpy.desktop.baryta import develop
    from negpy.desktop.view.main_window import MainWindow

    for name in develop.FILM_METHODS:
        assert callable(getattr(MainWindow, name, None)), name
    page, controller = _develop_page()
    controller.film_geometry.return_value = controller.state.config.geometry
    controller.print_awaited = False
    calls = []
    monkeypatch.setattr(page.canvas, "update_buffer", lambda *a, **k: calls.append(k["film"]))
    monkeypatch.setattr(page, "_sync", lambda *a: None)
    texture = SimpleNamespace(width=60, height=40)
    controller.state.preview_raw = np.zeros((40, 60, 3), np.float32)
    controller.state.last_metrics = {"base_positive": texture}
    page._image_updated()
    controller.state.last_metrics = {"base_positive": texture, "rotation_view": controller.state.config.geometry}
    page._image_updated()
    assert calls[0] is None and calls[1] is not None
    controller.state.preview_raw = None
    page._image_updated()
    assert len(calls) == 2, "the film waits for the source it is laid out on"


def test_a_painted_heal_and_the_delete_key_reach_the_repairs(qapp, monkeypatch):
    from PyQt6.QtCore import QEvent
    from PyQt6.QtGui import QKeyEvent
    from PyQt6.QtWidgets import QApplication, QLineEdit, QWidget

    from negpy.desktop.session import ToolMode

    page, controller = _develop_page()
    page.canvas.scratch_completed.emit([(0.1, 0.1), (0.2, 0.2)])
    controller.handle_heal_stroke_completed.assert_called_once()
    deleted = []
    monkeypatch.setattr(page.canvas.overlay, "delete_hovered_heal", lambda: deleted.append(1))
    monkeypatch.setattr(QApplication, "activeWindow", lambda: page.window())
    monkeypatch.setattr(QApplication, "focusWidget", lambda: page)
    monkeypatch.setattr(page, "isVisible", lambda: True)
    event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier)
    assert not page.eventFilter(page, event) and not deleted
    controller.state.active_tool = ToolMode.DUST_PICK
    assert page.eventFilter(page, event) and deleted
    outside, field = QWidget(), QLineEdit()
    monkeypatch.setattr(QApplication, "focusWidget", lambda: outside)
    assert page.eventFilter(outside, event) and len(deleted) == 2, "the Laboratory arms the tool and keeps the focus"
    monkeypatch.setattr(QApplication, "focusWidget", lambda: field)
    assert not page.eventFilter(field, event) and len(deleted) == 2


def test_import_keeps_the_capture_a_user_had_before_each_scan_held_its_own():
    from negpy.kernel.system.brand import IMPORT_CAPTURE_KEY, seed_defaults

    repo = _Repo({"scan_setup": {"capture": "scanner", "light": "white"}})
    seed_defaults(repo)
    assert repo.store[IMPORT_CAPTURE_KEY] == "scanner"
    repo.store[IMPORT_CAPTURE_KEY] = "auto"
    seed_defaults(repo)
    assert repo.store[IMPORT_CAPTURE_KEY] == "auto"


def test_whole_photo_prints_again_after_a_strip_on_the_gpu(qapp, monkeypatch):
    """The strip renders into the texture on the canvas, which then holds its last band."""
    from types import SimpleNamespace

    from negpy.desktop.baryta import proof

    monkeypatch.setattr(proof, "GPUTexture", SimpleNamespace)
    page, controller = _develop_page()
    controller.state.last_metrics = {"base_positive": SimpleNamespace(pooled=True)}
    controller._pool_overwritten.return_value = True
    printer = page.printer
    page.photo.setCurrentWidget(page.strip_view)
    printer._overwrote, printer._in_flight = True, 1
    page._set_view(False)
    controller.request_render.assert_not_called()
    printer._in_flight = 0
    page._sync_photo()
    controller.request_render.assert_called_once_with(keep_overlays=True)
    assert page.photo.currentWidget() is page.strip_view, "the strip stays up until the photo is printed again"
    drawn = []
    monkeypatch.setattr(page.canvas, "gpu_widget", SimpleNamespace(_has_drawable_texture=lambda: True, _draw_now=lambda: drawn.append(1)))
    strip = page.strip_view.image = object()
    page._show_strip()
    assert page.photo.currentWidget() is page.strip_view and page.strip_view.image is strip, "nor does it change on the way"
    controller._pool_overwritten.return_value = False
    page._sync_photo()
    controller.request_render.assert_called_once()
    assert page.photo.currentWidget() is page.canvas and drawn, "the photo is drawn before it shows"
    # A print that fails is not asked for again.
    controller._pool_overwritten.return_value = True
    printer._overwrote = True
    page.photo.setCurrentWidget(page.strip_view)
    printer._failed("")
    controller.request_render.assert_called_once()
    assert page.photo.currentWidget() is page.canvas
