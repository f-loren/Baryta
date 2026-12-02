"""Panel guides: the ⓘ in a section header opens that panel's slice of the user guide.

docs/USER_GUIDE.md provides the English guides; localized guides use the same panel markers.
Both ship in the frozen build. Stable panel keys select each slice independently of its title.
"""

from negpy.kernel.system.i18n import language, tr

import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextFormat, QTextListFormat, QTextTable
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QPushButton, QTextBrowser, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import pin_dialog_default
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.dialog_geometry import remember_dialog_geometry
from negpy.kernel.system.paths import get_resource_path
from negpy.kernel.system.brand import brand

# A localized guide's marker also records its English source (src:<hash>), checked by tests/test_i18n.py.
_MARKER = re.compile(r"^<!--\s*panel:([a-z_]+)(?:\s+src:[0-9a-f]+)?\s*-->\s*$")
_HEADING = re.compile(r"^(#{1,6})\s")
# Cross-doc links ([CROSSTALK.md](CROSSTALK.md)) have nowhere to go from a modal. Flattened
# to their text, so they read as the file names they are.
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
# A section number in parentheses ("(§10.3)", "(see Calibration, §10.7)") points into a document the modal does not show.
_SECTION_REF = re.compile(r"\s*\([^()]*§[^()]*\)")


def _guides() -> dict[str, str]:
    return _localized_guides(language())


@lru_cache(maxsize=4)
def _localized_guides(locale: str) -> dict[str, str]:
    """Section key → the markdown under its heading. Empty when the doc is unreadable,
    which just means no section offers a guide."""
    guides = _read_guides("docs/USER_GUIDE.md") or _read_guides("negpy/translations/USER_GUIDE.en.md")
    if locale != "en":
        # Fall back per panel so missing translations keep the help button available.
        guides.update(_read_guides(f"negpy/translations/USER_GUIDE.{locale}.md"))
    return guides


def _read_guides(relative_path: str) -> dict[str, str]:
    try:
        lines = Path(get_resource_path(relative_path)).read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}

    guides: dict[str, str] = {}
    for i, line in enumerate(lines):
        marker = _MARKER.match(line)
        if not marker or i + 1 >= len(lines):
            continue
        heading = _HEADING.match(lines[i + 1])
        if not heading:
            continue
        # Stop at the next heading of the same or higher rank. Deeper ones belong to this slice.
        closing = re.compile(rf"^#{{1,{len(heading.group(1))}}}\s")
        body = lines[i + 2 :]
        for j, later in enumerate(body):
            if closing.match(later):
                body = body[:j]
                break
        body = [ln for ln in body if not _MARKER.match(ln)]
        guides[marker.group(1)] = _SECTION_REF.sub("", _LINK.sub(r"\1", "\n".join(body).strip().removesuffix("---").strip()))
    return guides


def has_guide(key: str) -> bool:
    return bool(_guides().get(key))


def guide_markdown(key: str) -> str:
    return brand(_guides().get(key, ""), _localized_guides("en").get(key, ""))


def _fragments(block):
    it = block.begin()
    while not it.atEnd():
        yield it.fragment()
        it += 1


class SectionHelpDialog(QDialog):
    """Modal reference for one panel, rendered from the user guide."""

    def __init__(self, key: str, title: str, parent: Optional[QWidget] = None, *, repo=None):
        super().__init__(parent)
        heading = tr("Reading the {title} Panel", title=title)
        self.setWindowTitle(heading)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowCloseButtonHint)
        self.setModal(True)
        self.resize(720, 720)

        root = QVBoxLayout(self)
        root.setContentsMargins(THEME.space_2xl * 2, THEME.space_2xl * 2, THEME.space_2xl * 2, THEME.space_2xl)
        root.setSpacing(THEME.space_xl)

        self.body = QTextBrowser()
        self.body.setReadOnly(True)
        self.body.setOpenExternalLinks(False)
        # Backstop for a link the loader cannot flatten, such as a GitHub-dialect bare-URL
        # autolink: navigating would replace the guide with a load error.
        self.body.setOpenLinks(False)
        self.body.setFrameShape(QFrame.Shape.NoFrame)
        self.body.setStyleSheet(
            f"QTextBrowser {{ background: transparent; border: none; color: {THEME.text_secondary}; font-size: {THEME.font_size_base}px; }}"
        )
        self.body.setMarkdown(guide_markdown(key))
        for frame in self.body.document().rootFrame().childFrames():
            # Qt's markdown importer draws the grid in light gray, the brightest line in the app.
            if isinstance(frame, QTextTable):
                table = frame.format()
                table.setBorderBrush(QColor(THEME.border_primary))
                frame.setFormat(table)
        # The importer draws '*' items as hollow circles a full tab in; the app's lists are discs at a short indent.
        doc = self.body.document()
        doc.setIndentWidth(THEME.space_2xl + THEME.space_sm)
        names = QTextCharFormat()
        names.setForeground(QColor(THEME.text_primary))
        lead = QTextCharFormat(names)
        lead.setProperty(QTextFormat.Property.FontPixelSize, THEME.font_size_header)
        block = doc.begin()
        while block.isValid():
            if (lst := block.textList()) is not None and lst.format().style() != QTextListFormat.Style.ListDisc:
                fmt = lst.format()
                fmt.setStyle(QTextListFormat.Style.ListDisc)
                lst.setFormat(fmt)
            # The importer sets lines tight and items flush; a guide reads as a list of separate controls.
            spacing = block.blockFormat()
            spacing.setLineHeight(145, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            in_list = block.textList() is not None
            after_list = not in_list and block.previous().isValid() and block.previous().textList() is not None
            spacing.setTopMargin(THEME.space_lg if after_list else 0)
            spacing.setBottomMargin(THEME.space_md if in_list else THEME.space_xl)
            QTextCursor(block).setBlockFormat(spacing)
            # A bold control name, and the lead sentence, take the body's brighter ink.
            bold = [(f.position(), f.length()) for f in _fragments(block) if f.charFormat().fontWeight() >= QFont.Weight.DemiBold]
            ink = names
            if block == doc.begin() and not in_list:
                bold, ink = [(block.position(), block.length() - 1)], lead
            for start, length in bold:
                cursor = QTextCursor(doc)
                cursor.setPosition(start)
                cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
                cursor.mergeCharFormat(ink)
            block = block.next()
        root.addWidget(self.body, stretch=1)

        actions = QHBoxLayout()
        actions.addStretch()
        close_btn = QPushButton(tr("Close"))
        close_btn.clicked.connect(self.accept)
        pin_dialog_default(close_btn)
        actions.addWidget(close_btn)
        root.addLayout(actions)
        remember_dialog_geometry(self, repo, "section_help")
