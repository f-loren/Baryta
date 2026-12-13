"""The controls of Baryta's interface: pill buttons, segments, glass panels and the toast.

Each one paints itself from ``tokens`` so NegPy's app stylesheet never reaches it.
"""

import math
from typing import Optional

import qtawesome as qta
from PyQt6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetrics, QFontMetricsF, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.motion import HoverFade, blend, duration, reduce_motion
from negpy.kernel.system.i18n import tr

PAD_X = 14
FLAT_PAD_X = 8
ICON_GAP = 8


def icon_pixmap(name: str, color: QColor, size: int = tk.ICON_SIZE):
    return qta.icon(name, color=color).pixmap(QSize(size, size))


def text_width(text: str, size: int = tk.FONT_BASE, bold: bool = False) -> int:
    """The width every kit control sizes and lays out *text* with: the fractional advance rounded up, plus a pixel."""
    return math.ceil(QFontMetricsF(tk.font(size, bold)).horizontalAdvance(text)) + 1 if text else 0


# Text is drawn in a box from text_width; a Retina rasterizer can still spill a fraction past it, so nothing clips it.
TIGHT = Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip | Qt.TextFlag.TextSingleLine


def focus_ring(widget: QWidget) -> bool:
    """Focus that the keyboard moved, as Qt's own styles show it; focus from a click or an opening sheet shows no ring."""
    return widget.hasFocus() and widget.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)


class Pill(QAbstractButton):
    """A 36 px pill: ``normal``, ``primary`` (amber, one per view), ``flat`` or ``segment``.

    ``key`` is the shortcut shown after the label in caption gray.
    """

    def __init__(self, text: str = "", *, kind: str = "normal", icon: str = "", key: str = "", parent=None):
        super().__init__(parent)
        self._kind = kind
        self._icon = icon
        self._key = key
        self.setText(text)
        self.setAccessibleName(text)
        self.setCheckable(kind == "segment")
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._height = tk.CONTROL_HEIGHT
        self._hover = HoverFade(self)

    def set_icon(self, icon: str) -> None:
        self._icon = icon
        self.updateGeometry()
        self.update()

    def set_height(self, height: int) -> None:
        self._height = height
        self.updateGeometry()

    def _bold(self) -> bool:
        return self._kind == "primary" or (self._kind == "segment" and self.isChecked())

    def sizeHint(self) -> QSize:  # noqa: N802
        if not self.text():
            return QSize(self._height, self._height)
        width = text_width(self.text(), bold=True)
        if self._icon:
            width += tk.ICON_SIZE + ICON_GAP
        if self._key:
            width += ICON_GAP // 2 + text_width(self._key, tk.FONT_CAPTION, True)
        pad = FLAT_PAD_X if self._kind == "flat" else PAD_X
        return QSize(width + 2 * pad, self._height)

    def _colors(self, hover: Optional[bool] = None) -> tuple[Optional[QColor], QColor]:
        hover = (self.underMouse() if hover is None else hover) and self.isEnabled()
        t = tk.T
        # Pressed shows on the press, before the release that runs the action.
        if self.isDown() and self._kind != "segment":
            return (t.accent if self._kind == "primary" else t.sel), (t.on_accent if self._kind == "primary" else t.ink)
        if self._kind == "primary":
            if not self.isEnabled():
                # A waiting primary takes the gray of a pill: amber faded to 40% reads as brown, not as off.
                return t.ctl, t.ink
            return (t.accenth if hover else t.accent), t.on_accent
        if self._kind == "flat":
            return None, (t.ink if hover else t.ink2)
        if self._kind == "segment":
            if self.isChecked():
                return t.sel, t.ink
            return None, (t.ink if hover else t.ink2)
        if self.isChecked():
            return t.sel, t.ink
        return (t.ctlh if hover else t.ctl), t.ink

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        (rest_fill, rest_ink), (hover_fill, hover_ink) = self._colors(False), self._colors(True)
        fill, ink = blend(rest_fill, hover_fill, self._hover.value), blend(rest_ink, hover_ink, self._hover.value)
        rect = QRectF(self.rect())
        radius = rect.height() / 2
        if fill is not None:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(rect, radius, radius)
        if focus_ring(self):
            p.setPen(QPen(tk.T.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)
        text_font = tk.font(tk.FONT_BASE, self._bold())
        content = text_width(self.text(), bold=self._bold())
        key_font = tk.font(tk.FONT_CAPTION, True)
        key_w = text_width(self._key, tk.FONT_CAPTION, True) + ICON_GAP // 2 if self._key and self.text() else 0
        icon_w = tk.ICON_SIZE + (ICON_GAP if self.text() else 0) if self._icon else 0
        x = (rect.width() - content - key_w - icon_w) / 2
        if self._icon:
            pm = icon_pixmap(self._icon, ink)
            p.drawPixmap(int(x), int((rect.height() - tk.ICON_SIZE) / 2), pm)
            x += icon_w
        if self.text():
            p.setPen(ink)
            p.setFont(text_font)
            p.drawText(QRectF(x, 0, content, rect.height()), TIGHT, self.text())
            x += content
        if key_w:
            p.setPen(ink if self._kind == "primary" else tk.T.ink3)
            if self._kind == "primary":
                p.setOpacity(p.opacity() * 0.7)
            p.setFont(key_font)
            p.drawText(QRectF(x + ICON_GAP // 2, 0, key_w, rect.height()), TIGHT, self._key)
        p.end()


class Segmented(QWidget):
    """Two to four short choices on a dark rail. ``changed`` carries the chosen value."""

    changed = pyqtSignal(object)

    def __init__(self, choices: list[tuple[object, str, str]], *, small: bool = False, parent=None):
        super().__init__(parent)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._values: list[object] = []
        row = QHBoxLayout(self)
        row.setContentsMargins(2, 2, 2, 2)
        row.setSpacing(2)
        height = tk.SEGMENT_SMALL_HEIGHT if small else tk.SEGMENT_HEIGHT
        for value, label, key in choices:
            button = Pill(label, kind="segment", key=key)
            button.set_height(height)
            self._group.addButton(button, len(self._values))
            self._values.append(value)
            row.addWidget(button)
        self._group.button(0).setChecked(True)
        self._group.idToggled.connect(self._toggled)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def _toggled(self, index: int, on: bool) -> None:
        if on:
            self.changed.emit(self._values[index])

    def value(self) -> object:
        index = self._group.checkedId()
        return self._values[index] if index >= 0 else None

    def set_value(self, value: object) -> None:
        """Check *value*'s segment; a value with no segment leaves none checked and says nothing."""
        if value in self._values:
            self._group.button(self._values.index(value)).setChecked(True)
            return
        self._group.blockSignals(True)
        self._group.setExclusive(False)
        for button in self._group.buttons():
            button.setChecked(False)
        self._group.setExclusive(True)
        self._group.blockSignals(False)

    def clear(self) -> None:
        """No choice shown, for a value none of the segments holds; any click then picks one."""
        self._group.setExclusive(False)
        for button in self._group.buttons():
            button.setChecked(False)
        self._group.setExclusive(True)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tk.T.rail)
        r = QRectF(self.rect())
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.end()


def glass_path(rect: QRectF, radius: float = tk.RADIUS_PANEL) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


class Glass(QWidget):
    """A rounded panel floating over the ground: ``glass`` fill or, for a sheet, ``sheet``; ``opaque`` over other panels."""

    def __init__(self, parent=None, *, sheet: bool = False, opaque: bool = False):
        super().__init__(parent)
        self._sheet = sheet
        self._opaque = opaque
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def sizeHint(self) -> QSize:  # noqa: N802
        # Qt measures a wrapping label at its own wide hint; a fixed-width panel asks for the height at its width.
        width = self.minimumWidth()
        if width == self.maximumWidth() and self.hasHeightForWidth():
            return QSize(width, self.heightForWidth(width))
        return super().sizeHint()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(tk.T.line, 1))
        fill = QColor(tk.T.sheet if self._sheet else tk.T.glass)
        if self._opaque:
            fill.setAlpha(255)
        p.setBrush(fill)
        p.drawPath(glass_path(rect))
        p.end()


def label(text: str = "", *, size: int = tk.FONT_BASE, bold: bool = False, color: Optional[QColor] = None, cls: type = QLabel) -> QLabel:
    widget = cls(text)
    widget.setFont(tk.font(size, bold))
    # In the sheet as well as setFont: NegPy's app stylesheet sizes every QLabel otherwise.
    weight = 600 if bold else 400
    widget.setStyleSheet(f"color: {tk.css(color or tk.T.ink)}; background: transparent; font-size: {size}px; font-weight: {weight};")
    return widget


class Toast(Glass):
    """One line at the top of the window that says what happened, then leaves."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self._text = label()
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 10, 18, 10)
        row.addWidget(self._text)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(tk.TOAST_MS)
        self._timer.timeout.connect(self._leave)
        self._text.setAccessibleName(tr("Status"))
        self._fade = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._fade)
        self._opacity = QPropertyAnimation(self._fade, b"opacity", self)
        self._rise = QPropertyAnimation(self, b"pos", self)
        for animation in (self._opacity, self._rise):
            animation.setDuration(duration(tk.TOAST_FADE_MS))
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._opacity.finished.connect(lambda: self._fade.opacity() == 0 and self.hide())
        self.hide()

    def show_text(self, text: str) -> None:
        self._text.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        end = QPoint((parent.width() - self.width()) // 2, tk.TOP_BAR_HEIGHT + tk.SPACE_M)
        self.raise_()
        # A toast already showing changes its words in place; a new one fades in and rises 8 px.
        if not self.isVisible():
            self.move(end + QPoint(0, 0 if reduce_motion() else tk.SPACE_S))
            self._fade.setOpacity(0.0)
            self.show()
        self._rise.stop()
        self._rise.setStartValue(self.pos())
        self._rise.setEndValue(end)
        self._rise.start()
        self._animate_to(1.0)
        self._timer.start()

    def _leave(self) -> None:
        self._animate_to(0.0)

    def _animate_to(self, opacity: float) -> None:
        self._opacity.stop()
        self._opacity.setStartValue(self._fade.opacity())
        self._opacity.setEndValue(opacity)
        self._opacity.start()


class Field(QWidget):
    """A 36 px read-only field: the value on a dark well, elided in the middle, or a placeholder in caption gray."""

    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self._text = ""
        self._placeholder = placeholder
        self.setFixedHeight(tk.CONTROL_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(placeholder)

    def text(self) -> str:
        return self._text

    def setText(self, text: str) -> None:  # noqa: N802
        self._text = text
        self.setToolTip(text)
        self.setAccessibleDescription(text)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(tk.T.line, 1))
        p.setBrush(tk.T.field)
        p.drawRoundedRect(rect, tk.RADIUS_FIELD, tk.RADIUS_FIELD)
        p.setFont(tk.font())
        inner = rect.adjusted(tk.SPACE_M, 0, -tk.SPACE_M, 0)
        shown = self._text or self._placeholder
        p.setPen(tk.T.ink if self._text else tk.T.ink3)
        elided = p.fontMetrics().elidedText(shown, Qt.TextElideMode.ElideMiddle, int(inner.width()))
        p.drawText(inner, Qt.AlignmentFlag.AlignVCenter, elided)
        p.end()


def field_row(name: str, *widgets: QWidget) -> QHBoxLayout:
    """A field's name in a 110 px column, then the field and its buttons."""
    row = QHBoxLayout()
    row.setSpacing(tk.SPACE_M)
    caption = label(name, color=tk.T.ink2)
    caption.setFixedWidth(tk.FIELD_LABEL_WIDTH)
    row.addWidget(caption)
    for widget in widgets:
        row.addWidget(widget)
    if not any(w.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding for w in widgets):
        row.addStretch(1)
    return row


class Progress(QWidget):
    """A thin track that fills from the left; ``set_fraction(None)`` shows it empty."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fraction = 0.0
        self.setFixedHeight(tk.PROGRESS_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(tr("Progress"))

    def set_fraction(self, fraction: Optional[float]) -> None:
        self._fraction = min(1.0, max(0.0, fraction or 0.0))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(self.rect())
        radius = rect.height() / 2
        p.setBrush(tk.T.track)
        p.drawRoundedRect(rect, radius, radius)
        if self._fraction > 0:
            p.setBrush(tk.T.ring)
            p.drawRoundedRect(QRectF(rect.x(), rect.y(), max(rect.height(), rect.width() * self._fraction), rect.height()), radius, radius)
        p.end()


class Slider(QWidget):
    """One value: icon, name, the edited dot and the value on top; a track filled from the default to the knob under them.

    ``inverted`` puts the low end on the right. ``moved`` fires while the knob travels, ``committed`` on release,
    a key or a reset (the reset icon or a double click).
    """

    moved = pyqtSignal(float)
    committed = pyqtSignal(float)

    def __init__(self, name: str, icon: str, low: float, high: float, *, step: float, text, inverted: bool = False, parent=None):
        super().__init__(parent)
        self._name, self._icon = name, icon
        self._low, self._high, self._step = low, high, step
        self._text = text
        self._inverted = inverted
        self._value = self._default = low
        self._dragging = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setAccessibleName(name)
        self.setFixedHeight(QFontMetrics(tk.font()).height() + tk.SPACE_S + tk.SLIDER_KNOB + 2)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def value(self) -> float:
        return self._value

    def set_value(self, value: float, default: Optional[float] = None) -> None:
        """Show *value* without signals; ``default`` moves the notch the fill starts from."""
        if default is not None:
            self._default = default
        self._value = value
        self.setAccessibleDescription(self._text(value))
        self.update()

    def edited(self) -> bool:
        return abs(self._value - self._default) > self._step / 2

    def _clamped(self, value: float) -> float:
        return min(self._high, max(self._low, round(value / self._step) * self._step))

    def _track(self) -> QRectF:
        top = self.height() - tk.SLIDER_KNOB / 2 - 1 - tk.SLIDER_TRACK / 2
        return QRectF(tk.SLIDER_KNOB / 2, top, self.width() - tk.SLIDER_KNOB, tk.SLIDER_TRACK)

    def _x(self, value: float) -> float:
        track = self._track()
        f = (min(self._high, max(self._low, value)) - self._low) / (self._high - self._low)
        return track.left() + track.width() * (1 - f if self._inverted else f)

    def _value_at(self, x: float) -> float:
        track = self._track()
        f = min(1.0, max(0.0, (x - track.left()) / max(1.0, track.width())))
        return self._clamped(self._low + (self._high - self._low) * (1 - f if self._inverted else f))

    def _reset_rect(self) -> QRectF:
        line = QFontMetrics(tk.font()).height()
        return QRectF(self.width() - tk.SLIDER_ICON_SIZE, (line - tk.SLIDER_ICON_SIZE) / 2, tk.SLIDER_ICON_SIZE, tk.SLIDER_ICON_SIZE)

    def reset(self) -> None:
        self.set_value(self._default)
        self.committed.emit(self._value)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if event.position().y() < self._track().top() - tk.SLIDER_KNOB / 2:
            if self.edited() and self._reset_rect().adjusted(-4, -4, 4, 4).contains(event.position()):
                self.reset()
            return
        self._dragging = True
        self._drag(event.position().x())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self._drag(event.position().x())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.committed.emit(self._value)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.reset()

    def _drag(self, x: float) -> None:
        value = self._value_at(x)
        if value != self._value:
            self.set_value(value)
            self.moved.emit(value)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        steps = {Qt.Key.Key_Right: 1, Qt.Key.Key_Up: 1, Qt.Key.Key_Left: -1, Qt.Key.Key_Down: -1}.get(Qt.Key(event.key()))
        if steps is None:
            super().keyPressEvent(event)
            return
        # The arrows follow the track as drawn, so Right moves the knob right on an inverted slider too.
        direction = -steps if self._inverted else steps
        coarse = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        self.set_value(self._clamped(self._value + direction * self._step * (10 if coarse else 1)))
        self.committed.emit(self._value)

    def paintEvent(self, event) -> None:  # noqa: N802
        t = tk.T
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        fm = QFontMetrics(tk.font())
        line = fm.height()
        x = 0.0
        if self._icon:
            p.drawPixmap(0, int((line - tk.SLIDER_ICON_SIZE) / 2), icon_pixmap(self._icon, t.ink2, tk.SLIDER_ICON_SIZE))
            x = tk.SLIDER_ICON_SIZE + ICON_GAP
        p.setFont(tk.font())
        p.setPen(t.ink)
        name_w = text_width(self._name)
        p.drawText(QRectF(x, 0, name_w, line), TIGHT, self._name)
        if self.edited():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t.accent)
            p.drawEllipse(QRectF(x + name_w + ICON_GAP / 2, (line - tk.EDITED_DOT) / 2, tk.EDITED_DOT, tk.EDITED_DOT))
        reset = self._reset_rect()
        p.save()
        if not self.edited():
            p.setOpacity(0.4)
        p.drawPixmap(reset.topLeft().toPoint(), icon_pixmap("ph.arrow-counter-clockwise", t.ink2, tk.SLIDER_ICON_SIZE))
        p.restore()
        p.setPen(t.ink2)
        value_rect = QRectF(0, 0, reset.left() - ICON_GAP, line)
        p.drawText(value_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self._text(self._value))

        track = self._track()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.track)
        p.drawRoundedRect(track, track.height() / 2, track.height() / 2)
        start, knob = self._x(self._default), self._x(self._value)
        p.setBrush(t.ink2)
        p.drawRoundedRect(QRectF(min(start, knob), track.top(), abs(knob - start), track.height()), track.height() / 2, track.height() / 2)
        notch_w, notch_h = tk.SLIDER_NOTCH
        p.setBrush(t.ink)
        p.drawRect(QRectF(start - notch_w / 2, track.center().y() - notch_h / 2, notch_w, notch_h))
        r = tk.SLIDER_KNOB / 2
        p.setPen(QPen(t.well, 1.5))
        p.setBrush(t.ring)
        p.drawEllipse(QRectF(knob - r, track.center().y() - r, 2 * r, 2 * r))
        if focus_ring(self):
            p.setPen(QPen(t.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(knob - r - 3, track.center().y() - r - 3, 2 * r + 6, 2 * r + 6))


class Fold(QAbstractButton):
    """A 44 px row over second-level settings: name, caption and a chevron. It starts closed."""

    def __init__(self, title: str, caption: str, content: QWidget, parent=None):
        super().__init__(parent)
        self.content = content
        self._caption = caption
        self.setText(title)
        self.setAccessibleName(title)
        self.setAccessibleDescription(caption)
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFixedHeight(tk.FOLD_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._hover = HoverFade(self)
        content.setVisible(False)
        self.toggled.connect(content.setVisible)

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        super().setVisible(visible)
        # A hidden fold takes its open content with it.
        self.content.setVisible(visible and self.isChecked())

    def sizeHint(self) -> QSize:  # noqa: N802
        name = text_width(self.text(), bold=True) + 2 * tk.SPACE_M + tk.SPACE_S + tk.FOLD_ICON_SIZE
        return QSize(max(tk.FIELD_LABEL_WIDTH, name), tk.FOLD_HEIGHT)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(blend(tk.T.ctl, tk.T.ctlh, self._hover.value))
        p.drawRoundedRect(rect, tk.RADIUS_FIELD, tk.RADIUS_FIELD)
        if focus_ring(self):
            p.setPen(QPen(tk.T.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), tk.RADIUS_FIELD - 1, tk.RADIUS_FIELD - 1)
        chevron = tk.FOLD_ICON_SIZE
        x, right = tk.SPACE_M, rect.width() - tk.SPACE_M - chevron
        name_font = tk.font(tk.FONT_BASE, True)
        name_w = text_width(self.text(), bold=True)
        p.setFont(name_font)
        p.setPen(tk.T.ink)
        p.drawText(QRectF(x, 0, name_w, rect.height()), TIGHT, self.text())
        x += name_w + tk.SPACE_S
        p.setFont(tk.font(tk.FONT_CAPTION))
        p.setPen(tk.T.ink3)
        caption = p.fontMetrics().elidedText(self._caption, Qt.TextElideMode.ElideRight, int(max(0, right - tk.SPACE_S - x)))
        p.drawText(QRectF(x, 0, right - x, rect.height()), Qt.AlignmentFlag.AlignVCenter, caption)
        icon = "ph.caret-down" if self.isChecked() else "ph.caret-right"
        p.drawPixmap(int(right), int((rect.height() - chevron) / 2), icon_pixmap(icon, tk.T.ink2, chevron))
        p.end()


class Entry(QLineEdit):
    """A 36 px text field on the same dark well as ``Field``, for a value the user types."""

    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setAccessibleName(placeholder)
        self.setFixedHeight(tk.CONTROL_HEIGHT)
        self.setFont(tk.font())
        self.setStyleSheet(
            f"QLineEdit {{ background: {tk.css(tk.T.field)}; color: {tk.css(tk.T.ink)}; border: 1px solid {tk.css(tk.T.line)};"
            f" border-radius: {tk.RADIUS_FIELD}px; padding: 0 {tk.SPACE_M}px; font-size: {tk.FONT_BASE}px; }}"
            f" QLineEdit:focus {{ border: 2px solid {tk.css(tk.T.ring)}; }}"
        )


class Pages(QWidget):
    """Pages shown one at a time, sized by the page in front.

    QStackedWidget asks for its largest page, height-for-width included, so a sheet keeps the height of a page it no longer shows.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(0, 0, 0, 0)
        self._current: Optional[QWidget] = None

    def addWidget(self, page: QWidget) -> None:  # noqa: N802
        # Parent first: a parentless widget made visible opens as its own window.
        self._column.addWidget(page)
        page.setVisible(self._current is None)
        self._current = self._current or page

    def setCurrentWidget(self, page: QWidget) -> None:  # noqa: N802
        self._current = page
        for i in range(self._column.count()):
            widget = self._column.itemAt(i).widget()
            widget.setVisible(widget is page)

    def currentWidget(self) -> Optional[QWidget]:  # noqa: N802
        return self._current


class Sheet(QWidget):
    """The veil over the window and one ``Glass`` sheet on it, centered near the top.

    The veil takes every click, so nothing behind it does; Esc calls ``close_sheet``.
    The sheet is as tall as its content asks, at most the window less a margin, and follows
    every change of the content by itself: a subclass never calls ``place``.
    """

    shown = pyqtSignal(bool)

    def __init__(self, title: str, parent: QWidget):
        super().__init__(parent)
        self.panel = Glass(self, sheet=True)
        self.panel.setFixedWidth(tk.SHEET_WIDTH)
        self.panel.setAccessibleName(title)
        self.column = QVBoxLayout(self.panel)
        self.column.setContentsMargins(tk.SHEET_PAD, tk.SHEET_PAD, tk.SHEET_PAD, tk.SHEET_PAD)
        self.column.setSpacing(tk.SPACE_L)
        self.panel.installEventFilter(self)
        self.hide()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.panel and event.type() == QEvent.Type.LayoutRequest and self.isVisible():
            self.place()
        return False

    def open_sheet(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.place()

    def close_sheet(self) -> None:
        self.hide()

    def sheet_height(self) -> int:
        """The height the content asks for."""
        return self.panel.sizeHint().height()

    def place(self) -> None:
        self.panel.setMinimumHeight(0)
        self.panel.setMaximumHeight(16777215)
        height = min(self.sheet_height(), max(0, self.height() - 2 * tk.SPACE_XL))
        if self.panel.height() != height:
            self.panel.setFixedHeight(height)
        self.panel.move((self.width() - self.panel.width()) // 2, min(tk.SHEET_TOP, max(tk.SPACE_XL, (self.height() - height) // 2)))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.place()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.shown.emit(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self.shown.emit(False)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close_sheet()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        event.accept()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), tk.T.veil)
        p.end()


class PillRow(QLayout):
    """Buttons left to right that go on to a new line when the next one does not fit, so none is drawn narrower than its text."""

    def __init__(self, *widgets: QWidget, parent=None):
        super().__init__(parent)
        self._items: list = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(tk.SPACE_S)
        for widget in widgets:
            self.addWidget(widget)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        # Qt asks a fixed-width widget's layout at the width offered, not the width the widget takes.
        owner = self.parentWidget()
        if owner is not None and owner.layout() is self:
            margins = self.contentsMargins()
            width = min(width, owner.maximumWidth() - margins.left() - margins.right())
        return self._lay_out(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._lay_out(rect, move=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        shown = [item.sizeHint() for item in self._items if not item.isEmpty()]
        width = sum(size.width() for size in shown) + self.spacing() * max(0, len(shown) - 1)
        return QSize(width, max((size.height() for size in shown), default=0))

    def minimumSize(self) -> QSize:  # noqa: N802
        shown = [item.sizeHint() for item in self._items if not item.isEmpty()]
        return QSize(max((size.width() for size in shown), default=0), self.sizeHint().height())

    def _lay_out(self, rect: QRect, move: bool) -> int:
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            if item.isEmpty():
                continue
            size = item.sizeHint()
            if x > rect.x() and x + size.width() > rect.right() + 1:
                x, y, line = rect.x(), y + line + self.spacing(), 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), size))
            x += size.width() + self.spacing()
            line = max(line, size.height())
        return y + line - rect.y()


def footer(*buttons: QWidget) -> QHBoxLayout:
    """A sheet's last row: its buttons at the right, the primary one last."""
    row = QHBoxLayout()
    row.setSpacing(tk.SPACE_S)
    row.addStretch(1)
    for button in buttons:
        row.addWidget(button)
    return row


class Switch(QAbstractButton):
    """An on/off row: the name on the left, a 44 × 26 switch on the right, as dress paints NegPy's toggles."""

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setAccessibleName(text)
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedHeight(tk.CONTROL_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(text_width(self.text()) + tk.SPACE_M + tk.SWITCH_WIDTH, tk.CONTROL_HEIGHT)

    def paintEvent(self, event) -> None:  # noqa: N802
        t = tk.T
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        w, h = tk.SWITCH_WIDTH, tk.SWITCH_HEIGHT
        track = QRectF(self.width() - w - 2, (self.height() - h) / 2, w, h)
        p.setFont(tk.font())
        p.setPen(t.ink)
        p.drawText(QRectF(0, 0, track.left() - tk.SPACE_M, self.height()), Qt.AlignmentFlag.AlignVCenter, self.text())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.ink2 if self.isChecked() else t.track)
        p.drawRoundedRect(track, h / 2, h / 2)
        inset = tk.SWITCH_INSET
        knob = h - 2 * inset
        p.setBrush(t.ring)
        p.drawEllipse(QRectF(track.right() - inset - knob if self.isChecked() else track.left() + inset, track.top() + inset, knob, knob))
        if focus_ring(self):
            p.setPen(QPen(t.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(track.adjusted(-3, -3, 3, 3), h / 2 + 3, h / 2 + 3)
        p.end()
