"""The contact sheet: the open roll as prints, chosen like files in the Finder, kept or rejected."""

from typing import Optional

import numpy as np
import qtawesome as qta
from PyQt6.QtCore import (
    QEvent,
    QModelIndex,
    QObject,
    QRect,
    QRectF,
    QRunnable,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QThreadPool,
    pyqtSignal,
)
from PyQt6.QtGui import QIcon, QImage, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractItemView, QHBoxLayout, QListView, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget

from negpy.desktop.baryta import keys, tokens as tk
from negpy.desktop.baryta.kit import Glass, Pill, Segmented, label, text_width
from negpy.desktop.converters import ImageConverter
from negpy.kernel.system.i18n import tr
from negpy.kernel.system.text import count_of
from negpy.services.assets.rolls import unforked_hash
from negpy.services.assets.thumbnails import asset_thumbnail_key

ALL, KEPT, REJECTED = "all", "kept", "rejected"
CELL_MIN_WIDTH = 140
CELL_GAP = 8
NEGATIVE_EDGE = 320
REJECTED_OPACITY = 0.35
TAG_PAD = 6
KEEP_BADGE = 20


def asset_of(index: QModelIndex) -> dict:
    return index.data(Qt.ItemDataRole.UserRole) or {}


class RollFilter(QSortFilterProxyModel):
    """All, Kept or Rejected frames of NegPy's asset model, in its order."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = ALL

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self.invalidateFilter()

    def filterAcceptsRow(self, row: int, parent: QModelIndex) -> bool:  # noqa: N802
        if self._mode == ALL:
            return True
        asset = self.sourceModel().index(row, 0, parent).data(Qt.ItemDataRole.UserRole) or {}
        return bool(asset.get("keeper")) if self._mode == KEPT else bool(asset.get("excluded"))


class _Loaded(QObject):
    done = pyqtSignal(str, QImage)


class _NegativeJob(QRunnable):
    def __init__(self, key: str, asset: dict, signal: _Loaded):
        super().__init__()
        self._key, self._asset, self._signal = key, asset, signal

    def run(self) -> None:
        from negpy.services.assets.thumbnails import decode_bounded_source_preview

        try:
            img = decode_bounded_source_preview(
                self._asset["path"],
                self._asset.get("green_path") or "",
                self._asset.get("blue_path") or "",
                max_edge=NEGATIVE_EDGE,
            )
        except Exception:
            img = None
        if img is not None:
            rgb = np.ascontiguousarray(np.asarray(img.convert("RGB")))
            self._signal.done.emit(self._key, ImageConverter.to_qimage(rgb).copy())


class NegativeScans(QObject):
    """The scans as they were loaded, orange mask included, decoded once when first asked for.

    shortcut: a half frame shows its whole scan; crop it to its half when a user asks.
    """

    loaded = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._images: dict[str, QImage] = {}
        self._asked: set[str] = set()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._signal = _Loaded()
        self._signal.done.connect(self._store)

    def image(self, asset: dict) -> Optional[QImage]:
        key = asset_thumbnail_key(asset)
        if key not in self._images and key not in self._asked and asset.get("path"):
            self._asked.add(key)
            self._pool.start(_NegativeJob(key, dict(asset), self._signal))
        return self._images.get(key)

    def _store(self, key: str, image: QImage) -> None:
        self._images[key] = image
        self.loaded.emit()


def actual_indices(roll: QSortFilterProxyModel, indexes) -> list[int]:
    """Sheet indexes as places in ``uploaded_files``: the asset model's rows are display rows."""
    rows = sorted(roll.mapToSource(i).row() for i in indexes)
    return [roll.sourceModel().display_to_actual(r) for r in rows]


def _cover(painter: QPainter, rect: QRect, image: QImage) -> None:
    """Draw *image* to fill *rect*, cropping the long side."""
    scale = max(rect.width() / image.width(), rect.height() / image.height())
    w, h = image.width() * scale, image.height() * scale
    painter.drawImage(QRectF(rect.x() + (rect.width() - w) / 2, rect.y() + (rect.height() - h) / 2, w, h), image)


class CellDelegate(QStyledItemDelegate):
    def __init__(self, sheet: "ContactSheet"):
        super().__init__(sheet)
        self._sheet = sheet

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return self._sheet.cell_size()

    def paint(self, p: QPainter, option, index: QModelIndex) -> None:
        asset = asset_of(index)
        cell = option.rect.adjusted(CELL_GAP // 2, CELL_GAP // 2, -CELL_GAP // 2, -CELL_GAP // 2)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(cell), tk.RADIUS_CELL, tk.RADIUS_CELL)
        p.setClipPath(clip)
        p.fillRect(cell, Qt.GlobalColor.black)
        image = self._sheet.picture(index, asset)
        rejected = bool(asset.get("excluded"))
        if image is not None:
            if rejected:
                image = image.convertToFormat(QImage.Format.Format_Grayscale8)
                p.setOpacity(REJECTED_OPACITY)
            _cover(p, cell, image)
            p.setOpacity(1.0)
        p.setClipping(False)
        self._tag(p, cell, str(self._sheet.frame_number(index)))
        if asset.get("keeper"):
            badge = QRect(cell.right() - TAG_PAD - KEEP_BADGE, cell.bottom() - TAG_PAD - KEEP_BADGE, KEEP_BADGE, KEEP_BADGE)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tk.T.label)
            p.drawEllipse(badge)
            qta.icon("ph.check-bold", color=tk.T.ink).paint(p, badge.adjusted(3, 3, -3, -3))
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            p.setPen(QPen(tk.T.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(cell).adjusted(1, 1, -1, -1), tk.RADIUS_CELL, tk.RADIUS_CELL)
        if option.state & QStyle.StateFlag.State_HasFocus and self._sheet.hasFocus():
            halo = QPen(tk.T.ring, 3)
            halo.setColor(_alpha(tk.T.ring, 0.25))
            p.setPen(halo)
            p.drawRoundedRect(QRectF(cell).adjusted(-2.5, -2.5, 2.5, 2.5), tk.RADIUS_CELL + 2, tk.RADIUS_CELL + 2)
        p.restore()

    @staticmethod
    def _tag(p: QPainter, cell: QRect, text: str) -> None:
        f = tk.font(tk.FONT_CAPTION, True)
        p.setFont(f)
        w = text_width(text, tk.FONT_CAPTION, True) + 2 * TAG_PAD
        h = p.fontMetrics().height() + 2
        r = QRectF(cell.left() + TAG_PAD, cell.bottom() - TAG_PAD - h, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tk.T.label)
        p.drawRoundedRect(r, 8, 8)
        p.setPen(tk.T.ink)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)


def _alpha(color, a: float):
    c = type(color)(color)
    c.setAlphaF(a)
    return c


class ContactSheet(QListView):
    """The cells. Qt's extended selection is the Finder's: click, Cmd, Shift, a rectangle, the arrows and Cmd+A."""

    def __init__(self, scans: NegativeScans, parent=None):
        super().__init__(parent)
        self._scans = scans
        self.negative = False
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionRectVisible(True)
        self.setFrameShape(QListView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setItemDelegate(CellDelegate(self))
        self.setAccessibleName(tr("Contact sheet"))
        self.viewport().setAutoFillBackground(False)
        self.setStyleSheet("QListView { background: transparent; border: none; }")
        scans.loaded.connect(self.viewport().update)

    def cell_size(self) -> QSize:
        # QListView keeps room for a scroll bar when it lays a row out, shown or not.
        width = max(1, self.viewport().width() - self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent) - 1)
        columns = max(1, width // (CELL_MIN_WIDTH + CELL_GAP))
        w = width // columns
        return QSize(w, round((w - CELL_GAP) * 2 / 3) + CELL_GAP)

    def viewportEvent(self, event) -> bool:  # noqa: N802
        # The viewport, not the view: it narrows when the scroll bar shows.
        if event.type() == QEvent.Type.Resize and self.cell_size() != self.gridSize():
            self.setGridSize(self.cell_size())
        return super().viewportEvent(event)

    def frame_number(self, index: QModelIndex) -> int:
        """The frame's place on the roll, whatever the filter hides."""
        model = self.model()
        return (model.mapToSource(index).row() if isinstance(model, QSortFilterProxyModel) else index.row()) + 1

    def picture(self, index: QModelIndex, asset: dict) -> Optional[QImage]:
        if self.negative:
            return self._scans.image(asset)
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(icon, QIcon) and icon.availableSizes():
            return icon.pixmap(icon.availableSizes()[-1]).toImage()
        return None


class SelectionBar(Glass):
    """Count and scene of the selection, Keep, Reject, All and Develop."""

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 8, 8, 8)
        row.setSpacing(tk.SPACE_S)
        counts = QVBoxLayout()
        counts.setSpacing(0)
        self.count = label(bold=True)
        self.detail = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        counts.addWidget(self.count)
        counts.addWidget(self.detail)
        row.addLayout(counts)
        row.addSpacing(tk.SPACE_M)
        self.keep = Pill(tr("Keep"), key=keys.shown("toggle_keep"))
        self.keep.setToolTip(tr("Keep the selected photos"))
        self.reject = Pill(tr("Reject"), key=keys.shown("toggle_reject"))
        self.reject.setToolTip(tr("Reject the selected photos: they stay out of Develop and Export"))
        self.all = Pill(tr("Select All"), key=_cmd("A"))
        self.all.setToolTip(tr("Select every photo on the sheet"))
        self.paste = Pill(tr("Paste"), key=keys.shown("paste"))
        self.paste.setToolTip(tr("Print the selected photos like the copied photo, each on its own neutral"))
        self.develop = Pill(kind="primary")
        self.develop.setToolTip(tr("Develop the selected photos one at a time"))
        for button in (self.keep, self.reject, self.all, self.paste, self.develop):
            row.addWidget(button)

    def show_selection(self, chosen: int, rejected: int, can_paste: bool = False) -> None:
        self.keep.setVisible(chosen > 0)
        self.reject.setVisible(chosen > 0)
        self.paste.setVisible(chosen > 0 and can_paste)
        if not chosen:
            self.count.setText(tr("No photo selected"))
            self.detail.setText(tr("Click a photo or press {key}", key=_cmd("A")))
        else:
            self.count.setText(count_of(chosen, "photo selected", "photos selected"))
            self.detail.setText(
                count_of(rejected, "rejected photo is not developed", "rejected photos are not developed") if rejected else ""
            )
        self.detail.setVisible(bool(self.detail.text()))
        developing = chosen - rejected
        self.develop.setText(tr("Develop {n}", n=developing) if developing else tr("Develop"))
        self.develop.setEnabled(developing > 0)
        self.develop.updateGeometry()
        self.adjustSize()


def _cmd(key: str) -> str:
    import sys

    return ("⌘" if sys.platform == "darwin" else "Ctrl+") + key


def set_marks(session, indices: list[int], mark: str, on: bool) -> None:
    """``session.toggle_mark`` without its advance to the next photo, which would open it here."""
    other = "excluded" if mark == "keeper" else "keeper"
    for i in indices:
        asset = session.state.uploaded_files[i]
        asset[mark] = on
        if on:
            asset[other] = False
        session.repo.save_file_mark(unforked_hash(asset["hash"]), mark if on else None, file_path=asset.get("path", ""))
    session.asset_model.refresh()
    session.files_changed.emit()


class ContactSheetPage(QWidget):
    """The roll on the table, with the selection bar floating over its bottom edge."""

    develop_requested = pyqtSignal()

    def __init__(self, controller, toast, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.covered = False
        self._toast = toast
        self.scans = NegativeScans(self)
        self.filter = RollFilter(self)
        self.filter.setSourceModel(controller.session.asset_model)

        self.table = Glass(self)
        body = QVBoxLayout(self.table)
        body.setContentsMargins(16, 14, 16, 0)
        body.setSpacing(tk.SPACE_S)
        filters = QHBoxLayout()
        self.marks = Segmented([(ALL, tr("All Photos"), ""), (KEPT, tr("Kept"), ""), (REJECTED, tr("Rejected"), "")], small=True)
        self.view = Segmented([(False, tr("Positive"), ""), (True, tr("Negative"), keys.shown("toggle_negative_peek"))], small=True)
        filters.addWidget(self.marks)
        filters.addStretch(1)
        filters.addWidget(self.view)
        body.addLayout(filters)
        self.sheet = ContactSheet(self.scans)
        self.sheet.setModel(self.filter)
        body.addWidget(self.sheet, 1)
        self.empty = label(color=tk.T.ink3)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(self.empty, 1)

        self.bar = SelectionBar(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)

        self.marks.changed.connect(self._filter_marks)
        self.view.changed.connect(self._set_negative)
        self.sheet.selectionModel().selectionChanged.connect(self._selection_changed)
        self.sheet.doubleClicked.connect(lambda _index: self.develop_requested.emit())
        self.bar.keep.clicked.connect(lambda: self.mark("keeper"))
        self.bar.reject.clicked.connect(lambda: self.mark("excluded"))
        self.bar.all.clicked.connect(self.sheet.selectAll)
        self.bar.paste.clicked.connect(self.paste)
        self.bar.develop.clicked.connect(self.develop_requested)
        for signal in (self.filter.modelReset, self.filter.rowsInserted, self.filter.rowsRemoved, self.filter.layoutChanged):
            signal.connect(self._rows_changed)
        self._rows_changed()
        self.sheet.installEventFilter(self)

    def selected_indices(self) -> list[int]:
        return actual_indices(self.filter, self.sheet.selectionModel().selectedIndexes())

    def selected_assets(self) -> list[dict]:
        files = self.controller.state.uploaded_files
        return [files[i] for i in self.selected_indices() if 0 <= i < len(files)]

    def _selection_changed(self, *_args) -> None:
        indices = self.selected_indices()
        self.controller.session.update_selection(indices)
        self._refresh_bar()

    def _refresh_bar(self) -> None:
        assets = self.selected_assets()
        can_paste = self.controller.state.clipboard is not None
        self.bar.show_selection(len(assets), sum(1 for a in assets if a.get("excluded")), can_paste)
        self._place_bar()

    def _rows_changed(self, *_args) -> None:
        has_rows = self.filter.rowCount() > 0
        self.sheet.setVisible(has_rows)
        self.empty.setVisible(not has_rows)
        mode = self.marks.value()
        self.empty.setText(
            # A sheet over the page says the same thing, and its glass would show this text through.
            ""
            if self.covered
            else tr("No kept photos. Press {key} on a photo to keep it.", key=keys.shown("toggle_keep"))
            if mode == KEPT
            else tr("No rejected photos.")
            if mode == REJECTED
            else tr("Import a roll to see its contact sheet.")
        )
        self.bar.setVisible(self.filter.sourceModel().rowCount() > 0 and not self.covered)
        self._refresh_bar()

    def set_drawer(self, width: int) -> None:
        """Leave *width* free at the right for the Laboratory, so nothing of the sheet shows through it."""
        self.layout().setContentsMargins(0, 0, width + tk.WINDOW_MARGIN if width else 0, 0)
        self.layout().activate()
        self._place_bar()

    def set_covered(self, covered: bool) -> None:
        self.covered = covered
        self._rows_changed()

    def _filter_marks(self, mode: str) -> None:
        self.sheet.clearSelection()
        self.filter.set_mode(mode)

    def _set_negative(self, on: bool) -> None:
        self.sheet.negative = on
        self.sheet.viewport().update()

    def paste(self) -> None:
        """The copied look on every selected photo: density, contrast and color on each one's neutral."""
        from negpy.desktop.baryta.develop import paste_rows

        clip = self.controller.state.clipboard
        indices = self.selected_indices()
        if clip is None or not indices:
            return
        # Develop narrows the session's selection to the photos it opened; Paste takes the sheet's.
        self.controller.session.update_selection(indices)
        n = self.controller.session.apply_preset_fields(clip, paste_rows(), "selection", label=tr("Pasted"))
        if n:
            self.controller.request_render()
            self._toast(tr("Pasted on {photos}, each on its own neutral.", photos=count_of(n, "photo")))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # A copy made in Develop shows Paste here.
        self._refresh_bar()

    def mark(self, mark: str) -> None:
        indices = self.selected_indices()
        if not indices:
            return
        files = self.controller.state.uploaded_files
        clearing = all(files[i].get(mark) for i in indices)
        set_marks(self.controller.session, indices, mark, not clearing)
        n = len(indices)
        if clearing:
            self._toast(tr("Mark removed: {photos}", photos=count_of(n, "photo")))
        elif mark == "keeper":
            self._toast(tr("Kept: {photos}", photos=count_of(n, "photo")))
        else:
            self._toast(tr("Rejected: {photos}. They stay out of Develop and Export.", photos=count_of(n, "photo")))
        self.sheet.viewport().update()
        self._refresh_bar()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.KeyPress and not event.isAutoRepeat():
            if keys.pressed(event, "toggle_keep"):
                self.mark("keeper")
                return True
            if keys.pressed(event, "toggle_reject"):
                self.mark("excluded")
                return True
            if keys.pressed(event, "paste"):
                self.paste()
                return True
            if keys.pressed(event, "toggle_negative_peek"):
                # The key held shows the negative; the segment keeps the view it chose.
                self._set_negative(True)
                return True
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.develop_requested.emit()
                return True
        if (
            kind == QEvent.Type.KeyRelease and not event.isAutoRepeat() and keys.pressed(event, "toggle_negative_peek")
        ) or kind == QEvent.Type.FocusOut:
            self._set_negative(bool(self.view.value()))
            return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._place_bar()

    def _place_bar(self) -> None:
        self.bar.adjustSize()
        table = self.table.geometry()
        self.bar.move(table.x() + (table.width() - self.bar.width()) // 2, self.height() - self.bar.height() - tk.SPACE_XL)
        self.bar.raise_()
