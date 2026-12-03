"""Glass: a blurred copy of the open frame behind the top bar, the column and the bar under the photo.

The canvas keeps its own ground, the neutral gray the user picked to judge the print against.
"""

from PyQt6.QtCore import QEvent, QObject, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication

from negpy.desktop.view.styles.theme import THEME

GLASS_SETTING = "baryta_glass"
# A few pixels across, drawn large with smooth scaling: the scaling is the blur.
AMBIENT_WIDTH = 24
# Night darkens the frame and Day lightens it, then the panel ground covers most of it: text keeps
# 4.5:1 over a white frame by night and a black one by day (tests/test_baryta_glass.py).
VEIL_ALPHA = 0.45
GROUND_ALPHA = 0.8
# The surfaces that let the ambient through. A class selector with a dot matches that class only,
# so a button or a field keeps its own fill.
_CLEAR = (
    "QMainWindow",
    "BarytaTopBar",
    "QWidget#action_bar",
    "QDockWidget#controls_dock",
    "QDockWidget#controls_dock .QWidget",
    "QDockWidget#controls_dock .QFrame",
    "QDockWidget#controls_dock .QScrollArea",
    "QDockWidget#controls_dock .QStackedWidget",
    "QDockWidget#controls_dock .QSplitter",
    "QDockWidget#controls_dock RightPanel",
    "QDockWidget#controls_dock CollapsibleSection",
    "QDockWidget#controls_dock OverflowBar",
    "FileBrowser",
    "FileBrowser .QWidget",
)


def glass_stylesheet() -> str:
    return ",\n".join(_CLEAR) + " {\n    background: transparent;\n}\nQWidget#action_bar {\n    border-top: none;\n}\n"


def ground_is_dark() -> bool:
    return QColor(THEME.bg_dark).lightnessF() < 0.5


def ambient_pixmap(frame: QImage, width: int, height: int) -> QPixmap:
    small = frame.scaled(AMBIENT_WIDTH, max(1, AMBIENT_WIDTH * frame.height() // max(1, frame.width())))
    pixmap = QPixmap(width, height)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    # Cover the window, cropping the frame's long side; the margin keeps the blurred edge outside.
    scale = max(width / small.width(), height / small.height()) * 1.2
    w, h = small.width() * scale, small.height() * scale
    painter.drawImage(QRectF((width - w) / 2, (height - h) / 2, w, h), small)
    veil = QColor(THEME.mark_shadow if ground_is_dark() else THEME.mark_photo)
    veil.setAlphaF(VEIL_ALPHA)
    painter.fillRect(pixmap.rect(), veil)
    ground = QColor(THEME.bg_dark)
    ground.setAlphaF(GROUND_ALPHA)
    painter.fillRect(pixmap.rect(), ground)
    painter.end()
    return pixmap


class _Ambient(QObject):
    def __init__(self, window) -> None:
        super().__init__(window)
        self._window = window
        self._frame: QImage | None = None
        self._key: object = None
        self._pixmap: QPixmap | None = None
        window.installEventFilter(self)
        window.controller.image_updated.connect(self.refresh)

    def refresh(self) -> None:
        """A new frame, or the first picture of one, takes a new ambient; an edit keeps it."""
        state = self._window.controller.state
        key = (state.current_file_path, self._frame is None)
        frame = self._window.canvas._navigator_image()
        if frame is None or frame.isNull() or key == self._key:
            return
        self._key = (state.current_file_path, False)
        self._frame = frame.copy()
        self._pixmap = None
        self._window.update()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self._window and event.type() == QEvent.Type.Paint:
            painter = QPainter(obj)
            if self._frame is None:
                painter.fillRect(obj.rect(), QColor(THEME.bg_dark))
            else:
                if self._pixmap is None or self._pixmap.size() != obj.size():
                    self._pixmap = ambient_pixmap(self._frame, obj.width(), obj.height())
                painter.drawPixmap(0, 0, self._pixmap)
            painter.end()
        return False


def glass_behind_panels(window) -> None:
    if not window.controller.session.repo.get_global_setting(GLASS_SETTING, True):
        return
    app = QApplication.instance()
    app.setStyleSheet(app.styleSheet() + glass_stylesheet())
    window.ambient = _Ambient(window)
    window.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
