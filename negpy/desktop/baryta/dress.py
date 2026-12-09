"""NegPy's scanner and camera controls in Baryta's look, inside the Import sheet.

The controls, their order inside a group and their logic stay NegPy's, so a new scanner setting
reaches Baryta by itself. Baryta sets the groups, the folds and the look.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

from negpy.desktop.baryta import tokens as tk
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
    for lbl in root.findChildren(QLabel):
        # A NegPy sub-header: an all-caps title with space above it.
        if "margin-top" in lbl.styleSheet() and not isinstance(lbl, FieldLabel):
            lbl.setText(sentence_case(lbl.text(), nouns_capitalized=language() == "de"))
            lbl.setStyleSheet(
                f"color: {tk.css(tk.T.ink)}; background: transparent; font-size: {tk.FONT_BASE}px;"
                f" font-weight: 600; margin-top: {tk.SPACE_S}px;"
            )
    for button in root.findChildren(QPushButton):
        # A row button (NegPy fixes its height); a slider's small reset button keeps its own.
        if button.minimumHeight() == button.maximumHeight() >= tk.SEGMENT_HEIGHT:
            button.setFixedHeight(tk.CONTROL_HEIGHT)
