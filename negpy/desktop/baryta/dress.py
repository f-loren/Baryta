"""NegPy controls in Baryta's look: the scanner and camera pages of Import, and the Laboratory's cards.

The controls, their order inside a group and their logic stay NegPy's, so a new scanner setting
reaches Baryta by itself. Baryta sets the groups, the folds and the look.
"""

from contextlib import contextmanager

from PyQt6.QtCore import QEvent, QObject, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import icon_pixmap
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
from negpy.desktop.view.widgets.step_combo import StepCombo
from negpy.desktop.view.styles.templates import FieldLabel
from negpy.kernel.system.i18n import language

# The handle width NegPy's sliders map a click with.
NEGPY_HANDLE = 12
# Words a sentence-case title keeps in capitals.
KEEP_CAPS = {"LED", "IR", "ISO", "RGB", "USB", "DPI", "ICE"}


def sentence_case(text: str, nouns_capitalized: bool = False) -> str:
    """*text* from all caps; German (*nouns_capitalized*) keeps a capital on every word."""

    def word(w: str, first: bool) -> str:
        return "-".join(p if p in KEEP_CAPS else (p.capitalize() if first or nouns_capitalized else p.lower()) for p in w.split("-"))

    return " ".join(word(w, i == 0) for i, w in enumerate(text.split()))


def sheet_qss() -> str:
    t, c = tk.T, tk.css
    radius = tk.CONTROL_HEIGHT // 2
    return f"""
/* NegPy fills every plain QWidget with its ground; the exact class only, so a control keeps its fill. */
.QWidget, QLabel {{ background: transparent; }}
QPushButton {{ background: {c(t.ctl)}; color: {c(t.ink)}; border: none; border-radius: {radius}px;
    padding: 0px {tk.SPACE_M}px; font-size: {tk.FONT_BASE}px; }}
QPushButton:hover {{ background: {c(t.ctlh)}; }}
QPushButton:checked {{ background: {c(t.sel)}; font-weight: 600; }}
QPushButton:disabled {{ color: {c(t.ink3)}; }}
/* Amber is only for Baryta's own steps (Next, Develop, Export): a NegPy default button takes the selection gray. */
QPushButton[primary="true"] {{ background: {c(t.sel)}; color: {c(t.ink)}; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {c(t.ctlh)}; }}
QPushButton#collapsible_reset_btn {{ background: transparent; padding: 0px; border-radius: 3px; }}
QPushButton#collapsible_reset_btn:hover {{ background: {c(t.ctlh)}; }}
QPushButton::menu-indicator {{ image: none; width: 0px; }}
QPushButton#scan_btn {{ background: {c(t.accent)}; color: {c(t.on_accent)}; font-weight: 600; }}
QPushButton#scan_btn:hover {{ background: {c(t.accenth)}; }}
QPushButton#scan_btn:disabled {{ background: {c(t.ctl)}; color: {c(t.ink3)}; }}
QPushButton#scan_btn[scanning="true"] {{ background: {c(t.ctlh)}; color: {c(t.ink)}; }}
QLineEdit, QComboBox:editable {{ background: {c(t.field)}; color: {c(t.ink)}; border: 1px solid {c(t.line)};
    border-radius: {tk.RADIUS_FIELD}px; padding: 0px {tk.SPACE_M}px; min-height: {tk.CONTROL_HEIGHT - 2}px;
    font-size: {tk.FONT_BASE}px; }}
QLineEdit:focus, QComboBox:editable:focus {{ border: 1px solid {c(t.ring)}; }}
QAbstractSpinBox QLineEdit, QComboBox QLineEdit {{ background: transparent; border: none; padding: 0px; min-height: 0px; }}
QSlider::handle:horizontal {{ background: {c(t.ring)}; border: 2px solid {c(t.label)}; }}
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:pressed {{ background: {c(t.ring)}; }}
QComboBox:editable::drop-down {{ border: none; width: {tk.CONTROL_HEIGHT}px; }}
QComboBox::down-arrow {{ image: none; width: 0px; height: 0px; }}
QLabel[hint] {{ font-size: {tk.FONT_CAPTION}px; background: transparent; }}
QLabel[hint="muted"] {{ color: {c(t.ink3)}; }}
"""


def dress(root: QWidget) -> None:
    """Give the NegPy controls under *root* the sheet's look: pills, fields, one label column, sentence-case titles."""
    root.setStyleSheet(sheet_qss())
    labels = root.findChildren(FieldLabel)
    metrics = QFontMetrics(tk.font(tk.FONT_BASE))
    width = max([tk.FIELD_LABEL_WIDTH, *(metrics.horizontalAdvance(lbl.text()) + tk.SPACE_M for lbl in labels)])
    ink2 = f"color: {tk.css(tk.T.ink2)}; background: transparent; font-size: {tk.FONT_BASE}px; font-weight: 400;"
    for lbl in labels:
        lbl.setFixedWidth(width)
        lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        lbl.setContentsMargins(0, 0, 0, 0)
        lbl.setStyleSheet(ink2)
        # One gap after the label, whether the row is a layout or a widget of its own.
        row = _row_of(lbl, QWidget.layout(lbl.parentWidget()))
        if row is not None:
            row.setSpacing(tk.SPACE_M)
    for lbl in root.findChildren(QLabel):
        # A NegPy sub-header: an all-caps title with space above it.
        if "margin-top" in lbl.styleSheet() and not isinstance(lbl, FieldLabel):
            lbl.setText(sentence_case(lbl.text(), nouns_capitalized=language() == "de"))
            lbl.setStyleSheet(
                f"color: {tk.css(tk.T.ink)}; background: transparent; font-size: {tk.FONT_BASE}px;"
                f" font-weight: 600; margin-top: {tk.SPACE_S}px;"
            )
    paint = root.findChild(KitPaint) or KitPaint(root)
    for widget in [*root.findChildren(QSlider), *root.findChildren(SegmentedChoice)]:
        widget.installEventFilter(paint)
    for slider in root.findChildren(QSlider):
        slider.setMinimumHeight(tk.SLIDER_KNOB + 2)
    for combo in root.findChildren(QComboBox):
        if combo.isEditable():
            combo.installEventFilter(paint)
    for button in root.findChildren(QPushButton):
        # An on/off button with a name becomes a switch row; scan_btn's checked state is NegPy's.
        if button.isCheckable() and button.text().strip() and button.objectName() != "scan_btn":
            button.installEventFilter(paint)
    look = root.findChild(ChoiceLook) or ChoiceLook(root)
    for combo in root.findChildren(StepCombo):
        combo.installEventFilter(look)
        combo.setAttribute(Qt.WidgetAttribute.WA_Hover)
        combo.setFixedHeight(tk.CONTROL_HEIGHT)
    if isinstance(root, QDialog):
        # A dialog's footer: the kit's pill height, and a width that fits a short verb.
        for button in root.findChildren(QPushButton, options=Qt.FindChildOption.FindDirectChildrenOnly):
            button.setMinimumSize(3 * tk.CONTROL_HEIGHT, tk.CONTROL_HEIGHT)
    for button in root.findChildren(QPushButton):
        # A row button (NegPy fixes its height); a slider's small reset button keeps its own.
        if button.minimumHeight() == button.maximumHeight() >= tk.SEGMENT_HEIGHT:
            button.setFixedHeight(tk.CONTROL_HEIGHT)


class ChoiceLook(QObject):
    """Paints a NegPy StepCombo as the kit's field with a chevron; a click anywhere opens its list."""

    def eventFilter(self, combo, event) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.Paint:
            self._paint(combo)
            return True
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            if event.button() == Qt.MouseButton.LeftButton and combo.isEnabled():
                combo.showPopup()
            return True
        return False

    def _paint(self, combo) -> None:
        t = tk.T
        p = QPainter(combo)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not combo.isEnabled():
            p.setOpacity(0.4)
        hover = combo.isEnabled() and combo.underMouse()
        rect = QRectF(combo.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(t.ring if combo.hasFocus() else (t.ink3 if hover else t.line), 1))
        p.setBrush(t.field)
        p.drawRoundedRect(rect, tk.RADIUS_FIELD, tk.RADIUS_FIELD)
        icon = tk.FOLD_ICON_SIZE
        x, right = rect.left() + tk.SPACE_M, rect.right() - tk.SPACE_M
        p.drawPixmap(int(right - icon), int(rect.center().y() - icon / 2), icon_pixmap("ph.caret-down", t.ink2, icon))
        right -= icon + tk.SPACE_S
        i = combo.currentIndex()
        p.setFont(tk.font(tk.FONT_BASE))
        p.setPen(t.ink if i >= 0 else t.ink3)
        text = p.fontMetrics().elidedText(
            combo.currentText() if i >= 0 else combo.placeholderText(), Qt.TextElideMode.ElideRight, int(right - x)
        )
        p.drawText(QRectF(x, rect.top(), right - x, rect.height()), Qt.AlignmentFlag.AlignVCenter, text)
        p.end()


def _row_of(label: QWidget, layout) -> object:
    """The layout that holds *label*, searched from *layout* down."""
    if layout is None:
        return None
    if layout.indexOf(label) >= 0:
        return layout
    for i in range(layout.count()):
        found = _row_of(label, layout.itemAt(i).layout())
        if found is not None:
            return found
    return None


def _hex(color: QColor) -> str:
    return color.name(QColor.NameFormat.HexArgb)


@contextmanager
def kit_theme():
    """NegPy's theme tokens set to the kit's colors while a NegPy control paints itself."""
    t = tk.T
    swap = {
        "text_primary": _hex(t.ink),
        "text_secondary": _hex(t.ink2),
        "text_hint": _hex(t.ink3),
        "text_muted": _hex(t.ink3),
        "border_input": _hex(t.track),
        "bg_input": _hex(t.rail),
        "bg_selected": _hex(t.sel),
        # A segmented choice as the kit draws it: a plain rail, a chip with no edge, no dividers.
        "border_primary": _hex(t.rail),
        "border_checked": _hex(t.sel),
        "bg_checked": _hex(t.sel),
        "bg_header": _hex(t.ctl),
        "surface_hover_faint": _hex(t.ctl),
        "border_focus": _hex(t.ring),
        "mark_edited": _hex(t.accent),
        "radius_lg": tk.SEGMENT_HEIGHT // 2,
    }
    saved = {key: getattr(THEME, key) for key in swap}
    for key, value in swap.items():
        object.__setattr__(THEME, key, value)
    try:
        yield
    finally:
        for key, value in saved.items():
            object.__setattr__(THEME, key, value)


class KitPaint(QObject):
    """Repaints NegPy controls under *root* with the kit's colors, and every on/off button as a switch row."""

    def eventFilter(self, widget, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.Paint:
            return False
        if isinstance(widget, QPushButton):
            self._switch_row(widget)
            return True
        if isinstance(widget, QSlider) and widget.orientation() == Qt.Orientation.Horizontal:
            self._slider(widget)
            return True
        with kit_theme():
            widget.paintEvent(event)
        if isinstance(widget, QComboBox):
            self._chevron(widget)
        return True

    @staticmethod
    def _slider(slider) -> None:
        """The kit's slider: a thick track, the fill from the default notch to a round knob."""
        t = tk.T
        p = QPainter(slider)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not slider.isEnabled():
            p.setOpacity(0.4)
        # NegPy maps clicks over a 12 px handle (sliders._value_from_x); the knob centers on the same x.
        usable = max(1, slider.width() - NEGPY_HANDLE)
        span = max(1, slider.maximum() - slider.minimum())

        def x(fraction: float) -> float:
            return NEGPY_HANDLE / 2 + (1 - fraction if slider.invertedAppearance() else fraction) * usable

        knob = x((slider.value() - slider.minimum()) / span)
        # NegPy stores _default_pos already mirrored for an inverted slider, as a screen fraction.
        default = getattr(slider, "_default_pos", None)
        start = NEGPY_HANDLE / 2 + default * usable if default is not None else x(0.0)
        y, h = slider.height() / 2, tk.SLIDER_TRACK
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.track)
        p.drawRoundedRect(QRectF(0, y - h / 2, slider.width(), h), h / 2, h / 2)
        p.setBrush(t.ink2)
        p.drawRoundedRect(QRectF(min(start, knob), y - h / 2, abs(knob - start), h), h / 2, h / 2)
        if default is not None:
            notch_w, notch_h = tk.SLIDER_NOTCH
            p.setBrush(t.ink)
            p.drawRect(QRectF(start - notch_w / 2, y - notch_h / 2, notch_w, notch_h))
        r = tk.SLIDER_KNOB / 2
        p.setPen(QPen(t.well, 1.5))
        p.setBrush(t.ring)
        p.drawEllipse(QRectF(knob - r, y - r, 2 * r, 2 * r))
        p.end()

    @staticmethod
    def _chevron(combo) -> None:
        p = QPainter(combo)
        icon = tk.FOLD_ICON_SIZE
        if not combo.isEnabled():
            p.setOpacity(0.4)
        p.drawPixmap(combo.width() - tk.SPACE_M - icon, (combo.height() - icon) // 2, icon_pixmap("ph.caret-down", tk.T.ink2, icon))
        p.end()

    @staticmethod
    def _switch_row(button) -> None:
        t = tk.T
        p = QPainter(button)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not button.isEnabled():
            p.setOpacity(0.4)
        rect = QRectF(button.rect())
        radius = rect.height() / 2
        p.setPen(QPen(t.ring, 2) if button.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(t.ctlh if button.underMouse() and button.isEnabled() else t.ctl)
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius - 1, radius - 1)
        x = rect.left() + tk.SPACE_L
        if not button.icon().isNull():
            size = QSize(tk.ICON_SIZE, tk.ICON_SIZE)
            pix = button.icon().pixmap(
                size, mode=button.icon().Mode.Normal, state=button.icon().State.On if button.isChecked() else button.icon().State.Off
            )
            p.drawPixmap(int(x), int(rect.center().y() - tk.ICON_SIZE / 2), pix)
            x += tk.ICON_SIZE + tk.SPACE_S
        sw, sh = tk.SWITCH_WIDTH, tk.SWITCH_HEIGHT
        track = QRectF(rect.right() - tk.SPACE_S - sw, rect.center().y() - sh / 2, sw, sh)
        p.setPen(t.ink)
        p.setFont(tk.font(tk.FONT_BASE))
        text = p.fontMetrics().elidedText(button.text().strip(), Qt.TextElideMode.ElideRight, int(track.left() - tk.SPACE_S - x))
        p.drawText(QRectF(x, rect.top(), track.left() - x, rect.height()), Qt.AlignmentFlag.AlignVCenter, text)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.ink2 if button.isChecked() else t.track)
        p.drawRoundedRect(track, sh / 2, sh / 2)
        knob = sh - 2 * tk.SWITCH_INSET
        kx = track.right() - tk.SWITCH_INSET - knob if button.isChecked() else track.left() + tk.SWITCH_INSET
        p.setBrush(t.ring)
        p.drawEllipse(QRectF(kx, track.top() + tk.SWITCH_INSET, knob, knob))
        p.end()


def cards_qss() -> str:
    """The card rules on top of ``sheet_qss``: a card header is the kit's fold row."""
    t, c = tk.T, tk.css
    return f"""
QPushButton#collapsible_header, QPushButton#collapsible_header:checked {{ background: {c(t.ctl)};
    border-radius: {tk.RADIUS_FIELD}px; padding: 0px; font-weight: 400; }}
QPushButton#collapsible_header:hover {{ background: {c(t.ctlh)}; }}
QFrame#collapsible_content {{ background: transparent; border: none; }}
"""


def dress_cards(root: QWidget) -> None:
    """``dress`` for NegPy's cards: fold-row headers, sentence-case folds and sub-headers, switches only for settings."""
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection
    from negpy.desktop.view.widgets.fold import FoldButton

    dress(root)
    root.setStyleSheet(sheet_qss() + cards_qss())
    german = language() == "de"
    for card in root.findChildren(CollapsibleSection):
        card.toggle_button.setFixedHeight(tk.FOLD_HEIGHT)
        card._header_row.setContentsMargins(tk.SPACE_M, 0, tk.SPACE_XS, 0)
        card._header_row.setSpacing(tk.SPACE_S)
        card.title_label.setStyleSheet(
            f"color: {tk.css(tk.T.ink)}; background: transparent; font-size: {tk.FONT_BASE}px; font-weight: 600;"
        )
        card.content_layout.setContentsMargins(0, tk.SPACE_M, 0, tk.SPACE_L)
        for button in card.toggle_button.findChildren(QPushButton):
            button.setIconSize(QSize(tk.FOLD_ICON_SIZE, tk.FOLD_ICON_SIZE))
    for button in root.findChildren(FoldButton):
        button.setText(sentence_case(button.text(), nouns_capitalized=german))
        button._font = tk.font(tk.FONT_BASE, True)
        button.updateGeometry()
    paint = root.findChild(KitPaint)
    for button in root.findChildren(QPushButton):
        # A toggle that shares its row with others arms a tool: it stays a pill, never a switch.
        row = _row_of(button, QWidget.layout(button.parentWidget()))
        if isinstance(row, QHBoxLayout) and sum(1 for i in range(row.count()) if row.itemAt(i).widget() is not None) > 1:
            button.removeEventFilter(paint)
        else:
            button.setProperty("switch", button.isCheckable() and bool(button.text().strip()))
    case = root.findChild(SubheaderCase) or SubheaderCase(root)
    for lbl in root.findChildren(QLabel):
        if "margin-top" in lbl.styleSheet() and not isinstance(lbl, FieldLabel):
            lbl.installEventFilter(case)


class SubheaderCase(QObject):
    """Paints a sub-header in sentence case, also after NegPy sets its all-caps text again (a count in it)."""

    def eventFilter(self, lbl, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.Paint:
            return False
        p = QPainter(lbl)
        p.setFont(tk.font(tk.FONT_BASE, True))
        p.setPen(tk.T.ink if lbl.isEnabled() else tk.T.ink3)
        flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap
        p.drawText(lbl.contentsRect(), int(flags), sentence_case(lbl.text(), nouns_capitalized=language() == "de"))
        p.end()
        return True
