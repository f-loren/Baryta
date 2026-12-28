"""Baryta's window: the ground, the top bar and one place at a time: the contact sheet or Develop."""

import os
from typing import Optional

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget

from negpy.desktop.baryta import keys, tokens as tk
from negpy.desktop.baryta.auto_update import AutoUpdate
from negpy.desktop.baryta.develop import DevelopPage
from negpy.desktop.baryta.dress import dress
from negpy.desktop.baryta.commands import Command, CommandPalette, build_menu
from negpy.desktop.baryta.export_sheet import ExportSheet
from negpy.desktop.baryta.ground import Ground
from negpy.desktop.baryta.guide import GuideSheet
from negpy.desktop.baryta.import_sheet import ImportSheet
from negpy.desktop.view.widgets.elided_label import ElidedLabel
from negpy.desktop.baryta.kit import Pill, Toast, label
from negpy.desktop.baryta.laboratory import Laboratory
from negpy.desktop.baryta.provino import ALL, ContactSheetPage
from negpy.desktop.baryta.report import ReportSheet
from negpy.desktop.baryta import startup_guard
from negpy.desktop.baryta.title_bar import blend_title_bar
from negpy.desktop.view.shortcut_registry import key_for, load_bindings, load_slider_steps, set_current_bindings, set_current_slider_steps
from negpy.desktop.view.update_notice import UpdateNotice
from negpy.infrastructure.display.monitor_profile import detect_monitor_icc
from negpy.kernel.system.brand import APP_NAME, UPSTREAM_NAME, UPSTREAM_REPO
from negpy.kernel.system.i18n import tr
from negpy.kernel.system.text import count_of
from negpy.services.assets import rolls
from negpy.services.assets.thumbnails import asset_thumbnail_key

WINDOW_SIZE = (1440, 900)


class TopBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(tk.TOP_BAR_HEIGHT)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(tk.SPACE_M)
        self.import_button = Pill(tr("Import…"), kind="flat", icon="ph.folder-open")
        self.import_button.setToolTip(tr("Import a roll from a folder, a film scanner or a camera"))
        row.addWidget(self.import_button)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addStretch(1)
        # A long roll name ends in … instead of pushing the buttons out of the bar.
        self.title = label(APP_NAME, bold=True, cls=ElidedLabel)
        self.subtitle = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        for widget in (self.title, self.subtitle):
            widget.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            titles.addWidget(widget)
        titles.addStretch(1)
        row.addLayout(titles, 1)
        self.export_button = Pill(tr("Export…"), icon="ph.export")
        self.export_button.setToolTip(tr("Export the developed photos, each with its own print"))
        self.find_button = Pill(icon="ph.magnifying-glass")
        self.find_button.setAccessibleName(tr("Find a Command"))
        self.find_button.setToolTip(tr("Find any command or Laboratory card"))
        self.more_button = Pill(icon="ph.dots-three")
        self.more_button.setAccessibleName(tr("More"))
        self.more_button.setToolTip(tr("Rare commands, the Laboratory and Preferences"))
        right = (self.export_button, self.find_button, self.more_button)
        # Balances the two sides so the title stays centered over the window.
        width = sum(b.sizeHint().width() for b in right) + 2 * tk.SPACE_M
        row.insertSpacing(1, max(0, width - self.import_button.sizeHint().width()))
        for button in right:
            row.addWidget(button)


class BarytaWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle(APP_NAME)
        self.resize(*WINDOW_SIZE)
        self._restore_checked = False
        self._safe_start = False
        self._launch_request = None
        self._ground_icon = None

        self.ground = Ground()
        self.setCentralWidget(self.ground)
        column = QVBoxLayout(self.ground)
        column.setContentsMargins(tk.WINDOW_MARGIN, 0, tk.WINDOW_MARGIN, tk.WINDOW_MARGIN)
        column.setSpacing(0)
        self.top = TopBar()
        self.bars = QStackedWidget()
        self.bars.addWidget(self.top)
        column.addWidget(self.bars)
        self.places = QStackedWidget()
        column.addWidget(self.places, 1)
        repo = controller.session.repo
        # Bindings load before the pages: their buttons show the keys.
        keys.seed(repo)
        set_current_bindings(load_bindings(repo))
        set_current_slider_steps(load_slider_steps(repo))
        self.toast = Toast(self.ground)
        self.contact_sheet = ContactSheetPage(controller, self.toast.show_text)
        self.develop = DevelopPage(controller, self.toast.show_text)
        for stack in (self.bars, self.places):
            # NegPy's app stylesheet paints every QStackedWidget; the ground shows through these.
            stack.setStyleSheet("QStackedWidget { background: transparent; }")
        self.bars.addWidget(self.develop.top_bar)
        self.places.addWidget(self.contact_sheet)
        self.places.addWidget(self.develop)
        self.import_sheet = ImportSheet(controller, self.toast.show_text, self.ground)
        self.laboratory = Laboratory(controller, self.ground)
        self.export_sheet = ExportSheet(controller, self.toast.show_text, self.ground)
        self.guide_sheet = GuideSheet(self.ground)
        self.report_sheet = ReportSheet(self.ground)
        self.palette = CommandPalette(self.commands, self.ground)
        self.top.export_button.clicked.connect(self.open_export)
        self.top.find_button.clicked.connect(self.palette.open_sheet)
        self.top.more_button.clicked.connect(self._show_menu)
        self.update_notice = UpdateNotice(self, repo)
        self.auto_update = AutoUpdate(self.update_notice, repo)
        self._shortcuts: list[QShortcut] = []
        self.bind_keys()
        blend_title_bar(self)

        self.top.import_button.clicked.connect(self.import_sheet.open_sheet)
        self.contact_sheet.develop_requested.connect(self._develop_selection)
        self.develop.back_requested.connect(lambda: self.show_place(self.contact_sheet))
        # A roll opens on all its frames with nothing selected; its kept and rejected marks stay.
        self.import_sheet.finished.connect(lambda: self.contact_sheet.marks.set_value(ALL))
        self.import_sheet.finished.connect(lambda: self.show_place(self.contact_sheet))
        self.import_sheet.shown.connect(self.contact_sheet.set_covered)
        self.laboratory.shown.connect(lambda on: self.contact_sheet.set_drawer(self.laboratory.width() if on else 0))
        for sheet in (self.import_sheet, self.export_sheet, self.palette, self.guide_sheet, self.report_sheet):
            sheet.shown.connect(self.contact_sheet.set_covered)
            # Focus goes back to the photos, so P, X and the arrows work again at once.
            sheet.shown.connect(lambda on: on or self.contact_sheet.sheet.setFocus())
        session = controller.session
        session.files_changed.connect(self._refresh_title)
        session.asset_model.dataChanged.connect(lambda *_args: self._refresh_ground())
        session.asset_model.modelReset.connect(self._refresh_title)
        session.file_selected.connect(lambda _path: self._refresh_ground())
        controller.image_updated.connect(self._refresh_ground)
        self._refresh_title()

    def bind_keys(self) -> None:
        """The window's keys from the current bindings; Preferences calls it again after a change."""
        for shortcut in self._shortcuts:
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        self._shortcuts = [
            QShortcut(QKeySequence(key_for(command.shortcut)), self, activated=command.run)
            for command in self.commands(cards=False)
            if command.shortcut and key_for(command.shortcut)
        ]

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._restore_checked:
            self._restore_checked = True
            # The window has a screen only once it shows.
            self.windowHandle().screenChanged.connect(self._read_monitor_profile)
            self._read_monitor_profile()
            QTimer.singleShot(0, self._restore)

    def _read_monitor_profile(self, _screen=None) -> None:
        """The photo on screen goes through the monitor's profile, unless the Laboratory's Export card sets another."""
        self.controller.set_monitor_detected(detect_monitor_icc(self.screen()))

    def _restore(self) -> None:
        """A launch with files opens them; otherwise the last session opens."""
        if self._launch_request is not None:
            request, self._launch_request = self._launch_request, None
            self.controller.open_launch_request(list(request.paths), request.recipe)
        elif self.controller.saved_session_paths():
            self.controller.restore_session()
        else:
            self.import_sheet.open_sheet()

    def open_launch_request(self, request) -> None:
        if not self._restore_checked:
            self._launch_request = request
            return
        self.raise_()
        self.activateWindow()
        self.controller.open_launch_request(list(request.paths), request.recipe)

    def _refresh_title(self) -> None:
        state = self.controller.state
        entry = rolls.roll_for_id(self.controller.session.repo, state.active_roll_id) if state.active_roll_id else None
        files = state.uploaded_files
        name = (entry or {}).get("name") or (os.path.basename(os.path.dirname(files[0]["path"])) if files else "")
        self.top.title.setText(name or APP_NAME)
        self.top.subtitle.setText(count_of(len(files), "photo") if files else tr("No roll open"))

    def _current_asset(self) -> Optional[dict]:
        """The open photo, or the roll's first one: the ground shows the roll before a photo opens."""
        files = self.controller.state.uploaded_files
        path = self.controller.state.current_file_path
        return next((f for f in files if f.get("path") == path), files[0] if files else None)

    def _refresh_ground(self) -> None:
        asset = self._current_asset()
        icon = self.controller.state.thumbnails.get(asset_thumbnail_key(asset)) if asset else None
        if icon is self._ground_icon:
            return
        self._ground_icon = icon
        image = icon.pixmap(icon.availableSizes()[-1]).toImage() if isinstance(icon, QIcon) and icon.availableSizes() else None
        self.ground.set_frame(image)

    def show_place(self, place: QWidget) -> None:
        self.places.setCurrentWidget(place)
        self.bars.setCurrentIndex(1 if place is self.develop else 0)
        if place is self.contact_sheet:
            self.contact_sheet.sheet.setFocus()

    def _develop_selection(self) -> None:
        indices = [i for i in self.contact_sheet.selected_indices() if not self.controller.state.uploaded_files[i].get("excluded")]
        if indices:
            self.develop.open(indices)
            self.show_place(self.develop)

    # --- commands ---

    def commands(self, cards: bool = True) -> list[Command]:
        """Every command of the ⋯ menu, then, for ⌘K, one per Laboratory card."""
        controller = self.controller
        lab = tr("Laboratory")
        listed = [
            Command(tr("Import a Roll…"), self.import_sheet.open_sheet, shortcut="import_roll", menu=True),
            Command(tr("Export…"), self.open_export, shortcut="export", menu=True),
            Command(
                tr("Roll Settings…"), self.open_roll_settings, hint=tr("Film stock, camera and lens"), shortcut="roll_settings", menu=True
            ),
            Command(tr("Contact Sheet…"), controller.request_contact_sheet, shortcut="contact_sheet", menu=True),
            Command(lab, self.laboratory.toggle, hint=tr("Every engine setting"), menu=True, group=True),
            Command(tr("Find a Command…"), self.palette.open_sheet, shortcut="command_palette", menu=True),
            Command(tr("Preferences…"), self.open_preferences, shortcut="open_preferences", menu=True, group=True),
            Command(tr("{app} Guide…", app=APP_NAME), self.guide_sheet.open_sheet, hint=tr("How {app} works", app=APP_NAME), menu=True),
            Command(
                tr("Report an Issue…"),
                self.report_sheet.open_with,
                hint=tr("A bug form on GitHub, with the log"),
                menu=True,
            ),
            *(
                [Command(tr("Use the Graphics Card Again"), self._leave_safe, hint=tr("From the next start"), menu=True)]
                if self._safe_start
                else []
            ),
            Command(self._update_name(), self.update_notice.check_for_updates, shortcut="check_for_updates", menu=True),
            Command(tr("About {app}…", app=APP_NAME), self.show_about, menu=True),
        ]
        if not cards:
            return listed
        return listed + [
            Command(title, lambda c=card: self.laboratory.open_drawer(c), hint=lab) for title, card in self.laboratory.card_titles()
        ]

    def start_safe(self, last_start_failed: bool) -> None:
        """This start runs without the graphics card; after a start that took no input, the report sheet opens on it."""
        self._safe_start = True
        self.bind_keys()
        if last_start_failed:
            QTimer.singleShot(0, self._report_failed_start)

    def _report_failed_start(self) -> None:
        # One sheet at a time: a glass sheet over another shows the text under it.
        self.import_sheet.close_sheet()
        self.report_sheet.open_with(tr("{app} did not respond at the last start. It now starts without the graphics card.", app=APP_NAME))

    def _leave_safe(self) -> None:
        startup_guard.leave_safe()
        self._safe_start = False
        self.toast.show_text(tr("Restart {app} to use the graphics card.", app=APP_NAME))

    def _update_name(self) -> str:
        info = self.update_notice.update_info
        return tr("Update to v{version}…", version=info.version) if info else tr("Check for Updates…")

    def show_about(self) -> None:
        from negpy.kernel.system.version import GITHUB_REPO, get_app_version

        box = QMessageBox(self)
        box.setWindowTitle(tr("About {app}", app=APP_NAME))
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(
            f"<b>{APP_NAME} {get_app_version()}</b><br>"
            f'<a href="https://github.com/{GITHUB_REPO}">github.com/{GITHUB_REPO}</a><br><br>'
            + tr(
                "Based on {value}, free software under the GNU GPL version 3.",
                value=f'<a href="https://github.com/{UPSTREAM_REPO}">{UPSTREAM_NAME}</a>',
            )
        )
        box.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        label = box.findChild(QLabel, "qt_msgbox_label")
        if label is not None:
            label.setOpenExternalLinks(True)
        box.exec()

    def _show_menu(self) -> None:
        button = self.top.more_button
        menu = build_menu(self.commands(cards=False), self)
        menu.exec(button.mapToGlobal(button.rect().bottomRight()) - menu.sizeHint().width() * QPoint(1, 0))

    def open_roll_settings(self) -> None:
        """NegPy's Roll Settings: film stock and gear for the roll or the selection, a match from the folder name filled in."""
        from negpy.desktop.view.widgets.roll_settings_dialog import RollSettingsDialog
        from negpy.services.assets.gear import GearProfiles
        from negpy.services.assets.gear_match import folder_name_for_active_context, match_gear_for_folder

        session = self.controller.session
        state = session.state
        if state.selected_file_idx == -1:
            return
        library = GearProfiles.load_library()
        visible = session.asset_model.visible_actual_indices()
        selected = len([i for i in set(state.selected_indices) if i in visible])
        dialog = RollSettingsDialog(self, state.config, library, sel_count=selected, roll_count=len(visible), repo=session.repo)
        dress(dialog)
        meta = state.config.metadata
        if folder := folder_name_for_active_context(state, session.repo):
            found = match_gear_for_folder(folder, library)
            dialog.apply_detected_gear(
                camera_id="" if meta.camera_id else found.camera_id, film_stock_id="" if meta.film_stock_id else found.film_stock_id
            )
        if dialog.exec() and (rows := dialog.selected_rows()):
            if session.apply_preset_fields(dialog.selected_config(), rows, dialog.scope()):
                self.controller.request_render()

    def open_export(self) -> None:
        self.export_sheet.open_for(self.contact_sheet.selected_indices())

    def open_preferences(self) -> None:
        from negpy.desktop.baryta.preferences import open_preferences

        open_preferences(self, self.controller)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        for sheet in (self.import_sheet, self.export_sheet, self.palette, self.guide_sheet, self.report_sheet):
            if sheet.isVisible():
                sheet.setGeometry(self.ground.rect())
        if self.laboratory.isVisible():
            self.laboratory.place()
        if self.toast.isVisible():
            self.toast.move((self.ground.width() - self.toast.width()) // 2, self.toast.y())
