"""NegPy controls in Baryta's look: the scanner and camera pages of Import, and the Laboratory's cards.

The controls, their order inside a group and their logic stay NegPy's, so a new scanner setting
reaches Baryta by itself. Baryta sets the groups, the folds and the look.
"""

from PyQt6.QtCore import QEvent, QObject, QRectF, Qt
from PyQt6.QtGui import QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import icon_pixmap
from negpy.desktop.view.widgets.step_combo import StepCombo
from negpy.desktop.view.styles.templates import FieldLabel
from negpy.kernel.system.i18n import language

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
    look = root.findChild(ChoiceLook) or ChoiceLook(root)
    for combo in root.findChildren(StepCombo):
        combo.installEventFilter(look)
        combo.setAttribute(Qt.WidgetAttribute.WA_Hover)
        combo.setFixedHeight(tk.CONTROL_HEIGHT)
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
    """``dress`` for NegPy's cards: fold-row headers, the kit's segments, sliders and switches."""
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection
    from negpy.desktop.view.widgets.fold import FoldButton
    from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
    from negpy.desktop.view.widgets.sliders import _NoScrollSlider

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
    for button in root.findChildren(FoldButton):
        button.setText(sentence_case(button.text(), nouns_capitalized=german))
        button._font = tk.font(tk.FONT_BASE, True)
        button.updateGeometry()
    looks = root.findChild(CardLook) or CardLook(root)
    for widget in root.findChildren(SegmentedChoice) + root.findChildren(_NoScrollSlider):
        widget.installEventFilter(looks)
    for button in root.findChildren(QPushButton):
        # A toggle with a row of its own is a setting, on or off: the kit's switch. A toggle among others arms a tool.
        row = _row_of(button, QWidget.layout(button.parentWidget()))
        widgets = 0 if row is None else sum(1 for i in range(row.count()) if row.itemAt(i).widget() is not None)
        alone = isinstance(row, QVBoxLayout) or (isinstance(row, QHBoxLayout) and widgets == 1)
        if button.isCheckable() and button.text() and alone:
            button.setProperty("switch", True)
            button.installEventFilter(looks)
            button.setAttribute(Qt.WidgetAttribute.WA_Hover)
    for lbl in root.findChildren(QLabel):
        if "margin-top" in lbl.styleSheet() and not isinstance(lbl, FieldLabel):
            lbl.installEventFilter(looks)


FILTER_SLIDERS = {"cyan_slider", "magenta_slider", "yellow_slider"}


class CardLook(QObject):
    """Paints NegPy's segmented choices, slider tracks and on/off toggles as the kit draws them."""

    def eventFilter(self, widget, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.Paint:
            return False
        from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice

        if isinstance(widget, SegmentedChoice):
            self._segments(widget)
        elif isinstance(widget, QLabel):
            self._subheader(widget)
        elif isinstance(widget, QPushButton):
            self._switch(widget)
        else:
            self._slider(widget, event)
        return True

    def _segments(self, choice) -> None:
        t = tk.T
        p = QPainter(choice)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        live = choice.isEnabled()
        if not live:
            p.setOpacity(0.4)
        rect = QRectF(choice.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.rail)
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        segments = choice._segments()
        if segments:
            chip = QRectF(segments[choice.currentIndex()]).adjusted(2, 2, -2, -2)
            if choice._slide.state() == choice._slide.State.Running:
                chip.moveLeft(choice._chip_x + 2)
            p.setBrush(t.sel)
            p.drawRoundedRect(chip, chip.height() / 2, chip.height() / 2)
        for i, (r, (icon_name, text, *_color)) in enumerate(zip(segments, choice._choices)):
            current = i == choice.currentIndex()
            usable = live and choice.is_choice_enabled(i)
            ink = t.ink if current or (usable and i == choice._hover) else (t.ink2 if usable else t.ink3)
            if i in choice._icon_only:
                size = tk.ICON_SIZE
                p.drawPixmap(int(r.center().x() - size / 2), int(r.center().y() - size / 2), icon_pixmap(icon_name, ink, size))
            else:
                font = tk.font(tk.FONT_BASE, current)
                p.setFont(font)
                p.setPen(ink)
                label = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(r.width()) - 2 * tk.SPACE_S)
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
            if choice.is_edited(i):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(t.accent)
                p.drawEllipse(QRectF(r.right() - tk.EDITED_DOT - tk.SPACE_S, r.top() + tk.SPACE_S, tk.EDITED_DOT, tk.EDITED_DOT))
        p.end()

    def _subheader(self, lbl) -> None:
        """A sub-header in sentence case, also after NegPy sets its all-caps text again (a count in it)."""
        p = QPainter(lbl)
        p.setFont(tk.font(tk.FONT_BASE, True))
        p.setPen(tk.T.ink if lbl.isEnabled() else tk.T.ink3)
        rect = lbl.contentsRect()
        p.drawText(
            rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap),
            sentence_case(lbl.text(), nouns_capitalized=language() == "de"),
        )
        p.end()

    def _switch(self, button) -> None:
        """An on/off toggle: its icon and name at the left, the kit's switch at the right."""
        t = tk.T
        p = QPainter(button)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not button.isEnabled():
            p.setOpacity(0.4)
        rect = QRectF(button.rect())
        if button.underMouse() and button.isEnabled():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t.ctl)
            p.drawRoundedRect(rect, tk.RADIUS_FIELD, tk.RADIUS_FIELD)
        w, h = tk.SWITCH
        track = QRectF(rect.right() - w - tk.SPACE_XS, rect.center().y() - h / 2, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.ink3 if button.isChecked() else t.track)
        p.drawRoundedRect(track, h / 2, h / 2)
        knob = h - 6
        x = track.right() - 3 - knob if button.isChecked() else track.left() + 3
        p.setBrush(t.ring)
        p.drawEllipse(QRectF(x, track.top() + 3, knob, knob))
        x = tk.SPACE_XS
        if not button.icon().isNull():
            size = tk.SLIDER_ICON_SIZE
            p.drawPixmap(int(x), int(rect.center().y() - size / 2), button.icon().pixmap(size, size))
            x += size + tk.SPACE_S
        font = tk.font(tk.FONT_BASE)
        p.setFont(font)
        p.setPen(t.ink)
        room = int(track.left() - tk.SPACE_S - x)
        p.drawText(
            QRectF(x, 0, room, rect.height()),
            Qt.AlignmentFlag.AlignVCenter,
            QFontMetrics(font).elidedText(button.text().strip(), Qt.TextElideMode.ElideRight, room),
        )
        if button.hasFocus():
            p.setPen(QPen(t.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), tk.RADIUS_FIELD, tk.RADIUS_FIELD)
        p.end()

    def _slider(self, slider, event) -> None:
        """The kit's track, fill and notch; the kit's knob, or NegPy's where it carries a hue."""
        from PyQt6.QtWidgets import QSlider, QStyle

        t = tk.T
        knob = tk.SLIDER_KNOB
        usable = slider.width() - knob
        x = knob / 2 + QStyle.sliderPositionFromValue(
            slider.minimum(), slider.maximum(), slider.value(), usable, slider.invertedAppearance()
        )
        default = slider._default_pos
        start = knob / 2 + (default if default is not None else 0.0) * usable
        y = slider.height() / 2
        th = tk.SLIDER_TRACK
        p = QPainter(slider)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not slider.isEnabled():
            p.setOpacity(0.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.track)
        p.drawRoundedRect(QRectF(0, y - th / 2, slider.width(), th), th / 2, th / 2)
        p.setBrush(t.ink2)
        p.drawRoundedRect(QRectF(min(start, x), y - th / 2, abs(x - start), th), th / 2, th / 2)
        if default is not None:
            notch_w, notch_h = tk.SLIDER_NOTCH
            p.setBrush(t.ink)
            p.drawRect(QRectF(start - notch_w / 2, y - notch_h / 2, notch_w, notch_h))
        # A hue (temperature, tint) sets the knob in its own sheet; a filter in its name (modern_dark.qss).
        hue = bool(slider.styleSheet()) or slider.objectName() in FILTER_SLIDERS
        if not hue:
            p.setPen(QPen(t.well, 1.5))
            p.setBrush(t.ring)
            p.drawEllipse(QRectF(x - knob / 2, y - knob / 2, knob, knob))
        if slider.hasFocus():
            p.setPen(QPen(t.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(x - knob / 2 - 3, y - knob / 2 - 3, knob + 6, knob + 6))
        p.end()
        if hue:
            QSlider.paintEvent(slider, event)
