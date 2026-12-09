"""Import: a sheet over the window that brings a roll in from a folder, a film scanner or a camera.

A folder imports here. The scanner and the camera show NegPy's own controls in Baryta's groups and look. A roll seen for the first time converts itself: every frame renders with its
own edit, so the contact sheet opens in positive.
"""

import os
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.dress import dress
from negpy.desktop.baryta.kit import Field, Fold, Glass, Pill, Progress, Segmented, field_row, label
from negpy.features.process.models import scan_setup_rig
from negpy.kernel.system.i18n import tr
from negpy.kernel.system.text import count_of
from negpy.services.assets import rolls
from negpy.services.assets.library import folder_counts

FOLDER, SCANNER, CAMERA = "folder", "scanner", "camera"
LAST_FOLDER_KEY = "last_open_folder"
SCAN_SOURCE_KEY = "scan_source"
MIN_SCROLL_HEIGHT = 200


def folder_summary(repo, path: str) -> tuple[int, bool]:
    """(scans in *path*, whether *path* is already a roll)."""
    if not path or not os.path.isdir(path):
        return 0, False
    return folder_counts(path)[0], rolls.folder_roll_id_for_path(repo, path) is not None


class FolderPage(QWidget):
    """The folder, and how its scans were made: NegPy's scanning setup, which sets the decode and the print stock."""

    chosen = pyqtSignal()

    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(tk.SPACE_M)
        self.folder = Field(tr("No folder chosen"))
        self.choose = Pill(tr("Choose…"))
        self.choose.setToolTip(tr("Choose the folder that holds the scans of one roll"))
        column.addLayout(field_row(tr("Folder"), self.folder, self.choose))
        capture, light = scan_setup_rig(repo.get_global_setting("scan_setup"))
        self.capture = Segmented([("auto", tr("Auto"), ""), ("camera", tr("Camera"), ""), ("scanner", tr("Film Scanner"), "")])
        self.capture.set_value(capture)
        self.capture.setToolTip(tr("What you scanned with. Auto reads it from each file."))
        column.addLayout(field_row(tr("Capture"), self.capture))
        self.light = Segmented([("white", tr("White Light"), ""), ("narrowband", tr("Narrowband Light"), "")])
        self.light.set_value(light)
        self.light.setToolTip(tr("The light behind the negative: it sets the print stock"))
        column.addLayout(field_row(tr("Light"), self.light))
        self.note = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        self.note.setWordWrap(True)
        column.addWidget(self.note)
        self.choose.clicked.connect(self._choose)
        self.set_folder(repo.get_global_setting(LAST_FOLDER_KEY, "") or "")

    def _choose(self) -> None:
        start = self.folder.text() or self.repo.get_global_setting(LAST_FOLDER_KEY, "") or ""
        path = QFileDialog.getExistingDirectory(self, tr("Import a Roll"), start)
        if path:
            self.set_folder(path)
            self.chosen.emit()

    def set_folder(self, path: str) -> None:
        self.folder.setText(path if path and os.path.isdir(path) else "")
        scans, known = folder_summary(self.repo, self.folder.text())
        self.scans, self.known = scans, known
        if not self.folder.text():
            note = tr("Choose a folder of scans. The contact sheet shows them as positives.")
        elif not scans:
            note = tr("This folder holds no scans. Choose the folder of one roll.")
        elif known:
            note = tr("This roll is already in the library. It opens with its kept and rejected photos.")
        else:
            note = tr("{photos} in this folder. The contact sheet shows them as positives.", photos=count_of(scans, "photo"))
        self.note.setText(note)
        self.chosen.emit()

    def rig(self) -> tuple[str, str]:
        return str(self.capture.value()), str(self.light.value())


class DevicePage(QWidget):
    """A scanner or camera page: NegPy's groups under Baryta's titles, second-level ones in folds, Scan pinned below.

    ``changed`` fires when a group shows, hides, opens or closes, so the sheet can fit it.
    """

    changed = pyqtSignal()

    def __init__(self, panel, groups: list[tuple[str, QWidget]], folds: list[tuple[str, str, list[QWidget]]], parent=None):
        super().__init__(parent)
        self.panel = panel
        # The output folder panel is shared by both devices; the page in front holds it.
        self.output = QWidget()
        QVBoxLayout(self.output).setContentsMargins(0, 0, 0, 0)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(tk.SPACE_M)
        body = QWidget()
        body.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        stack = QVBoxLayout(body)
        stack.setContentsMargins(0, 0, tk.SPACE_M, 0)
        stack.setSpacing(tk.SPACE_S)
        self._titles: list[tuple[QWidget, list[QWidget]]] = []
        for title, group in [*groups, (tr("Output"), self.output)]:
            heading = label(title, size=tk.FONT_GROUP, bold=True)
            stack.addSpacing(tk.SPACE_S)
            stack.addWidget(heading)
            stack.addWidget(group)
            self._titles.append((heading, [group]))
        self.folds: list[Fold] = []
        for title, caption, widgets in folds:
            content = QWidget()
            inner = QVBoxLayout(content)
            inner.setContentsMargins(0, tk.SPACE_XS, 0, tk.SPACE_XS)
            inner.setSpacing(tk.SPACE_M)
            for widget in widgets:
                inner.addWidget(widget)
            fold = Fold(title, caption, content)
            fold.toggled.connect(lambda _on: self.changed.emit())
            stack.addWidget(fold)
            stack.addWidget(content)
            self.folds.append(fold)
            self._titles.append((fold, widgets))
        stack.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        scroll.setMinimumHeight(MIN_SCROLL_HEIGHT)
        self.scroll, self.body = scroll, body
        column.addWidget(scroll)
        column.addWidget(panel.footer)
        panel.footer.show()
        panel.cards_changed.connect(self._sync_titles)
        self._sync_titles()

    def _sync_titles(self) -> None:
        # A panel hides a group or a row its device cannot use; its title or fold goes with it.
        for heading, widgets in self._titles:
            heading.setVisible(any(not w.isHidden() for w in widgets))
        self.changed.emit()


class ImportSheet(QWidget):
    """The veil over the window and the sheet on it. ``finished`` fires when a folder's roll is open."""

    finished = pyqtSignal()
    shown = pyqtSignal(bool)

    def __init__(self, controller, toast, parent: QWidget):
        super().__init__(parent)
        self.controller = controller
        self._toast = toast
        self._importing: Optional[dict] = None
        self._converting: list[str] = []
        self._output = None
        repo = controller.session.repo

        self.panel = Glass(self, sheet=True)
        self.panel.setFixedWidth(tk.SHEET_WIDTH)
        self.panel.setAccessibleName(tr("Import a Roll"))
        column = QVBoxLayout(self.panel)
        column.setContentsMargins(tk.SHEET_PAD, tk.SHEET_PAD, tk.SHEET_PAD, tk.SHEET_PAD)
        column.setSpacing(tk.SPACE_L)
        column.addWidget(label(tr("Import a Roll"), size=tk.FONT_TITLE, bold=True))
        lead = label(tr("Scanner and light come from the last roll. Change only what is different."), color=tk.T.ink2)
        lead.setWordWrap(True)
        column.addWidget(lead)
        self.source = Segmented(
            [(FOLDER, tr("From a Folder"), ""), (SCANNER, tr("From a Scanner"), ""), (CAMERA, tr("From a Scanlight"), "")]
        )
        self.source.setToolTip(tr("Where the scans come from: a folder on disk, a film scanner, or a camera over a Scanlight or light box"))
        column.addWidget(self.source)
        self.pages = QStackedWidget()
        # A QFrame takes NegPy's app ground from its stylesheet unless told otherwise.
        self.pages.setStyleSheet("QStackedWidget { background: transparent; }")
        self.folder_page = FolderPage(repo)
        self.pages.addWidget(self.folder_page)
        self._device_pages: dict[str, DevicePage] = {}
        column.addWidget(self.pages)
        self.progress = Progress()
        self.progress_note = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        column.addWidget(self.progress)
        column.addWidget(self.progress_note)
        foot = QHBoxLayout()
        foot.setSpacing(tk.SPACE_S)
        foot.addStretch(1)
        self.cancel = Pill(tr("Cancel"))
        self.go = Pill(kind="primary")
        foot.addWidget(self.cancel)
        foot.addWidget(self.go)
        column.addLayout(foot)

        self.source.changed.connect(self._show_source)
        self.folder_page.chosen.connect(self._refresh_footer)
        self.cancel.clicked.connect(self.close_sheet)
        self.go.clicked.connect(self.start_import)
        worker = controller.discovery_worker
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_loaded)
        worker.error.connect(self._on_failed)
        controller.thumbnail_activity_changed.connect(lambda key: key or self._convert())
        self._set_busy(False)
        self.hide()

    # --- showing ---

    def open_sheet(self) -> None:
        self.folder_page.set_folder(
            self.folder_page.folder.text() or self.controller.session.repo.get_global_setting(LAST_FOLDER_KEY, "") or ""
        )
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self._place()
        (self.go if self.go.isEnabled() else self.folder_page.choose).setFocus()

    def close_sheet(self) -> None:
        if self._importing is None:
            self.hide()

    def _show_source(self, source: str) -> None:
        if source != FOLDER and source not in self._device_pages:
            page = self._device_pages[source] = self._device_page(source)
            self.pages.addWidget(page)
            page.changed.connect(self._place)
        page = self.folder_page if source == FOLDER else self._device_pages[source]
        self.pages.setCurrentWidget(page)
        if source != FOLDER:
            page.output.layout().insertWidget(0, self._output)
            dress(page)
            self.controller.session.repo.save_global_setting(SCAN_SOURCE_KEY, "film" if source == SCANNER else "camera")
            page.panel.on_activated()
        self._refresh_footer()
        self._place()

    def _device_page(self, source: str) -> DevicePage:
        from negpy.desktop.view.sidebar.scan_output import ScanOutputPanel

        if self._output is None:
            self._output = ScanOutputPanel(self.controller.session.repo)
        if source == SCANNER:
            from negpy.desktop.view.sidebar.scan import ScanSidebar

            panel = ScanSidebar(self.controller, self._output)
            return DevicePage(
                panel,
                [(tr("Device"), panel.device_body), (tr("Film & Quality"), panel.quality_body), (tr("Framing"), panel.framing_body)],
                [
                    (tr("File"), tr("Format and file name of each scan"), [panel.output_body]),
                    (tr("Diagnostics"), tr("A log for a bug report"), [panel.debug_log_widget]),
                ],
            )
        from negpy.desktop.view.sidebar.scanlight import ScanlightSidebar

        panel = ScanlightSidebar(self.controller, self._output)
        return DevicePage(panel, [(tr("Camera"), panel.camera_body), (tr("Light"), panel.light_body)], [])

    def _refresh_footer(self) -> None:
        folder = self.source.value() == FOLDER
        self.go.setVisible(folder)
        self.cancel.setText(tr("Cancel") if folder else tr("Close"))
        page = self.folder_page
        if not page.scans:
            self.go.setText(tr("Import"))
        elif page.known:
            self.go.setText(tr("Open Roll"))
        else:
            self.go.setText(tr("Import {photos}", photos=count_of(page.scans, "photo")))
        self.go.setEnabled(folder and page.scans > 0 and self._importing is None)
        self.go.updateGeometry()

    def _set_busy(self, busy: bool) -> None:
        self.progress.setVisible(busy)
        self.progress_note.setVisible(busy)
        for widget in (self.source, self.folder_page, self.cancel):
            widget.setEnabled(not busy)
        self.progress.set_fraction(0.0)
        self._refresh_footer()

    # --- importing a folder ---

    def start_import(self) -> None:
        page = self.folder_page
        path = page.folder.text()
        if not page.scans or self._importing is not None:
            return
        if not os.path.isdir(path):
            page.set_folder("")
            return
        repo = self.controller.session.repo
        repo.save_global_setting(LAST_FOLDER_KEY, path)
        self._importing = {"new": not page.known, "rig": page.rig(), "path": path}
        self.progress_note.setText(tr("Reading the scans…"))
        self._set_busy(True)
        self.controller.open_library_folder(path)

    def _on_progress(self, current: int, total: int, _name: str) -> None:
        if self._importing is not None and total:
            self.progress.set_fraction(current / total)

    def _on_loaded(self, assets) -> None:
        # Connected after the controller's own slot, so the frames are in the session.
        if self._importing is None:
            return
        folder = os.path.normcase(os.path.normpath(self._importing["path"]))
        if assets and not any(os.path.normcase(os.path.dirname(a.get("path", ""))) == folder for a in assets):
            return  # another load, such as a scan or the last session, finished first
        job, self._importing = self._importing, None
        capture, light = job["rig"]
        if (capture, light) != scan_setup_rig(self.controller.session.repo.get_global_setting("scan_setup")):
            # After the load: the setup rewrites the open session's frames, which are now this roll's.
            self.controller.apply_scan_setup(capture, light)
        self._set_busy(False)
        self.hide()
        self.finished.emit()
        if job["new"]:
            self._converting = [a["hash"] for a in self.controller.state.uploaded_files]
            self._toast(tr("Imported: {photos}. They convert to positives now.", photos=count_of(len(self._converting), "photo")))
            self._convert()

    def _on_failed(self, message: str) -> None:
        if self._importing is None:
            return
        self._importing = None
        self._set_busy(False)
        self._toast(message)

    def _convert(self) -> None:
        """Render every new frame with its own edit, once the quick previews are in."""
        controller = self.controller
        if self._converting and not controller._thumbnail_queue_active:
            hashes, self._converting = self._converting, []
            controller.refresh_thumbnails_for(hashes)

    # --- layout and keys ---

    def _place(self) -> None:
        self.panel.setMinimumHeight(0)
        self.panel.setMaximumHeight(16777215)
        height = self.panel.sizeHint().height()
        page = self.pages.currentWidget()
        if isinstance(page, DevicePage):
            # The device page scrolls inside the sheet, which keeps a margin to the window's edges.
            height += page.body.sizeHint().height() - page.scroll.sizeHint().height()
            height = min(height, self.height() - 2 * tk.SPACE_XL)
        self.panel.setFixedHeight(height)
        self.panel.move((self.width() - self.panel.width()) // 2, min(tk.SHEET_TOP, max(tk.SPACE_XL, (self.height() - height) // 2)))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._place()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.shown.emit(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self.shown.emit(False)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close_sheet()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.go.isVisible():
            self.start_import()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        # The veil takes the click, so the contact sheet behind it never does.
        event.accept()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), tk.T.veil)
        p.end()
