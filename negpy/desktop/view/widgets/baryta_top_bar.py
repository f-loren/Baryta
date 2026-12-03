"""Baryta's top bar: Library and the three steps of the work (Pick, Develop, Export), the open file, Undo and Redo,
Crop, Before / After and the ⋯ menu.

Every control drives a part of NegPy that already exists; the bar holds no state of its own.
"""

import os

import qtawesome as qta
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QWidget

from negpy.desktop.view.canvas.hud import INFO_BASIC
from negpy.desktop.view.canvas.toolbar import frame_position
from negpy.desktop.view.shortcut_registry import tooltip_with_shortcut
from negpy.desktop.view.styles.templates import TOP_ROW_HEIGHT, icon_button, icon_text, labeled_action, labeled_toggle, pin_dialog_default
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.elided_label import ElidedLabel
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
from negpy.kernel.system.i18n import tr
from negpy.services.assets import rolls

# Scan shows in the ⋯ menu only once Preferences turns it on: most users scan with another app.
SHOW_SCAN_SETTING = "baryta_show_scan"
SUMMARY_ROW_HEIGHT = 28
STEPS = ("library", "pick", "develop", "export")


class BarytaTopBar(QWidget):
    def __init__(self, window) -> None:
        super().__init__()
        self._window = window
        controller = window.controller
        right = window.right_panel
        self.setFixedHeight(TOP_ROW_HEIGHT)

        if (
            not controller.session.repo.get_global_setting(SHOW_SCAN_SETTING, False)
            and right._group_keys[right.group_stack.currentIndex()] == "scan"
        ):
            right.show_tab_by_key("library")
        self.phase = SegmentedChoice(
            (
                ("mdi6.bookshelf", tr("Library")),
                ("mdi6.check-circle-outline", tr("Pick")),
                ("fa5s.sliders-h", tr("Develop")),
                ("fa5s.file-export", tr("Export")),
            ),
            tr("Open a roll, pick the frames to keep, develop them, then export them"),
            data=STEPS,
        )
        self.phase.currentChanged.connect(lambda _i: self._go(self.phase.currentData()))
        self.develop_btn = labeled_action(
            "fa5s.sliders-h", tr("Develop"), tr("Develop the frames you keep, or every frame you did not reject"), primary=True
        )
        self.develop_btn.clicked.connect(lambda: self._go("develop"))
        controller.session.files_changed.connect(self._count_kept)
        right.group_stack.currentChanged.connect(self._follow)
        window.central_stack.currentChanged.connect(self._follow)
        self._follow()

        self.file_label = ElidedLabel("")
        self.file_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.file_label.setToolTip(tr("The open frame"))
        self.position_label = QLabel("")
        self.position_label.setStyleSheet(f"color: {THEME.text_hint};")
        controller.image_updated.connect(self._show_file)
        controller.session.files_changed.connect(self._show_file)

        self.crop_btn = labeled_toggle(
            "fa5s.crop-alt", tr("Crop"), False, tooltip_with_shortcut(tr("Crop and straighten the frame"), "manual_crop")
        )
        self.crop_btn.clicked.connect(self._toggle_crop)
        right.crop_view.changed.connect(self.crop_btn.setChecked)

        toolbar = window.toolbar
        self.undo_btn = icon_button("mdi.undo", tooltip_with_shortcut(tr("Undo"), "undo"))
        self.undo_btn.clicked.connect(toolbar.btn_undo.click)
        self.redo_btn = icon_button("mdi.redo", tooltip_with_shortcut(tr("Redo"), "redo"))
        self.redo_btn.clicked.connect(toolbar.btn_redo.click)
        controller.session.state_changed.connect(self._sync_history)
        controller.session.history_changed.connect(self._sync_history)
        self._sync_history()

        self.before_btn = labeled_toggle(
            "fa5s.adjust",
            tr("Before / After"),
            False,
            tooltip_with_shortcut(tr("Before / After: split against the default conversion; drag the divider"), "toggle_compare"),
        )
        self.before_btn.clicked.connect(lambda: toolbar._ov_compare_action.trigger())
        controller.compare_changed.connect(self.before_btn.setChecked)

        # The canvas bar's ⋯ menu moves here: one menu for the whole window.
        self.more_btn = toolbar.btn_overflow
        self.more_btn.setProperty("boxed", True)
        self.more_btn.setFixedSize(self.undo_btn.width(), self.undo_btn.height())
        menu = self.more_btn.menu()
        reset = next(a for a in menu.actions() if a.text().startswith(tr("Reset Settings")))
        reset.setText(tr("Reset This Photo…"))
        reset.triggered.disconnect()
        reset.triggered.connect(self._confirm_reset)
        if controller.session.repo.get_global_setting(SHOW_SCAN_SETTING, False):
            scan = menu.addAction(qta.icon("fa5s.camera", color=THEME.text_primary), tr("Scan"))
            scan.setToolTip(tr("Scan film with a camera or a film scanner"))
            scan.triggered.connect(lambda: self._show_page("scan"))
            menu.insertAction(next(a for a in menu.actions() if a.text().startswith(tr("Preferences…"))), scan)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, THEME.space_sm)
        row.setSpacing(THEME.space_sm)
        row.addWidget(self.phase)
        row.addWidget(self.develop_btn)
        row.addWidget(self.file_label, 1)
        row.addWidget(self.position_label)
        row.addStretch(1)
        row.addWidget(self.undo_btn)
        row.addWidget(self.redo_btn)
        row.addWidget(self.crop_btn)
        row.addWidget(self.before_btn)
        row.addWidget(self.more_btn)

    def _show_page(self, key: str) -> None:
        self._window.right_panel.show_tab_by_key(key)
        self._follow()

    def _go(self, step: str) -> None:
        """Pick is the roll on the Light Table, Develop the open frame, Export the export settings."""
        right = self._window.right_panel
        if step == "library":
            self._show_page("library")
            return
        if step == "export":
            right.show_tab_by_key("export")
            self._show_frames(step)
            # Export takes every frame the strip shows: the kept ones.
            right.export_sidebar._set_export_scope("all", persist=False)
        else:
            from_pick = self._window.light_table_active()
            right.show_tab_by_key("roll" if step == "pick" else "frame")
            self._window.set_light_table(step == "pick")
            self._show_frames(step)
            if step == "develop" and from_pick:
                right.develop_steps.go("roll")
        self._follow()

    def _show_frames(self, step: str) -> None:
        """Pick shows the whole roll; Develop and Export show the kept frames, or every frame not rejected."""
        session = self._window.controller.session
        files = session.state.uploaded_files
        mode = "all" if step == "pick" else "keepers" if any(f.get("keeper") for f in files) else "unrejected"
        self._window.file_browser._apply_sheet_filter(mode, save=False)
        model = session.asset_model
        if step == "develop" and session.state.selected_file_idx not in model.visible_actual_indices() and model.rowCount():
            session.select_file(model.display_to_actual(0))

    def _count_kept(self) -> None:
        files = self._window.controller.session.state.uploaded_files
        kept = sum(1 for f in files if f.get("keeper"))
        self.develop_btn.setText(icon_text(tr("Develop {count} Kept", count=kept) if kept else tr("Develop All")))
        self.develop_btn.setEnabled(any(not f.get("excluded") for f in files))

    def _follow(self, *_args) -> None:
        """The segment follows the page that shows; on the Scan page it keeps the last one."""
        keys = self._window.right_panel._group_keys
        group = keys[self._window.right_panel.group_stack.currentIndex()]
        step = {"library": "library", "export": "export", "metadata": "export", "roll": "develop", "frame": "develop"}.get(group)
        if step == "develop" and self._window.light_table_active():
            step = "pick"
        self._count_kept()
        self.develop_btn.setVisible(step == "pick")
        if step is not None:
            self.phase.blockSignals(True)
            self.phase.setCurrentIndex(self.phase.findData(step))
            self.phase.blockSignals(False)

    def _sync_history(self) -> None:
        state = self._window.controller.session.state
        self.undo_btn.setEnabled(state.undo_index > 0)
        self.redo_btn.setEnabled(state.undo_index < state.max_history_index)

    def _confirm_reset(self) -> None:
        box = QMessageBox(self.window())
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("Reset This Photo"))
        box.setText(tr("Discard all edits and return this frame to its default look?"))
        box.setInformativeText(tr("Undo brings the edits back."))
        cancel = box.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        reset = box.addButton(tr("Reset"), QMessageBox.ButtonRole.DestructiveRole)
        pin_dialog_default(cancel, reset)
        box.exec()
        if box.clickedButton() is reset:
            self._window.controller.session.reset_settings()

    def _toggle_crop(self) -> None:
        crop = self._window.right_panel.crop_view
        crop.toggle()
        self.crop_btn.setChecked(crop.is_open)

    def _show_file(self) -> None:
        """The roll and the file, then the frame's place in the strip."""
        controller = self._window.controller
        state = controller.state
        if not state.current_file_path:
            self.file_label.setText("")
            self.position_label.setText("")
            return
        entry = rolls.roll_for_id(controller.session.repo, state.active_roll_id) if state.active_roll_id else None
        name = os.path.basename(state.current_file_path)
        self.file_label.setText(f"{entry['name']} › {name}" if entry and entry.get("name") else name)
        self.position_label.setText(frame_position(controller.session.asset_model, state.selected_file_idx))


def summary_only_above_photo(window) -> None:
    """At Basic the line above the photo keeps the summary: the file is in the top bar."""
    hud = window.canvas.hud
    native = hud.update_info

    def update_info(left: str, right: str) -> None:
        basic = window.state.canvas_info_level == INFO_BASIC
        if basic:
            left, right = right, ""
        # The summary takes the empty right label's share, so a status message does not cut it.
        hud.layout().setStretchFactor(hud.lbl_left, 2 if basic else 1)
        hud.layout().setStretchFactor(hud.lbl_right, 0 if basic else 1)
        native(left, right)

    hud.update_info = update_info
    hud.lbl_left.setStyleSheet(f"color: {THEME.text_hint}; font-size: {THEME.font_size_small}px; background: transparent;")
    hud.setMinimumHeight(SUMMARY_ROW_HEIGHT)


def hide_scan_until_shown(window) -> None:
    """With Show Scan off, nothing reaches the Scan group: not its tab, its keys, Find or the tour."""
    if window.controller.session.repo.get_global_setting(SHOW_SCAN_SETTING, False):
        return
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection

    right = window.right_panel
    # Find lists a card or slider only while its card shows, and an action only while it has a handler.
    for section in right.scan_page.findChildren(CollapsibleSection):
        section.hide()
    manager = window.shortcut_manager
    for action_id in [a for a in manager._actions if a == "tab_scan" or a.startswith(("scan_", "scanlight_", "lento_"))]:
        del manager._actions[action_id]
    manager.apply_bindings(manager.bindings)

    native_show = right.show_tab_by_key
    right.show_tab_by_key = lambda key: None if key == "scan" else native_show(key)
    native_start = window.tutorial_overlay.start
    scanning = tr("Scanning")
    window.tutorial_overlay.start = lambda steps, at=0: native_start([s for s in steps if s.title != scanning], at)


def find_from_the_menu(window) -> None:
    """Find a Control opens from the ⋯ menu and its shortcut, so the Find field above the column hides."""
    from PyQt6.QtWidgets import QWidget

    # An empty title widget collapses the row; the dock puts it back each time it docks again.
    window.drawer._docked_title = QWidget()
    window.drawer.setTitleBarWidget(window.drawer._docked_title)
