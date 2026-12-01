"""Baryta's top bar: the three phases of the work, the open file, Crop, the frame's Reset, and Export.

Every control drives a part of NegPy that already exists; the bar holds no state of its own.
"""

import os

import qtawesome as qta
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget

from negpy.desktop.view.canvas.hud import INFO_BASIC
from negpy.desktop.view.canvas.toolbar import frame_position
from negpy.desktop.view.shortcut_registry import tooltip_with_shortcut
from negpy.desktop.view.styles.templates import TOP_ROW_HEIGHT, labeled_action, labeled_toggle
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.elided_label import ElidedLabel
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
from negpy.kernel.system.i18n import tr
from negpy.services.assets import rolls

# Scan shows on the top bar only once Preferences turns it on: most users scan with another app.
SHOW_SCAN_SETTING = "baryta_show_scan"
SUMMARY_ROW_HEIGHT = 28
# Right panel group -> phase. Groups that belong to no phase (Metadata, Export) leave the choice as it is.
_PHASE_OF_GROUP = {"scan": "scan", "library": "library", "roll": "frame", "frame": "frame"}


class BarytaTopBar(QWidget):
    def __init__(self, window) -> None:
        super().__init__()
        self._window = window
        controller = window.controller
        right = window.right_panel
        self.setFixedHeight(TOP_ROW_HEIGHT)

        phases = [
            ("scan", ("fa5s.camera", tr("Scan"))),
            ("library", ("mdi6.bookshelf", tr("Library"))),
            ("frame", ("fa5s.sliders-h", tr("Develop"))),
        ]
        if not controller.session.repo.get_global_setting(SHOW_SCAN_SETTING, False):
            phases = phases[1:]
            if right._group_keys[right.group_stack.currentIndex()] == "scan":
                right.show_tab_by_key("library")
        self.phase = SegmentedChoice(
            tuple(choice for _key, choice in phases),
            tr("Scan film, pick a roll, or edit the open frame") if len(phases) == 3 else tr("Pick a roll, or edit the open frame"),
            data=tuple(key for key, _choice in phases),
        )
        self.phase.currentChanged.connect(lambda _i: right.show_tab_by_key(self.phase.currentData()))
        right.group_stack.currentChanged.connect(self._follow_panel)
        self._follow_panel(right.group_stack.currentIndex())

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

        self.reset_btn = labeled_action("fa5s.history", tr("Reset"), tr("Discard all edits and return this frame to its default look"))
        self.reset_btn.setObjectName("baryta_reset")
        self.reset_btn.setIcon(qta.icon("fa5s.history", color=THEME.mark_photo))
        self.reset_btn.clicked.connect(controller.session.reset_settings)
        self.export_btn = labeled_action(
            "fa5s.file-export",
            tr("Export"),
            tr("Open the export settings and the metadata, with the button that exports this frame"),
            primary=True,
        )
        self.export_btn.clicked.connect(lambda: right.show_tab_by_key("export"))

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, THEME.space_sm)
        row.setSpacing(THEME.space_sm)
        row.addWidget(self.phase)
        row.addWidget(self.file_label, 1)
        row.addWidget(self.position_label)
        row.addStretch(1)
        row.addWidget(self.crop_btn)
        row.addWidget(self.reset_btn)
        row.addWidget(self.export_btn)

    def _follow_panel(self, index: int) -> None:
        keys = self._window.right_panel._group_keys
        phase = _PHASE_OF_GROUP.get(keys[index]) if 0 <= index < len(keys) else None
        if phase is not None:
            self.phase.blockSignals(True)
            self.phase.setCurrentIndex(self.phase.findData(phase))
            self.phase.blockSignals(False)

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
        if window.state.canvas_info_level == INFO_BASIC:
            left, right = right, ""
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
