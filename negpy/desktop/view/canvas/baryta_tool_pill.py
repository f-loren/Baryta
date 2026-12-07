"""An armed canvas tool shows its row in a pill over the photo, with Done; the bar under the photo keeps its own row."""

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QRectF
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QWidget

from negpy.desktop.view.styles.templates import with_alpha
from negpy.desktop.view.styles.theme import THEME

PILL_ALPHA = 235


class ToolPill(QWidget):
    def __init__(self, canvas: QWidget, row: QWidget) -> None:
        super().__init__(canvas)
        self._canvas, self.row = canvas, row
        layout = QHBoxLayout(self)
        pad = THEME.space_sm
        layout.setContentsMargins(pad, pad, pad, pad)
        layout.addWidget(row)
        row.installEventFilter(self)
        canvas.installEventFilter(self)
        self._navigator = getattr(canvas, "navigator", None)
        if self._navigator is not None:
            self._navigator.installEventFilter(self)
        self.setVisible(not row.isHidden())

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        kind = event.type()
        if obj is self.row and kind in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self.setVisible(not self.row.isHidden())
            self.place()
        elif (
            (obj is self.row and kind == QEvent.Type.LayoutRequest)
            or (obj is self._canvas and kind == QEvent.Type.Resize)
            or (obj is self._navigator and kind in (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Move))
        ):
            self.place()
        return False

    def place(self) -> None:
        """Bottom center of the photo, beside the navigator in the corner, or above it where the
        row does not fit beside it; the tool hint drops first."""
        canvas = self._canvas
        nav = self._navigator
        # The navigator hides as the canvas tears down, after the canvas's wrapper is gone.
        if sip.isdeleted(canvas):
            return
        beside = nav is not None and nav.isVisibleTo(canvas)
        hint = getattr(self.row, "_baryta_hint", None)
        # Decided from size hints, never by trying: each toggle asks for a layout, which calls place again.
        gap = self.row.layout().spacing() + hint.sizeHint().width() if hint is not None else 0
        bare = self.sizeHint().width() - (gap if hint is not None and hint.isVisibleTo(self.row) else 0)
        room = canvas.width() - 2 * THEME.space_lg
        if beside and bare <= room - 2 * (nav.width() + THEME.space_lg):
            room -= 2 * (nav.width() + THEME.space_lg)
            bottom = canvas.height() - THEME.space_lg
        else:
            bottom = nav.y() - THEME.space_sm if beside else canvas.height() - THEME.space_lg
        if hint is not None:
            fits = bare + gap <= room
            if hint.isVisibleTo(self.row) != fits:
                hint.setVisible(fits)
        size = self.sizeHint()
        width = min(size.width(), room)
        self.setGeometry((canvas.width() - width) // 2, bottom - size.height(), width, size.height())
        self.raise_()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(THEME.border_primary), 1))
        painter.setBrush(with_alpha(THEME.bg_dark, PILL_ALPHA))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), THEME.radius_lg, THEME.radius_lg)


def tool_row_on_the_photo(window) -> None:
    """The bar fits the tool row to its width and hides its own row while a tool is armed; here
    the row lives in the pill, so the bar lays out as if no tool were armed."""
    toolbar, canvas = window.toolbar, window.canvas
    row = toolbar._tool_row
    row._baryta_hint = toolbar.tool_hint
    window.tool_pill = ToolPill(canvas, row)
    stand_in = QWidget()
    stand_in.hide()

    def without_the_tool_row(native):
        def call(*args):
            row_held, shown = toolbar._tool_row, toolbar._shown_rows
            toolbar._tool_row, toolbar._shown_rows = stand_in, (False, *shown[1:])
            try:
                return native(*args)
            finally:
                toolbar._tool_row = row_held
                # A call inside can set the rows again; keep what it set.
                if toolbar._shown_rows == (False, *shown[1:]):
                    toolbar._shown_rows = shown

        return call

    toolbar._sync_rows = without_the_tool_row(toolbar._sync_rows)
    toolbar.set_available_width = without_the_tool_row(toolbar.set_available_width)
    native_raise = canvas._raise_floating_widgets

    def raise_floating_widgets() -> None:
        native_raise()
        window.tool_pill.raise_()

    canvas._raise_floating_widgets = raise_floating_widgets
