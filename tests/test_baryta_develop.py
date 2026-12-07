from conftest import FakeController, FakeRepo, FakeWindow


def _right(**settings):
    from negpy.desktop.view.sidebar.baryta_column import apply_column_layout
    from negpy.desktop.view.sidebar.right_panel import RightPanel

    right = RightPanel(FakeController(FakeRepo(**settings)))
    apply_column_layout(right)
    return right


def test_the_scanner_setup_header_shows_only_over_a_visible_rig_card(qapp) -> None:
    from negpy.desktop.view.sidebar.right_panel import RightPanel

    panel = RightPanel(FakeController(FakeRepo())).controls_panel
    for attr in ("demosaic_section", "optics_section", "sensor_section"):
        getattr(panel, attr).setVisible(False)
    panel.modified_synced.emit()
    assert panel.rig_header.isHidden()
    panel.optics_section.setVisible(True)
    panel.modified_synced.emit()
    assert not panel.rig_header.isHidden()


def test_every_card_shows_with_no_advanced_mode(qapp) -> None:
    from negpy.desktop.view.sidebar.right_panel import RightPanel

    right = RightPanel(FakeController(FakeRepo()))
    panel = right.controls_panel
    assert not panel.toning_section.isHidden() and not panel.altproc_section.isHidden()
    assert not hasattr(right, "advanced_footer")


def test_apply_to_roll_offers_every_frame_card(qapp, monkeypatch) -> None:
    from negpy.desktop.view.sidebar.right_panel import RightPanel

    panel = RightPanel(FakeController(FakeRepo())).controls_panel
    asked = []
    monkeypatch.setattr(panel, "_apply_tab", asked.append)
    panel.apply_roll_btn.click()
    assert set(asked[0]) >= {"color", "tone", "paper", "lab", "retouch", "local", "autocrop", "geometry"}


def test_the_column_leads_with_the_roll_line_and_the_sheet_holds_setup_roll_matching_and_presets(qapp) -> None:
    right = _right()
    cp = right.controls_panel
    column = right.develop_scroll.widget().layout()
    order = [column.itemAt(i).widget() for i in range(column.count()) if column.itemAt(i).widget()]
    assert order.index(right.setup_summary.parentWidget()) < order.index(right.switcher.parentWidget())
    assert right.develop_browse.isHidden()
    browse = right.develop_browse.layout()
    widgets = [browse.itemAt(i).widget() for i in range(browse.count())]
    assert widgets.index(cp.film_section) < widgets.index(right.roll_body)
    body = right.roll_body.layout()
    cards = [body.itemAt(i).widget() for i in range(body.count())]
    assert cards.index(cp.baseline_section) < cards.index(cp.presets_section) < cards.index(right.lab_fold)


def test_roll_opens_the_sheet_in_place_of_the_tabs(qapp) -> None:
    right = _right()
    assert "·" in right.setup_summary.text()
    right.roll_btn.click()
    assert right.roll_sheet.is_open and right.switcher.parentWidget().isHidden()
    assert not right.develop_browse.isHidden() and right.roll_btn.isChecked()
    right.roll_btn.click()
    assert not right.roll_sheet.is_open and right.develop_browse.isHidden()
    right.reveal_widget(right.controls_panel.scan_setup_sidebar.light_btn)
    assert right.roll_sheet.is_open
    right.reveal_widget(right.controls_panel.tone_section)
    assert not right.roll_sheet.is_open


def test_four_tabs_show_and_favorites_and_history_open_without_a_button(qapp) -> None:
    right = _right()
    shown = [
        key for key, button in zip(right._tab_keys, right._tab_buttons) if button.parentWidget() is right.switcher and not button.isHidden()
    ]
    assert shown == ["tone", "color", "finish", "retouch"]
    right.show_tab_by_key("history")
    assert right._tab_keys[right.stack.currentIndex()] == "history"


def test_the_closed_analysis_card_shows_the_histogram_strip(qapp) -> None:
    import numpy as np

    right = _right()
    right.analysis_section.set_expanded(False)
    assert not right.histogram_strip.isHidden()
    right.curve_widget.set_output_histogram(np.ones((4, 256)))
    right.histogram_strip.grab()
    right.analysis_section.set_expanded(True)
    assert right.histogram_strip.isHidden()


def test_the_zone_strip_stays_under_the_closed_analysis_header(qapp) -> None:
    right = _right()
    right.analysis_section.set_expanded(False)
    assert right.zone_strip.parentWidget() is not right.chart_well
    assert right.zone_strip not in right.chart_well.shown()
    right.analysis_section.set_expanded(True)
    assert right.zone_strip.parentWidget() is right.chart_well


def test_contrast_shows_no_iso_r_unit(qapp) -> None:
    tone = _right().controls_panel.tone_sidebar
    assert tone.grade_slider.spin.suffix() == ""


def test_scan_opens_from_the_more_menu_once_preferences_turn_it_on(qapp) -> None:
    from negpy.desktop.view.widgets.baryta_top_bar import SHOW_SCAN_SETTING, BarytaTopBar

    def scan_action(bar):
        return next((a for a in bar.more_btn.menu().actions() if a.text() == "Scan"), None)

    right = _right()
    assert scan_action(BarytaTopBar(FakeWindow(right))) is None

    right = _right(**{SHOW_SCAN_SETTING: True})
    bar = BarytaTopBar(FakeWindow(right))
    scan_action(bar).trigger()
    assert right._group_keys[right.group_stack.currentIndex()] == "scan"


def test_the_top_bar_steps_open_the_library_the_light_table_the_frame_and_export(qapp) -> None:
    from negpy.desktop.view.widgets.baryta_top_bar import BarytaTopBar

    right = _right()
    window = FakeWindow(right)
    bar = BarytaTopBar(window)
    group = lambda: right._group_keys[right.group_stack.currentIndex()]  # noqa: E731
    bar.phase.setCurrentIndex(bar.phase.findData("pick"))
    assert window.light_table_active() and group() in ("roll", "frame")
    bar.phase.setCurrentIndex(bar.phase.findData("develop"))
    assert not window.light_table_active() and group() == "frame"
    bar.phase.setCurrentIndex(bar.phase.findData("export"))
    assert group() == "export"
    bar.phase.setCurrentIndex(bar.phase.findData("library"))
    assert group() == "library" and bar.phase.currentData() == "library"
    window.set_light_table(True)
    right.show_tab_by_key("frame")
    assert bar.phase.currentData() == "pick"


def test_the_more_menu_asks_before_it_resets_the_photo(qapp, monkeypatch) -> None:
    from PyQt6.QtWidgets import QMessageBox

    from negpy.desktop.view.widgets.baryta_top_bar import BarytaTopBar

    right = _right()
    bar = BarytaTopBar(FakeWindow(right))
    reset = next(a for a in bar.more_btn.menu().actions() if a.text() == "Reset This Photo…")
    session = right.controller.session
    monkeypatch.setattr(QMessageBox, "exec", lambda box: None)
    reset.trigger()
    session.reset_settings.assert_not_called()
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: next(b for b in box.buttons() if b.text() == "Reset"))
    reset.trigger()
    session.reset_settings.assert_called_once()


def test_develop_shows_the_kept_frames_and_pick_the_whole_roll(qapp) -> None:
    from negpy.desktop.view.widgets.baryta_top_bar import BarytaTopBar

    right = _right()
    window = FakeWindow(right)
    session = right.controller.session
    session.state.uploaded_files = [{"name": n, "keeper": n == "a", "excluded": n == "b"} for n in "abc"]
    model = session.asset_model
    bar = BarytaTopBar(window)
    bar.phase.setCurrentIndex(bar.phase.findData("pick"))
    assert not bar.develop_btn.isHidden() and "1" in bar.develop_btn.text()
    assert model.sheet_filter == "all"
    bar.develop_btn.click()
    assert model.sheet_filter == "keepers" and model.rowCount() == 1
    assert bar.phase.currentData() == "develop" and bar.develop_btn.isHidden()
    session.state.uploaded_files = [{"name": "a", "excluded": True}, {"name": "b"}]
    bar._go("develop")
    assert model.sheet_filter == "unrejected"
    session.state.uploaded_files = [{"name": "a", "excluded": True}]
    bar._count_kept()
    assert not bar.develop_btn.isEnabled()


def test_plain_strip_labels_name_only_the_ends_of_each_ladder() -> None:
    from negpy.desktop.view.baryta_import import plain_strip_labels
    from negpy.features.exposure.analysis import STRIP_DENSITIES, STRIP_GRADES

    pairs = plain_strip_labels()
    assert len(pairs) == len(STRIP_DENSITIES) * len(STRIP_GRADES)
    assert pairs[0] == ("Lighter", "Harder") and pairs[-1] == ("Darker", "Softer")
    assert pairs[1] == ("", "Harder")


def test_the_strip_grows_lighter_to_the_right_like_brightness(monkeypatch) -> None:
    from negpy.desktop.view.baryta_import import plain_strip_labels
    from negpy.features.exposure import analysis
    from negpy.kernel.system.brand import strip_lighter_to_the_right

    monkeypatch.setattr(analysis, "STRIP_DENSITIES", analysis.STRIP_DENSITIES)
    strip_lighter_to_the_right()
    cells = analysis.strip_cells()
    assert cells[0][2] == max(analysis.STRIP_DENSITIES) and cells[len(analysis.STRIP_DENSITIES) - 1][2] == min(analysis.STRIP_DENSITIES)
    assert analysis.strip_nearest_cell(min(analysis.STRIP_DENSITIES), 115.0)[1] == len(analysis.STRIP_DENSITIES) - 1
    pairs = plain_strip_labels()
    assert pairs[0] == ("Darker", "Harder") and pairs[-1] == ("Lighter", "Softer")


def test_seed_defaults_fills_only_unset_settings() -> None:
    from negpy.kernel.system.brand import BARYTA_DEFAULTS, seed_defaults

    repo = FakeRepo(tutorial_seen=False)
    seed_defaults(repo)
    assert repo.get_global_setting("tutorial_seen") is False
    assert repo.get_global_setting("library_autoload_folders") is BARYTA_DEFAULTS["library_autoload_folders"]


def test_the_setup_line_follows_the_cards_after_a_resync(qapp) -> None:
    right = _right(scan_setup={"capture": "camera", "light": "white"})
    right.controls_panel._sync_debounce.timeout.emit()
    assert "Camera" in right.setup_summary.text()
    right.controller.session.repo.save_global_setting("scan_setup", {"capture": "scanner", "light": "white"})
    right.controls_panel._sync_debounce.timeout.emit()
    assert "Film Scanner" in right.setup_summary.text()


def test_with_show_scan_off_nothing_reaches_the_scan_group(qapp) -> None:
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from negpy.desktop.view.sidebar.right_panel import RightPanel
    from negpy.desktop.view.widgets.baryta_top_bar import hide_scan_until_shown
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection

    controller = FakeController(FakeRepo())
    right = RightPanel(controller)
    started = []
    manager = SimpleNamespace(_actions={"tab_scan": 1, "scan_prescan": 2, "scanlight_light": 3, "tab_tone": 4}, bindings={})
    manager.apply_bindings = MagicMock()
    window = SimpleNamespace(
        controller=controller,
        right_panel=right,
        shortcut_manager=manager,
        tutorial_overlay=SimpleNamespace(start=lambda steps, at=0: started.extend(steps)),
    )
    hide_scan_until_shown(window)
    assert list(manager._actions) == ["tab_tone"]
    assert all(s.isHidden() for s in right.scan_page.findChildren(CollapsibleSection))
    right.show_tab_by_key("library")
    right.show_tab_by_key("scan")
    assert right._group_keys[right.group_stack.currentIndex()] == "library"
    window.tutorial_overlay.start([SimpleNamespace(title="Scanning"), SimpleNamespace(title="Tone")])
    assert [s.title for s in started] == ["Tone"]


def test_the_roll_key_opens_develop_on_the_roll_sheet(qapp) -> None:
    right = _right()
    right.show_tab_by_key("roll")
    assert right._group_keys[right.group_stack.currentIndex()] == "frame"
    assert right.roll_sheet.is_open


def test_the_tour_lights_roll_matching_when_the_toolbar_has_no_roll_average(qapp) -> None:
    from types import SimpleNamespace

    from negpy.desktop.view.sidebar.baryta_column import tour_on_the_column

    right = _right()
    started = []
    hidden = SimpleNamespace(isHidden=lambda: True)
    window = SimpleNamespace(
        right_panel=right,
        toolbar=SimpleNamespace(btn_average=hidden),
        tutorial_overlay=SimpleNamespace(start=lambda steps, at=0: started.extend(steps)),
    )
    tour_on_the_column(window)
    step = SimpleNamespace(title="Roll Average", target=None, pre_hook=None)
    window.tutorial_overlay.start([step])
    assert step.target(window) is right.controls_panel.baseline_section


def test_the_develop_steps_walk_the_tabs_then_the_next_frame(qapp) -> None:
    right = _right()
    session = right.controller.session
    session.state.uploaded_files = [{"name": n} for n in "abc"]
    session.asset_model.refresh()
    session.state.selected_file_idx = 0
    steps = right.develop_steps
    key = lambda: right._tab_keys[right._active_index]  # noqa: E731
    steps.go("tone")
    assert steps.back_btn.isHidden() and not steps.copy_btn.isHidden() and not steps.copy_btn.isEnabled()
    for expected in ("color", "finish", "retouch"):
        steps.next()
        assert key() == expected and not steps.back_btn.isHidden() and steps.copy_btn.isHidden()
    assert steps.next_btn.text().strip() == "Next Photo"
    steps.next()
    session.next_file.assert_called_once()
    assert key() == "tone"
    right.show_tab_by_key("finish")
    assert steps._step == "finish"
    right.roll_sheet.open()
    assert steps.back_btn.isHidden() and steps.copy_btn.isHidden() and "Tone" in steps.next_btn.text()
    steps.next()
    assert not right.roll_sheet.is_open and key() == "tone"
    session.state.selected_file_idx = 2
    steps.go("retouch")
    assert steps.next_btn.text().strip() == "Export"
    steps.next()
    assert right._group_keys[right.group_stack.currentIndex()] == "export"


def test_copy_from_previous_takes_the_look_and_keeps_the_crop(qapp) -> None:
    from dataclasses import replace

    from negpy.domain.models import WorkspaceConfig

    right = _right()
    session = right.controller.session
    session.state.uploaded_files = [{"name": n} for n in "ab"]
    session.asset_model.refresh()
    session.state.selected_file_idx = 1
    previous = WorkspaceConfig()
    previous = replace(previous, exposure=replace(previous.exposure, density=previous.exposure.density + 0.3))
    session.config_for_asset.return_value = previous
    current = replace(WorkspaceConfig(), geometry=replace(WorkspaceConfig().geometry, rotation=1))
    session.state.config = current
    right.develop_steps.copy_from_previous()
    written = session.update_config.call_args[0][0]
    assert written.exposure == previous.exposure and written.geometry == current.geometry


def test_the_export_choices_write_the_form_and_follow_it(qapp) -> None:
    from negpy.desktop.view.sidebar.baryta_export import KEYS, matching_choice

    right = _right()
    sidebar = right.export_sidebar
    choice = sidebar._body.itemAt(0).widget()
    for key in ("screens", "printing", "archive"):
        choice.setCurrentIndex(KEYS.index(key))
        assert matching_choice(sidebar.form.values(), sidebar.sidecars_enabled_btn.isChecked()) == key
    assert sidebar.form.values()["export_fmt"] == "TIFF" and sidebar.sidecars_enabled_btn.isChecked()
    choice.setCurrentIndex(KEYS.index("screens"))
    assert sidebar.form.values()["export_target_long_edge_px"] == 2048 and not sidebar.sidecars_enabled_btn.isChecked()
    sidebar.form.quality_spin.setValue(70)
    sidebar.form.fmt_combo.setCurrentIndex(sidebar.form.fmt_combo.findData("PNG"))
    assert choice.currentData() == "custom"


def test_export_takes_the_kept_frames(qapp) -> None:
    from negpy.desktop.view.widgets.baryta_top_bar import BarytaTopBar

    right = _right()
    window = FakeWindow(right)
    right.controller.session.state.uploaded_files = [{"name": n, "keeper": n == "a"} for n in "ab"]
    bar = BarytaTopBar(window)
    bar.phase.setCurrentIndex(bar.phase.findData("export"))
    assert right.controller.session.asset_model.sheet_filter == "keepers"
    assert right.export_sidebar._export_scope == "all"


def test_an_armed_tool_shows_its_row_in_a_pill_over_the_photo(qapp) -> None:
    from PyQt6.QtWidgets import QWidget

    from negpy.desktop.view.canvas.baryta_tool_pill import tool_row_on_the_photo

    window = FakeWindow(_right())
    window.canvas = QWidget()
    window.canvas._raise_floating_widgets = lambda: None
    window.canvas.resize(900, 600)
    toolbar = window.toolbar
    tool_row_on_the_photo(window)
    assert toolbar._tool_row.parentWidget() is window.tool_pill
    assert window.tool_pill.isHidden()
    toolbar._tool_row.show()
    toolbar._shown_rows = (True, False, False, False)
    toolbar._sync_rows()
    assert not window.tool_pill.isHidden()
    # The bar keeps its own row while the tool row is in the pill.
    assert not toolbar._view_row.isHidden()
    assert toolbar._shown_rows == (True, False, False, False)
    toolbar._tool_row.hide()
    assert window.tool_pill.isHidden()


def test_a_narrow_canvas_drops_the_tool_hint_without_a_layout_loop(qapp) -> None:
    from PyQt6.QtWidgets import QApplication, QWidget

    from negpy.desktop.view.canvas.baryta_tool_pill import tool_row_on_the_photo

    window = FakeWindow(_right())
    window.canvas = QWidget()
    window.canvas._raise_floating_widgets = lambda: None
    window.canvas.resize(300, 400)
    window.canvas.show()
    tool_row_on_the_photo(window)
    window.toolbar.tool_hint.setText("A long hint " * 10)
    window.toolbar._tool_row.show()
    for _ in range(20):
        QApplication.processEvents()
    assert not window.toolbar.tool_hint.isVisibleTo(window.toolbar._tool_row)
    window.canvas.resize(3000, 400)
    QApplication.processEvents()
    assert window.toolbar.tool_hint.isVisibleTo(window.toolbar._tool_row)


def test_the_pill_stays_clear_of_the_navigator(qapp) -> None:
    from PyQt6.QtWidgets import QApplication, QWidget

    from negpy.desktop.view.canvas.baryta_tool_pill import tool_row_on_the_photo

    window = FakeWindow(_right())
    canvas = window.canvas = QWidget()
    canvas._raise_floating_widgets = lambda: None
    canvas.navigator = QWidget(canvas)
    canvas.resize(1400, 600)
    canvas.navigator.setGeometry(1180, 450, 200, 130)
    canvas.show()
    tool_row_on_the_photo(window)
    pill = window.tool_pill
    window.toolbar._tool_row.show()
    QApplication.processEvents()
    assert not pill.geometry().intersects(canvas.navigator.geometry())
    # Too narrow to sit beside it: the pill rises above the navigator.
    canvas.resize(700, 600)
    canvas.navigator.setGeometry(480, 450, 200, 130)
    QApplication.processEvents()
    assert not pill.geometry().intersects(canvas.navigator.geometry())
    assert pill.geometry().bottom() < canvas.navigator.y()
    # The canvas lays out the navigator after the pill sees the resize: the pill follows it.
    canvas.resize(700, 500)
    canvas.navigator.setGeometry(480, 350, 200, 130)
    QApplication.processEvents()
    assert pill.geometry().bottom() < canvas.navigator.y()
