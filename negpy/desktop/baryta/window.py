"""Baryta's window: the ground, the top bar and one place at a time: the contact sheet or Develop."""

import os
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.develop import DevelopPage
from negpy.desktop.baryta.ground import Ground
from negpy.desktop.baryta.import_sheet import ImportSheet
from negpy.desktop.baryta.kit import Pill, Toast, label
from negpy.desktop.baryta.provino import ALL, ContactSheetPage
from negpy.kernel.system.brand import APP_NAME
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
        self.title = label(APP_NAME, bold=True)
        self.subtitle = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        for widget in (self.title, self.subtitle):
            widget.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            titles.addWidget(widget)
        titles.addStretch(1)
        row.addLayout(titles, 1)
        # Balances the left button so the title stays centered over the window.
        row.addSpacing(self.import_button.sizeHint().width())


class BarytaWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle(APP_NAME)
        self.resize(*WINDOW_SIZE)
        self._restore_checked = False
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

        self.top.import_button.clicked.connect(self.import_sheet.open_sheet)
        self.contact_sheet.develop_requested.connect(self._develop_selection)
        self.develop.back_requested.connect(lambda: self.show_place(self.contact_sheet))
        # A roll opens on all its frames with nothing selected; its kept and rejected marks stay.
        self.import_sheet.finished.connect(lambda: self.contact_sheet.marks.set_value(ALL))
        self.import_sheet.finished.connect(lambda: self.show_place(self.contact_sheet))
        self.import_sheet.shown.connect(self.contact_sheet.set_covered)
        session = controller.session
        session.files_changed.connect(self._refresh_title)
        session.asset_model.dataChanged.connect(lambda *_args: self._refresh_ground())
        session.asset_model.modelReset.connect(self._refresh_title)
        session.file_selected.connect(lambda _path: self._refresh_ground())
        controller.image_updated.connect(self._refresh_ground)
        self._refresh_title()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._restore_checked:
            self._restore_checked = True
            QTimer.singleShot(0, self._restore)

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

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.import_sheet.isVisible():
            self.import_sheet.setGeometry(self.ground.rect())
        if self.toast.isVisible():
            self.toast.move((self.ground.width() - self.toast.width()) // 2, self.toast.y())
