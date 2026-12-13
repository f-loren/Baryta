"""Layout rules every Baryta place keeps through a change of state: a sheet as tall as its content, inside the window, no text clipped.

Each test walks there and back, because a layout that is right on the way in can keep a size it no longer needs on the way back.
"""

import pytest
from PyQt6.QtGui import QFontMetricsF
from PyQt6.QtWidgets import QApplication, QLabel, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import Fold, Pages, Pill, Segmented, Sheet, Switch, label, text_width

LONG = "Scansiona come rullino con la luce a banda stretta"


def _settle() -> None:
    for _ in range(5):
        QApplication.processEvents()


def _tall(height: int) -> QWidget:
    page = QWidget()
    page.setMinimumHeight(height)
    return page


def _wrapped() -> QWidget:
    # A word-wrapped label has a height-for-width, which QStackedWidget takes as the largest of all its pages.
    page = QLabel(LONG)
    page.setWordWrap(True)
    return page


def _window(width: int = 1200, height: int = 800) -> QWidget:
    window = QWidget()
    window.resize(width, height)
    window.show()
    return window


def _sheet(window: QWidget) -> tuple[Sheet, Pages]:
    sheet = Sheet("Test", window)
    sheet.column.addWidget(label("Title", size=tk.FONT_TITLE, bold=True))
    pages = Pages()
    sheet.column.addWidget(pages)
    sheet.open_sheet()
    return sheet, pages


def clipped(root: QWidget) -> list[str]:
    """Kit controls under *root* drawn narrower than their text asks, and visible widgets of one layout that overlap."""
    found = overlapping(root)
    for widget in root.findChildren(QWidget):
        if isinstance(widget, (Pill, Fold, Switch)) and widget.isVisible() and widget.width() < widget.sizeHint().width():
            found.append(f"{type(widget).__name__} {widget.text()!r}: {widget.width()} < {widget.sizeHint().width()}")
    return found


def overlapping(root: QWidget) -> list[str]:
    """Items of one row or column layout, widgets or nested rows, drawn over each other; grids and stacks may overlay on purpose."""
    from PyQt6.QtWidgets import QBoxLayout

    from negpy.desktop.baryta.kit import PillRow

    found = []
    # QWidget.layout(w): some NegPy widgets shadow .layout with an attribute.
    for widget in [root, *root.findChildren(QWidget)]:
        layout = QWidget.layout(widget)
        if not isinstance(layout, (QBoxLayout, PillRow)) or not widget.isVisible():
            continue
        items = [layout.itemAt(i) for i in range(layout.count())]
        shown = [it for it in items if not it.isEmpty() and (it.widget() is None or it.widget().isVisible())]
        for i, a in enumerate(shown):
            for b in shown[i + 1 :]:
                if a.geometry().intersects(b.geometry()) and not a.geometry().isEmpty() and not b.geometry().isEmpty():
                    found.append(f"two rows overlap in {type(widget).__name__}: {a.geometry().getRect()} and {b.geometry().getRect()}")
        # Only what clips when short: a pill row or wrapped text. A square or a panel of them may shrink to fit.
        for it in shown:
            rect, wrapped = it.geometry(), isinstance(it.widget(), QLabel) and it.widget().wordWrap()
            if (wrapped or isinstance(it.layout(), PillRow)) and not rect.isEmpty() and rect.height() < it.heightForWidth(rect.width()):
                found.append(
                    f"a row in {type(widget).__name__} is shorter than it asks: {rect.getRect()}, wants {it.heightForWidth(rect.width())}"
                )
    return found


def test_pages_ask_for_the_page_in_front_there_and_back():
    pages = Pages()
    small, big = _wrapped(), _tall(600)
    pages.addWidget(small)
    pages.addWidget(big)
    alone = small.sizeHint().height()
    assert pages.currentWidget() is small and pages.sizeHint().height() < 600
    pages.setCurrentWidget(big)
    assert pages.sizeHint().height() >= 600
    pages.setCurrentWidget(small)
    assert pages.sizeHint().height() == alone
    assert pages.heightForWidth(400) == small.heightForWidth(400)


def test_a_first_page_never_opens_as_a_window():
    window = _window()
    _unused, pages = _sheet(window)
    page = QLabel("Folder")
    pages.addWidget(page)
    assert not page.isWindow() and page not in QApplication.topLevelWidgets()


def test_a_sheet_follows_its_content_both_ways_without_a_place_call():
    window = _window()
    sheet, pages = _sheet(window)
    small, big = _wrapped(), _tall(500)
    pages.addWidget(small)
    _settle()
    first = sheet.panel.height()
    assert first == sheet.panel.sizeHint().height()
    pages.addWidget(big)
    pages.setCurrentWidget(big)
    _settle()
    assert sheet.panel.height() >= 500
    pages.setCurrentWidget(small)
    _settle()
    assert sheet.panel.height() == first


def test_a_sheet_never_leaves_the_window():
    window = _window(1100, 600)
    sheet, pages = _sheet(window)
    pages.addWidget(_tall(2000))
    _settle()
    assert sheet.panel.geometry().bottom() <= sheet.height() - tk.SPACE_XL
    window.resize(1100, 900)
    _settle()
    assert sheet.panel.geometry().bottom() <= sheet.height() - tk.SPACE_XL


@pytest.mark.parametrize("text", ["Da una cartella", "Positivo", LONG, "Wählen Sie den Ordner"])
def test_kit_controls_ask_for_their_whole_text(text):
    exact = QFontMetricsF(tk.font(tk.FONT_BASE, True)).horizontalAdvance(text)
    assert text_width(text, bold=True) > exact
    assert Pill(text).sizeHint().width() > exact
    assert Fold(text, "", QWidget()).sizeHint().width() > exact
    assert Switch(text).sizeHint().width() > QFontMetricsF(tk.font()).horizontalAdvance(text)


def test_a_sheet_of_long_choices_clips_no_text():
    window = _window(1100, 720)
    sheet, pages = _sheet(window)
    page = QWidget()
    from PyQt6.QtWidgets import QVBoxLayout

    column = QVBoxLayout(page)
    column.addWidget(Segmented([(0, "Da una cartella", ""), (1, "Dallo scanner", ""), (2, "Dalla Scanlight", "")]))
    column.addWidget(Switch(LONG))
    column.addWidget(Fold("Diagnostica", "Un registro per segnalare un problema", QWidget()))
    pages.addWidget(page)
    _settle()
    assert clipped(sheet) == []


def test_import_returns_to_the_folder_height_after_a_taller_source(tmp_path):
    from tests.test_baryta_ui import _import_sheet, _Repo

    sheet, _controller, _toasts, window = _import_sheet(_Repo())
    window.show()
    sheet.open_sheet()
    _settle()
    folder = sheet.panel.height()
    tall = _tall(700)
    sheet.pages.addWidget(tall)
    sheet.pages.setCurrentWidget(tall)
    _settle()
    assert sheet.panel.height() > folder
    sheet.pages.setCurrentWidget(sheet.folder_page)
    _settle()
    assert sheet.panel.height() == folder
    assert clipped(sheet) == []


def test_a_pill_row_wraps_instead_of_squeezing():
    from negpy.desktop.baryta.kit import PillRow

    window = _window(1100, 720)
    sheet, pages = _sheet(window)
    page = QWidget()
    page.setFixedWidth(300)
    row = PillRow(Pill("Ovale"), Pill("Disegna a mano libera"), Pill("Sfumatura graduata"))
    page.setLayout(row)
    pages.addWidget(page)
    _settle()
    assert clipped(sheet) == []
    assert page.height() >= 2 * tk.CONTROL_HEIGHT


def test_a_fixed_width_panel_grows_with_a_row_that_wraps():
    from PyQt6.QtWidgets import QSizePolicy, QVBoxLayout

    from negpy.desktop.baryta.kit import Glass, PillRow

    window = _window(1100, 720)
    side = QVBoxLayout(window)
    panel = Glass()
    panel.setFixedWidth(300)
    panel.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
    column = QVBoxLayout(panel)
    column.addWidget(_wrapped())
    column.addLayout(PillRow(Pill("Ovale"), Pill("Disegna a mano libera"), Pill("Sfumatura graduata")))
    column.addWidget(label("Hint"))
    side.addWidget(panel)
    side.addStretch(1)
    _settle()
    assert panel.height() >= panel.heightForWidth(300)
    assert clipped(window) == []
