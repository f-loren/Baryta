"""On Windows a native canvas makes its ancestors native, and they take the clicks aimed at the sheets over them."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from negpy.desktop.session import AppState
from negpy.desktop.view.canvas import widget as canvas_widget


def test_the_canvas_makes_no_native_window_on_windows(qapp, monkeypatch):
    monkeypatch.setattr(canvas_widget.sys, "platform", "win32")
    ground = QWidget()
    canvas_widget.ImageCanvas(AppState(), parent=QWidget(ground))
    assert not ground.findChild(canvas_widget.ImageCanvas).testAttribute(Qt.WidgetAttribute.WA_NativeWindow)
    assert not any(w.testAttribute(Qt.WidgetAttribute.WA_NativeWindow) for w in ground.findChildren(QWidget))
