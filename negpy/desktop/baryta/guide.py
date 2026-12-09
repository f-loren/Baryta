"""The Guide: how Baryta works, from the roll to the prints, in a sheet over the window."""

from pathlib import Path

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


class GuideSheet(Sheet):
    def __init__(self, parent: QWidget):
        super().__init__(tr("{app} Guide", app=APP_NAME), parent)
        self.body = QTextBrowser()
        self.body.setFrameShape(QFrame.Shape.NoFrame)
        self.body.setOpenLinks(False)
        t = tk.T
        self.body.setStyleSheet(f"QTextBrowser {{ background: transparent; color: {tk.css(t.ink)}; font-size: {tk.FONT_BASE}px; }}")
        self.body.viewport().setAutoFillBackground(False)
        self.body.setMarkdown(guide_markdown(language()))
        self.column.addWidget(self.body, 1)
        close = Pill(tr("Close"), kind="primary")
        close.clicked.connect(self.close_sheet)
        self.column.addLayout(footer(close))

    def sheet_height(self) -> int:
        return max(0, min(GUIDE_HEIGHT, self.height() - 2 * tk.SPACE_XL))
