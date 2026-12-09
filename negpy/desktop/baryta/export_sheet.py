"""Export: a sheet that sends the developed photos out, each with its own print.

Format, size and folder are the ones of the last export. Every other export setting is
NegPy's Export card in the Laboratory.
"""

import os
from dataclasses import replace
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon, QIntValidator
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import Entry, Field, Pill, Progress, Segmented, Sheet, field_row, footer, label
from negpy.domain.models import ExportFormat, ExportPresetOutputMode, ExportResolutionMode
from negpy.kernel.system.i18n import tr
from negpy.kernel.system.text import count_of
from negpy.services.assets.thumbnails import asset_thumbnail_key

DEVELOPED, THIS, ROLL = "developed", "this", "roll"
TIFF16 = "TIFF16"
EXPORT_ICON = "ph.export"
THUMBS = 8
THUMB_HEIGHT = 56
MAX_LONG_EDGE = 100000


def export_choice(which: str, files: list[dict], selection: list[int], current_hash: Optional[str], saved: set) -> list[dict]:
    """The frames *which* exports; a rejected frame never goes out.

    Developed is the selection's frames with a saved edit, or the roll's when nothing is selected.
    """
    live = [f for f in files if not f.get("excluded")]
    if which == THIS:
        return [f for f in live if f.get("hash") == current_hash][:1]
    if which == ROLL:
        return live
    base = [files[i] for i in selection if 0 <= i < len(files) and not files[i].get("excluded")] if selection else live
    return [f for f in base if f.get("hash") in saved]


def destination(export, files: list[dict]) -> str:
    """The folder the export writes to, as NegPy resolves it for the first frame."""
    source = os.path.dirname(files[0]["path"]) if files and files[0].get("path") else ""
    if export.output_mode == ExportPresetOutputMode.SAME_AS_SOURCE:
        return source
    if export.output_mode == ExportPresetOutputMode.SUBFOLDER_OF_SOURCE:
        return os.path.join(source, export.output_subfolder) if source else export.output_subfolder
    return export.export_path


def format_choice(export) -> str:
    if export.export_fmt == ExportFormat.TIFF and export.export_bit_depth == 16:
        return TIFF16
    return str(export.export_fmt)


def with_format(export, choice: str):
    if choice == TIFF16:
        return replace(export, export_fmt=ExportFormat.TIFF, export_bit_depth=16)
    return replace(export, export_fmt=ExportFormat(choice))


def with_long_edge(export, text: str):
    """A number sets the long edge in pixels; an empty field keeps full size, or the print size the Laboratory set."""
    if text.strip().isdigit() and int(text) > 0:
        return replace(export, export_resolution_mode=ExportResolutionMode.TARGET_PX, export_target_long_edge_px=int(text))
    if export.export_resolution_mode == ExportResolutionMode.TARGET_PX:
        return replace(export, export_resolution_mode=ExportResolutionMode.ORIGINAL)
    return export


class ExportSheet(Sheet):
    def __init__(self, controller, toast, parent: QWidget):
        super().__init__(tr("Export"), parent)
        self.controller = controller
        self._toast = toast
        self._selection: list[int] = []
        self._saved: set = set()
        self._running = False
        self._awaiting = False
        self._done = False
        self._started = False
        self._sent = 0
        column = self.column

        self.title = label(size=tk.FONT_TITLE, bold=True)
        column.addWidget(self.title)
        self.lead = label(color=tk.T.ink2)
        self.lead.setWordWrap(True)
        column.addWidget(self.lead)
        self.strip = QWidget()
        self.strip.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        thumbs = QHBoxLayout(self.strip)
        thumbs.setContentsMargins(0, 0, 0, 0)
        thumbs.setSpacing(tk.SPACE_S)
        self.thumb_labels = []
        for _ in range(THUMBS):
            thumb = QLabel()
            thumb.setFixedHeight(THUMB_HEIGHT)
            thumb.setStyleSheet("background: transparent;")
            thumbs.addWidget(thumb)
            self.thumb_labels.append(thumb)
        thumbs.addStretch(1)
        column.addWidget(self.strip)

        self.form = QWidget()
        self.form.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        form = QVBoxLayout(self.form)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(tk.SPACE_M)
        self.which = Segmented([(DEVELOPED, tr("Developed"), ""), (THIS, tr("This Photo"), ""), (ROLL, tr("Whole Roll"), "")], small=True)
        self.which.setToolTip(tr("Which photos to export. Rejected photos never go out."))
        form.addLayout(field_row(tr("Photos"), self.which))
        self.fmt = Segmented(
            [(str(ExportFormat.JPEG), "JPEG", ""), (TIFF16, tr("TIFF 16-bit"), ""), (str(ExportFormat.PNG), "PNG", "")], small=True
        )
        self.fmt.setToolTip(tr("The file type. Quality, color space and the other formats are in the Laboratory."))
        form.addLayout(field_row(tr("Format"), self.fmt))
        self.long_edge = Entry(tr("Full size"))
        self.long_edge.setValidator(QIntValidator(1, MAX_LONG_EDGE, self.long_edge))
        self.long_edge.setToolTip(tr("The long side of each photo in pixels. Leave it empty for the full size."))
        form.addLayout(field_row(tr("Long edge"), self.long_edge, label("px", color=tk.T.ink3)))
        self.folder = Field(tr("Next to the scans"))
        self.choose = Pill(tr("Choose…"))
        self.choose.setToolTip(tr("Choose the folder the photos go to"))
        form.addLayout(field_row(tr("Folder"), self.folder, self.choose))
        self.note = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        self.note.setWordWrap(True)
        form.addWidget(self.note)
        column.addWidget(self.form)
        self.progress = Progress()
        column.addWidget(self.progress)

        self.cancel = Pill(tr("Cancel"))
        self.go = Pill(kind="primary", icon=EXPORT_ICON)
        column.addLayout(footer(self.cancel, self.go))

        self._fmt_override: Optional[str] = None
        self._folder_override: Optional[str] = None
        self.which.changed.connect(lambda _v: self._refresh())
        self.fmt.changed.connect(self._pick_format)
        self.choose.clicked.connect(self._choose)
        self.cancel.clicked.connect(self._cancel)
        self.go.clicked.connect(self._primary)
        controller.batch_started.connect(self._on_started)
        controller.batch_progress.connect(self._on_progress)
        controller.batch_finished.connect(lambda: QTimer.singleShot(0, self._on_batch_ended))
        controller.export_finished.connect(self._on_finished)

    # --- showing ---

    def open_for(self, selection: list[int]) -> None:
        """Open on *selection* (indices into the roll): its developed photos, or the whole roll when none is developed."""
        if self._running:
            super().open_sheet()
            return
        state = self.controller.state
        self._selection = list(selection)
        self._saved = self.controller.session.repo.saved_hashes([f["hash"] for f in state.uploaded_files if f.get("hash")])
        export = state.config.export
        self._folder_override = None
        self.long_edge.setText(
            str(export.export_target_long_edge_px) if export.export_resolution_mode == ExportResolutionMode.TARGET_PX else ""
        )
        self.long_edge.setPlaceholderText(
            tr("{size} cm at {dpi} dpi", size=f"{export.export_print_size:g}", dpi=export.export_dpi)
            if export.export_resolution_mode == ExportResolutionMode.PRINT
            else tr("Full size")
        )
        choice = format_choice(export)
        # A format the sheet does not offer stays as the Laboratory set it until a segment is picked.
        self._fmt_override = None if choice in (str(ExportFormat.JPEG), TIFF16, str(ExportFormat.PNG)) else choice
        if self._fmt_override is None:
            self.fmt.set_value(choice)
        else:
            self.fmt.clear()
        if export_choice(DEVELOPED, state.uploaded_files, self._selection, None, self._saved):
            self.which.set_value(DEVELOPED)
        else:
            self.which.set_value(ROLL)
        self._set_state(done=False)
        super().open_sheet()
        self.go.setFocus()

    def close_sheet(self) -> None:
        if not self._running:
            super().close_sheet()

    def frames(self) -> list[dict]:
        state = self.controller.state
        return export_choice(str(self.which.value()), state.uploaded_files, self._selection, state.current_file_hash, self._saved)

    def _pick_format(self, _value) -> None:
        self._fmt_override = None
        self._refresh()

    def _refresh(self) -> None:
        frames = self.frames()
        n = len(frames)
        which = self.which.value()
        if which == DEVELOPED:
            self.title.setText(tr("Export {photos}", photos=count_of(n, "developed photo")))
        else:
            self.title.setText(tr("Export {photos}", photos=count_of(n, "photo")))
        if n:
            self.lead.setText(tr("Each photo goes out with its own print. The choices are the ones from last time."))
        elif which == DEVELOPED:
            self.lead.setText(tr("No photo of the selection is developed yet. Choose Whole Roll, or develop a photo first."))
        else:
            self.lead.setText(tr("No photo is open. Choose Developed or Whole Roll."))
        unsaved = sum(1 for f in frames if f.get("hash") not in self._saved)
        note = tr("{photos} without an edit go out with the current settings.", photos=count_of(unsaved, "photo")) if unsaved else ""
        if self._fmt_override:
            note = " ".join(filter(None, [tr("Format: {format}, as the Laboratory sets it.", format=self._fmt_override), note]))
        self.note.setText(note)
        self.note.setVisible(bool(note))
        self.folder.setText(self._folder_override or destination(self.controller.state.config.export, frames))
        self._fill_thumbs(frames)
        self.go.setText(tr("Export {count}", count=n))
        self.go.setEnabled(n > 0)
        self.go.updateGeometry()
        if self.isVisible():
            self.place()

    def _fill_thumbs(self, frames: list[dict]) -> None:
        thumbnails = self.controller.state.thumbnails
        for i, thumb in enumerate(self.thumb_labels):
            icon = thumbnails.get(asset_thumbnail_key(frames[i])) if i < len(frames) else None
            if isinstance(icon, QIcon) and icon.availableSizes():
                pixmap = icon.pixmap(icon.availableSizes()[-1]).scaledToHeight(THUMB_HEIGHT, Qt.TransformationMode.SmoothTransformation)
                thumb.setPixmap(pixmap)
                thumb.setFixedWidth(pixmap.width())
                thumb.show()
            else:
                thumb.hide()

    def _choose(self) -> None:
        start = self.folder.text() or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, tr("Export"), start)
        if path:
            self._folder_override = path
            self._refresh()

    # --- exporting ---

    def _write_settings(self) -> None:
        state = self.controller.state
        export = state.config.export
        if self._fmt_override is None:
            export = with_format(export, str(self.fmt.value()))
        export = with_long_edge(export, self.long_edge.text())
        if self._folder_override:
            export = replace(export, output_mode=ExportPresetOutputMode.ABSOLUTE, export_path=self._folder_override)
        if export != state.config.export:
            # Delivery settings, not an edit: no undo step, and NegPy's Export card reads them back.
            self.controller.session.update_config(replace(state.config, export=export), persist=True, render=False, record_history=False)
            self.controller.config_updated.emit()

    def _go(self) -> None:
        frames = self.frames()
        if not frames or self._running:
            return
        self._write_settings()
        self._started = False
        self._sent = len(frames)
        controller = self.controller
        self._awaiting = True
        if len(frames) == 1 and frames[0].get("hash") == controller.state.current_file_hash:
            controller.request_export()
        else:
            # This sheet already showed what goes out and asked; NegPy's own questions would ask again.
            controller._confirm_bulk_export = lambda _text: True
            controller._confirm_unopened_frames = lambda _files: True
            try:
                controller.request_batch_export(files=frames)
            finally:
                del controller._confirm_bulk_export
                del controller._confirm_unopened_frames
        self._awaiting = False
        if not self._started:
            self._toast(tr("The export did not start."))

    def _on_started(self, _title: str, _abortable: bool) -> None:
        # Only the export this sheet asked for: thumbnails, search indexing or a discovery start batches too.
        if self._awaiting and not self._running:
            self._started = self._running = True
            self.progress.set_fraction(0.0)
            self._set_state(done=False)

    def _on_progress(self, current: int, total: int, _name: str) -> None:
        if self._running and total:
            self.progress.set_fraction(current / total)

    def _on_batch_ended(self) -> None:
        # export_finished follows batch_finished when the export ends by itself; a stop sends only batch_finished.
        if self._running:
            self._running = False
            self._set_state(done=False)
            self._toast(tr("Export stopped."))

    def _on_finished(self, _elapsed: float, errors: list, folder: str) -> None:
        if not self._running:
            return
        self._running = False
        self.progress.set_fraction(1.0)
        written = max(0, self._sent - len(errors))
        self.title.setText(tr("Exported {photos}", photos=count_of(written, "photo")))
        where = folder or self.folder.text()
        text = tr("They are in {folder}, each with its own print.", folder=where)
        if errors:
            text = " ".join(
                [text, tr("{photos} could not be exported: {message}", photos=count_of(len(errors), "photo"), message=errors[0])]
            )
        self.lead.setText(text)
        self._set_state(done=True)

    def _cancel(self) -> None:
        if self._running:
            self.controller.abort_active_batch()
        else:
            self.close_sheet()

    def _set_state(self, done: bool) -> None:
        """The form, the form while it exports, or the result with only Close."""
        self._done = done
        running = self._running
        self.form.setVisible(not done)
        self.strip.setVisible(not done)
        self.progress.setVisible(running)
        for widget in (self.which, self.fmt, self.long_edge, self.choose):
            widget.setEnabled(not running)
        self.cancel.setText(tr("Stop") if running else tr("Cancel"))
        self.cancel.setVisible(not done)
        if done:
            self.go.setText(tr("Close"))
            self.go.set_icon("")
            self.go.setEnabled(True)
            self.go.updateGeometry()
        elif not running:
            self.go.set_icon(EXPORT_ICON)
            self._refresh()
        else:
            self.go.setEnabled(False)
        if self.isVisible():
            self.place()

    def _primary(self) -> None:
        if self._done:
            super().close_sheet()
        else:
            self._go()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.go.isEnabled():
            self.go.click()
        else:
            super().keyPressEvent(event)
