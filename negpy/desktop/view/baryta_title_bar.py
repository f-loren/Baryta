"""The window's title bar in the panels' color.

macOS draws the window's own ground under a transparent title bar, so only the window buttons
show. Windows 11 paints its caption in the ground color. Elsewhere the desktop draws the title
bar, and the dark color scheme asks for its dark variant.
"""

import ctypes
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QGuiApplication

from negpy.desktop.view.styles.theme import THEME

_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36


def colorref(color: str) -> int:
    """A Windows COLORREF: 0x00BBGGRR."""
    c = QColor(color)
    return c.red() | c.green() << 8 | c.blue() << 16


def blend_title_bar(window) -> None:
    QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    if sys.platform == "darwin":
        window.setWindowFlag(Qt.WindowType.ExpandedClientAreaHint, True)
        window.setWindowFlag(Qt.WindowType.NoTitleBarBackgroundHint, True)
        window.winId()
        handle = window.windowHandle()

        # The content starts under the title bar; full screen has none.
        def inset() -> None:
            window.setContentsMargins(0, handle.safeAreaMargins().top(), 0, 0)

        # The window keeps the slot alive: PyQt drops a connected closure nobody else holds.
        window._title_inset = inset
        handle.safeAreaMarginsChanged.connect(inset)
        inset()
    elif sys.platform == "win32":
        hwnd = int(window.winId())
        for attribute, color in ((_DWMWA_CAPTION_COLOR, THEME.bg_dark), (_DWMWA_TEXT_COLOR, THEME.text_primary)):
            value = ctypes.c_uint(colorref(color))
            # Windows 10 has no caption color and answers with an error, which leaves its dark caption.
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
