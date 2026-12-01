"""The Light Table as a contact sheet: frames apart on the table, each with its number and file name
under it, and a thin outline round a selected frame. It replaces the film-strip look of the Light Table's
delegate and selection marks after FileBrowser builds them, so an upstream merge keeps its own code."""

import os

from PyQt6.QtCore import QModelIndex, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QStyleOptionViewItem

from negpy.desktop.view.sidebar.files import _FilmDelegate, _LightTableDelegate, _ThumbnailDelegate
from negpy.desktop.view.styles.theme import NIGHT_COLORS, THEME

# Half of it is the space between two frames, all of it the space between two rows.
GAP = 20
CAPTION_HEIGHT = 16
CAPTION_OFFSET = 4
OUTLINE_WIDTH = 2
# The outline stands off the picture by this much.
OUTLINE_OFFSET = 4


class ContactSheetDelegate(_LightTableDelegate):
    """The picture at the top of its cell; the number and the file name in the space under it."""

    _BORDER = GAP

    def _window(self, cell: QRect) -> QRect:
        b = self._BORDER
        return QRect(cell.left() + b // 2, cell.top() + b // 2, cell.width() - b, cell.height() - 2 * b)

    def band(self, cell: QRect) -> QRect:
        return cell

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        framed = QStyleOptionViewItem(option)
        framed.rect = self._window(option.rect)
        _ThumbnailDelegate.paint(self, painter, framed, index)
        self._paint_caption(painter, framed.rect, index)

    def _paint_caption(self, painter: QPainter, picture: QRect, index: QModelIndex) -> None:
        path = (index.data(Qt.ItemDataRole.UserRole) or {}).get("path") or ""
        painter.save()
        painter.setPen(QColor(_caption_color(self.parent())))
        font = QFont(painter.font())
        font.setPixelSize(THEME.font_size_small)
        area = QRect(picture.left(), picture.bottom() + CAPTION_OFFSET, picture.width(), CAPTION_HEIGHT)
        number = f"{index.row() + 1:02d}"
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(area, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, number)
        reach = painter.fontMetrics().horizontalAdvance(number) + THEME.space_md
        font.setWeight(QFont.Weight.Normal)
        painter.setFont(font)
        name = painter.fontMetrics().elidedText(os.path.basename(path), Qt.TextElideMode.ElideMiddle, max(0, area.width() - reach))
        painter.drawText(area.adjusted(reach, 0, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)
        painter.restore()


def _caption_color(view) -> str:
    """Dark ink on a light table, light ink on a dark one."""
    table = QColor(getattr(view, "_table_color", THEME.bg_dark))
    return THEME.text_on_accent if table.lightnessF() > 0.5 else NIGHT_COLORS["text_primary"]


def _paint_outlines(view, painter: QPainter, delegate: _FilmDelegate, area: QRect) -> None:
    """A thin outline round each selected frame, the open frame's in its own color."""
    model, selection = view.model(), view.selectionModel()
    rows = {index.row() for index in selection.selectedIndexes()} if selection is not None else set()
    reach = OUTLINE_OFFSET + OUTLINE_WIDTH
    marks = []
    for row in sorted(rows):
        index = model.index(row, 0)
        cell = view.visualRect(index)
        if cell.adjusted(-reach, -reach, reach, reach).intersects(area):
            marks.append((delegate.is_active(index.data(Qt.ItemDataRole.UserRole) or {}), delegate._window(cell)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    # The open frame's outline goes over a selected neighbor's.
    for active, window in sorted(marks, key=lambda mark: mark[0]):
        painter.setPen(QPen(QColor(THEME.border_checked_hover if active else THEME.border_checked), OUTLINE_WIDTH))
        edge = QPainterPath()
        edge.addRoundedRect(QRectF(window).adjusted(-OUTLINE_OFFSET, -OUTLINE_OFFSET, OUTLINE_OFFSET, OUTLINE_OFFSET), 3, 3)
        painter.drawPath(edge)


def contact_sheet_look(window) -> None:
    browser = window.file_browser
    view, delegate = browser.light_table_view, browser._light_table_delegate
    delegate.__class__ = ContactSheetDelegate
    view.STRIP_GAP = 0
    view.SCENE_GAP = GAP
    view._paint_marks = lambda painter, film_delegate, area: _paint_outlines(view, painter, film_delegate, area)
    view._invalidate_slim()
