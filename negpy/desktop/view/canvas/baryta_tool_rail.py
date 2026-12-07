"""The tools that work on the photo, in a rail beside it: Crop, Dust, Clone and Dodge and Burn.
A tool's page in the panel holds its settings; the rail shows which tool is on."""

import qtawesome as qta
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from negpy.desktop.view.shortcut_registry import tooltip_with_shortcut
from negpy.desktop.view.sidebar.baryta_develop import tool_names
from negpy.desktop.view.styles.theme import THEME
from negpy.kernel.system.i18n import tr

RAIL_WIDTH = 88
RAIL_ICON_SIZE = 24
# (tool, icon, tooltip, shortcut action), top to bottom; a rule parts Crop from the retouching tools.
RAIL_TOOLS = (
    ("crop", "fa5s.crop-alt", tr("Crop and straighten the frame"), None),
    ("dust", "fa5s.eraser", tr("Remove dust and scratches: paint over them, or let NegPy find them"), "pick_dust"),
    ("clone", "fa5s.clone", tr("Copy film from one area over a defect"), "clone_tool"),
    ("dodge", "fa5s.adjust", tr("Lighten or darken one area of the print, as under the enlarger"), "local_draw"),
)


class ToolRail(QWidget):
    def __init__(self, window) -> None:
        super().__init__()
        self.setObjectName("baryta_tool_rail")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(RAIL_WIDTH)
        self._window = window
        self._pages = window.right_panel.develop_tools
        col = QVBoxLayout(self)
        col.setContentsMargins(THEME.space_xs, THEME.space_lg, THEME.space_xs, THEME.space_lg)
        col.setSpacing(THEME.space_xs)
        names = tool_names()
        self.buttons = {}
        for tool, icon, tip, action in RAIL_TOOLS:
            btn = QToolButton()
            btn.setObjectName("baryta_rail_tool")
            btn.setCheckable(True)
            btn.setText(names[tool])
            btn.setIcon(qta.icon(icon, color=THEME.text_secondary, color_on=THEME.text_primary, color_disabled=THEME.text_muted))
            btn.setIconSize(QSize(RAIL_ICON_SIZE, RAIL_ICON_SIZE))
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setToolTip(tooltip_with_shortcut(tip, action))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            btn.clicked.connect(lambda _checked=False, tool=tool: self._pages.arm(tool))
            col.addWidget(btn)
            self.buttons[tool] = btn
            if tool == "crop":
                rule = QFrame()
                rule.setObjectName("baryta_rail_rule")
                rule.setFixedHeight(1)
                col.addWidget(rule)
        col.addStretch(1)
        session = window.controller.session
        session.state_changed.connect(self.sync)
        window.right_panel.crop_view.changed.connect(lambda _on: self.sync())
        window.central_stack.currentChanged.connect(lambda _i: self.sync())
        self.sync()

    def sync(self, *_args) -> None:
        state = self._window.controller.session.state
        self._pages.sync()
        on_canvas = self._window.central_stack.currentWidget() is self._window.canvas
        self.setVisible(on_canvas)
        for tool, btn in self.buttons.items():
            btn.setEnabled(bool(state.current_file_path))
            btn.setChecked(self._pages.tool == tool)


def rail_beside_the_photo(window) -> None:
    """The rail runs down the window's left edge, beside the photo and the strip under it."""
    window.tool_rail = ToolRail(window)
    row_widget = QWidget()
    row = QHBoxLayout(row_widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    window.central_layout.replaceWidget(window.strip_splitter, row_widget)
    row.addWidget(window.tool_rail)
    row.addWidget(window.strip_splitter, 1)
