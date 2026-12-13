"""The Guide: how Baryta works, from the roll to the prints, in a sheet over the window."""

from pathlib import Path

from PyQt6.QtGui import QFont, QTextCursor, QTextDocument, QTextFormat
from PyQt6.QtWidgets import QFrame, QTextBrowser, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import Pill, Sheet, footer
from negpy.kernel.system.brand import APP_NAME
from negpy.kernel.system.i18n import language, tr
from negpy.kernel.system.paths import get_resource_path

GUIDE_HEIGHT = 640


def guide_markdown(locale: str) -> str:
    """The guide in *locale*, or in English where it has none."""
    for name in (f"GUIDE.{locale}.md", "GUIDE.en.md"):
        path = Path(get_resource_path(f"negpy/translations/{name}"))
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""


def _heading_sizes(document: QTextDocument) -> None:
    """Markdown headings in the kit's sizes: the guide's title 26, a section 18, the rest 15, all 600."""
    sizes = {1: tk.FONT_TITLE, 2: tk.FONT_GROUP}
    block = document.begin()
    while block.isValid():
        level = block.blockFormat().headingLevel()
        if level:
            cursor = QTextCursor(block)
            cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
            fmt = cursor.charFormat()
            # Qt sizes a Markdown heading in points; the kit sizes text in pixels.
            fmt.clearProperty(QTextFormat.Property.FontPointSize)
            fmt.clearProperty(QTextFormat.Property.FontSizeAdjustment)
            fmt.setProperty(QTextFormat.Property.FontPixelSize, sizes.get(level, tk.FONT_BASE))
            fmt.setFontWeight(QFont.Weight.DemiBold)
            cursor.setCharFormat(fmt)
            spacing = block.blockFormat()
            spacing.setTopMargin(tk.SPACE_L if level > 1 else 0)
            spacing.setBottomMargin(tk.SPACE_S)
            QTextCursor(block).setBlockFormat(spacing)
        block = block.next()


class GuideSheet(Sheet):
    def __init__(self, parent: QWidget):
        super().__init__(tr("{app} Guide", app=APP_NAME), parent)
        self.body = QTextBrowser()
        self.body.setFrameShape(QFrame.Shape.NoFrame)
        self.body.setOpenLinks(False)
        t = tk.T
        self.body.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {tk.css(t.ink)}; font-size: {tk.FONT_BASE}px; }}"
        )
        self.body.viewport().setAutoFillBackground(False)
        self.body.setMarkdown(guide_markdown(language()))
        _heading_sizes(self.body.document())
        self.column.addWidget(self.body, 1)
        close = Pill(tr("Close"))
        close.clicked.connect(self.close_sheet)
        self.column.addLayout(footer(close))

    def sheet_height(self) -> int:
        # A text browser asks for no height of its own; the guide asks for a fixed one.
        return GUIDE_HEIGHT
