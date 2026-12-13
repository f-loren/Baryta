"""The ⋯ menu and ⌘K: one list of commands, the rare ones in the menu, all of them in the search.

The search also opens each Laboratory card, so a NegPy setting Baryta does not show is two keys away.
"""

from dataclasses import dataclass
from typing import Callable

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtWidgets import QListWidget, QListWidgetItem, QMenu, QStyle, QStyledItemDelegate

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import Entry, Sheet
from negpy.desktop.view.shortcut_registry import display_key, key_for
from negpy.kernel.system.i18n import tr

PALETTE_ROWS = 9
ROW_HEIGHT = tk.CONTROL_HEIGHT


@dataclass(frozen=True)
class Command:
    name: str
    run: Callable[[], None]
    hint: str = ""
    shortcut: str = ""  # a REGISTRY action id
    menu: bool = False
    # Starts a new group in the ⋯ menu, under a separator.
    group: bool = False

    def key(self) -> str:
        return display_key(key_for(self.shortcut)) if self.shortcut else ""


def matches(commands: list[Command], text: str) -> list[Command]:
    """The commands whose name or hint holds every word of *text*, in their order."""
    words = text.lower().split()
    return [c for c in commands if all(w in f"{c.name} {c.hint}".lower() for w in words)]


def menu_style() -> str:
    t = tk.T
    return (
        f"QMenu {{ background: {tk.css(t.sheet)}; color: {tk.css(t.ink)}; border: 1px solid {tk.css(t.line)};"
        f" border-radius: {tk.RADIUS_FIELD}px; padding: {tk.SPACE_XS}px; font-size: {tk.FONT_BASE}px; }}"
        f" QMenu::item {{ min-height: {tk.CONTROL_HEIGHT - 2 * tk.SPACE_S}px; padding: {tk.SPACE_S}px {tk.SPACE_L}px; border-radius: {tk.SPACE_S}px; }}"
        f" QMenu::item:selected {{ background: {tk.css(t.ctlh)}; }}"
        f" QMenu::separator {{ height: 1px; background: {tk.css(t.line)}; margin: {tk.SPACE_XS}px {tk.SPACE_S}px; }}"
    )


def build_menu(commands: list[Command], parent) -> QMenu:
    menu = QMenu(parent)
    # A clear window, so the rounded corners show what is behind, not a square.
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    menu.setStyleSheet(menu_style())
    for command in commands:
        if command.menu:
            if command.group and not menu.isEmpty():
                menu.addSeparator()
            key = command.key()
            menu.addAction(f"{command.name}\t{key}" if key else command.name, command.run)
    return menu


class _Row(QStyledItemDelegate):
    """The command's name, then its hint and key in caption gray at the right."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), ROW_HEIGHT)

    def paint(self, p, option, index) -> None:
        command: Command = index.data(Qt.ItemDataRole.UserRole)
        p.save()
        p.setRenderHint(p.RenderHint.Antialiasing)
        rect = QRectF(option.rect).adjusted(0, 1, 0, -1)
        if option.state & QStyle.StateFlag.State_Selected:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tk.T.sel)
            p.drawRoundedRect(rect, tk.RADIUS_FIELD, tk.RADIUS_FIELD)
        inner = rect.adjusted(tk.SPACE_M, 0, -tk.SPACE_M, 0)
        right = "   ".join(filter(None, [command.hint, command.key()]))
        p.setFont(tk.font(tk.FONT_CAPTION))
        p.setPen(tk.T.ink3)
        right_w = p.fontMetrics().horizontalAdvance(right)
        p.drawText(inner, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, right)
        p.setFont(tk.font())
        p.setPen(tk.T.ink)
        name_rect = inner.adjusted(0, 0, -(right_w + tk.SPACE_L), 0)
        p.drawText(
            name_rect,
            Qt.AlignmentFlag.AlignVCenter,
            p.fontMetrics().elidedText(command.name, Qt.TextElideMode.ElideRight, int(name_rect.width())),
        )
        p.restore()


class CommandPalette(Sheet):
    """⌘K: type a few letters, pick with the arrows, run with Return."""

    def __init__(self, commands: Callable[[], list[Command]], parent):
        super().__init__(tr("Find a Command"), parent)
        self._commands = commands
        self._all: list[Command] = []
        self.field = Entry(tr("Find a command or a Laboratory card"))
        self.column.addWidget(self.field)
        self.results = QListWidget()
        self.results.setItemDelegate(_Row(self.results))
        self.results.setFrameShape(QListWidget.Shape.NoFrame)
        self.results.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.setStyleSheet("QListWidget { background: transparent; border: none; }")
        self.results.viewport().setAutoFillBackground(False)
        self.column.addWidget(self.results)
        self.field.textChanged.connect(self._filter)
        self.field.returnPressed.connect(self._run_current)
        self.results.itemClicked.connect(lambda _item: self._run_current())

    def open_sheet(self) -> None:
        self._all = self._commands()
        self.field.clear()
        self._filter("")
        super().open_sheet()
        self.field.setFocus()

    def _filter(self, text: str) -> None:
        self.results.clear()
        for command in matches(self._all, text):
            item = QListWidgetItem(command.name)
            item.setData(Qt.ItemDataRole.UserRole, command)
            self.results.addItem(item)
        if self.results.count():
            self.results.setCurrentRow(0)
        self.results.setFixedHeight(max(1, min(self.results.count(), PALETTE_ROWS)) * ROW_HEIGHT)
        if self.isVisible():
            self.place()

    def _run_current(self) -> None:
        item = self.results.currentItem()
        if item is None:
            return
        self.close_sheet()
        item.data(Qt.ItemDataRole.UserRole).run()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.results.count():
            step = 1 if event.key() == Qt.Key.Key_Down else -1
            self.results.setCurrentRow((self.results.currentRow() + step) % self.results.count())
        else:
            super().keyPressEvent(event)
