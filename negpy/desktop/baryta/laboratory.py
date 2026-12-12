"""The Laboratory: NegPy's own cards, in Baryta's look, in a drawer at the right of the window.

Every engine setting is here, a new NegPy one included, until Baryta draws it in its own place.
The cards come from one ``ControlsPanel``, which keeps their sync, resets and roll values.
"""

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.dress import dress_cards
from negpy.desktop.baryta.kit import Glass, Pill, label
from negpy.kernel.system.i18n import tr

DRAWER_WIDTH = 460


def panel_cards(panel) -> list:
    """Every card of *panel*, in the order NegPy builds them."""
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection

    return [w for w in vars(panel).values() if isinstance(w, CollapsibleSection)]


class Laboratory(Glass):
    shown = pyqtSignal(bool)

    def __init__(self, controller, parent: QWidget):
        # Opaque: the drawer lies over Develop's panel, whose text would show through the glass.
        super().__init__(parent, sheet=True, opaque=True)
        self.controller = controller
        self.cards: list = []
        self.setFixedWidth(DRAWER_WIDTH)
        self.setAccessibleName(tr("Laboratory"))
        column = QVBoxLayout(self)
        column.setContentsMargins(tk.SPACE_L, tk.SPACE_L, tk.SPACE_S, tk.SPACE_L)
        column.setSpacing(tk.SPACE_S)
        head = QHBoxLayout()
        head.addWidget(label(tr("Laboratory"), size=tk.FONT_TITLE, bold=True), 1)
        self.close_button = Pill(icon="ph.x")
        self.close_button.setAccessibleName(tr("Close"))
        self.close_button.setToolTip(tr("Close the Laboratory"))
        self.close_button.clicked.connect(self.hide)
        head.addWidget(self.close_button)
        column.addLayout(head)
        lead = label(tr("The engine's own cards. Every setting is here, also the ones Baryta does not show yet."), color=tk.T.ink2)
        lead.setWordWrap(True)
        column.addWidget(lead)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.scroll.viewport().setAutoFillBackground(False)
        column.addWidget(self.scroll, 1)
        self._built = False
        self.hide()

    def build(self) -> None:
        """Build the cards once, on first use: they are many and most sessions never open them."""
        if self._built:
            return
        self._built = True
        from negpy.desktop.view.sidebar.controls_panel import ControlsPanel
        from negpy.desktop.view.sidebar.export import ExportSidebar
        from negpy.desktop.view.sidebar.metadata import MetadataSidebar
        from negpy.desktop.view.widgets.collapsible import make_section
        from negpy.desktop.view.widgets.gear_library_panel import GearLibraryPanel

        controller = self.controller
        repo = controller.session.repo
        self.panel = ControlsPanel(controller)
        self.export_sidebar = ExportSidebar(controller)
        # The export sheet writes without a render; this card reads the settings back on its own.
        controller.config_updated.connect(self.export_sidebar.sync_ui)
        self.metadata_sidebar = MetadataSidebar(controller)
        self.metadata_sidebar.attach_gear_panel(GearLibraryPanel(current_config_fn=lambda: controller.state.config, repo=repo))
        extra = [
            make_section(repo, tr("Metadata"), "metadata", self.metadata_sidebar, "fa5s.tags"),
            make_section(repo, tr("Export"), "export", self.export_sidebar, "fa5s.file-export"),
        ]
        body = QWidget()
        stack = QVBoxLayout(body)
        stack.setContentsMargins(0, 0, tk.SPACE_S, 0)
        stack.setSpacing(tk.SPACE_S)
        self.cards = panel_cards(self.panel) + extra
        for card in self.cards:
            stack.addWidget(card)
        stack.addStretch(1)
        self.scroll.setWidget(body)
        self.panel._sync_all_sidebars()
        self.export_sidebar.sync_ui()
        self.metadata_sidebar.sync_ui()
        dress_cards(body)
        # NegPy's rows set the column's least width; the drawer grows to it, so nothing clips.
        self.setFixedWidth(
            max(
                DRAWER_WIDTH,
                body.minimumSizeHint().width() + self.scroll.verticalScrollBar().sizeHint().width() + tk.SPACE_L + tk.SPACE_S + tk.SPACE_S,
            )
        )

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.shown.emit(True)

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self.shown.emit(False)

    def card_titles(self) -> list[tuple[str, object]]:
        self.build()
        return [(card._title_text, card) for card in self.cards]

    def open_drawer(self, card=None) -> None:
        self.build()
        self.place()
        self.show()
        self.raise_()
        if card is not None:
            card.set_expanded(True)
            # After the layout grows the opened card, or the scroll stops short of it.
            QTimer.singleShot(0, lambda: self.scroll.ensureWidgetVisible(card, 0, 0))

    def toggle(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.open_drawer()

    def place(self) -> None:
        parent = self.parentWidget()
        top = tk.TOP_BAR_HEIGHT
        self.setGeometry(parent.width() - self.width() - tk.WINDOW_MARGIN, top, self.width(), parent.height() - top - tk.WINDOW_MARGIN)
