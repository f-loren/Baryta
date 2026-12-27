"""NegPy's Preferences with Baryta's rows: Appearance and Updates. NegPy's window-only buttons hide."""

from PyQt6.QtWidgets import QGridLayout, QPushButton, QWidget

from negpy.desktop.baryta.auto_update import AUTO_UPDATE_SETTING
from negpy.desktop.baryta.theme import APPEARANCE_SETTING, APPEARANCES
from negpy.desktop.view.shortcut_registry import (
    load_bindings,
    load_slider_steps,
    save_bindings,
    save_slider_steps,
    set_current_bindings,
    set_current_slider_steps,
)
from negpy.desktop.view.styles.templates import field_label, labeled_toggle
from negpy.desktop.view.widgets.preferences_dialog import PreferencesDialog
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
from negpy.kernel.system.i18n import tr

# NegPy's buttons for its own window's toolbar and docked panels, which Baryta does not have.
WINDOW_ONLY = (tr("Edit Toolbar…"), tr("Reset Panel Layout"))


class BarytaPreferences(PreferencesDialog):
    def _build_interface(self) -> QWidget:
        host = super()._build_interface()
        for button in host.findChildren(QPushButton):
            if button.text().strip() in WINDOW_ONLY:
                button.hide()
        grid = host.layout()
        assert isinstance(grid, QGridLayout)
        row = grid.rowCount()

        self.appearance_choice = SegmentedChoice(
            (("fa5s.moon", tr("Night")), ("fa5s.sun", tr("Day (appearance)"))),
            tr("The colors of the interface, applied when NegPy starts again."),
            data=APPEARANCES,
        )
        saved = self.repo.get_global_setting(APPEARANCE_SETTING, "night")
        self.appearance_choice.setCurrentIndex(max(0, self.appearance_choice.findData(saved)))
        self.appearance_choice.currentChanged.connect(self._on_appearance_changed)
        grid.addWidget(field_label(tr("Appearance")), row, 0)
        grid.addWidget(self.appearance_choice, row, 1)

        self.auto_update_btn = labeled_toggle(
            "fa5s.download",
            tr("Install Updates Automatically"),
            bool(self.repo.get_global_setting(AUTO_UPDATE_SETTING, True)),
            tr("Download a new version in the background and install it when NegPy closes."),
        )
        self.auto_update_btn.toggled.connect(lambda on: self.repo.save_global_setting(AUTO_UPDATE_SETTING, on))
        grid.addWidget(field_label(tr("Updates")), row + 1, 0)
        grid.addWidget(self.auto_update_btn, row + 1, 1)
        return host

    def _on_appearance_changed(self, _index: int) -> None:
        self.repo.save_global_setting(APPEARANCE_SETTING, self.appearance_choice.currentData())
        self._mark_restart()

    def _open_shortcut_editor(self) -> None:
        from negpy.desktop.view.widgets.shortcut_editor import ShortcutEditorDialog

        dialog = ShortcutEditorDialog(load_bindings(self.repo), load_slider_steps(self.repo), self, repo=self.repo)
        if dialog.exec():
            save_bindings(self.repo, dialog.bindings())
            save_slider_steps(self.repo, dialog.slider_steps())
            set_current_bindings(load_bindings(self.repo))
            set_current_slider_steps(load_slider_steps(self.repo))
            rebind = getattr(self._window, "bind_keys", None)
            if rebind is not None:
                rebind()
            # The buttons that show a key read it when they are built.
            self._mark_restart()


def open_preferences(window, controller) -> None:
    dressed_preferences(window, controller).exec()


def dressed_preferences(window, controller) -> BarytaPreferences:
    from negpy.desktop.baryta.dress import KitPaint, dress_cards

    dialog = BarytaPreferences(controller, window)
    dress_cards(dialog)
    # Every toggle here is a setting, so it is a switch, also two to a row.
    paint = dialog.findChild(KitPaint)
    for button in dialog.findChildren(QPushButton):
        if button.isCheckable() and button.text().strip():
            button.installEventFilter(paint)
    return dialog
