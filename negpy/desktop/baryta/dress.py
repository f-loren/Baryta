"""NegPy's scanner and camera controls in Baryta's look, inside the Import sheet.

The controls, their order inside a group and their logic stay NegPy's, so a new scanner setting
reaches Baryta by itself. Baryta sets the groups, the folds and the look.
"""

from PyQt6.QtCore import QEvent, QObject, QRectF, Qt
from PyQt6.QtGui import QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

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
        row = _row_of(lbl, lbl.parentWidget().layout())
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
