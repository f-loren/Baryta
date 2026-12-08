"""The window's ground: the open frame in gray, blurred and darkened, under every glass panel."""

from functools import lru_cache
from typing import Optional

import numpy as np

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import Glass, glass_path

SHADOW_STEPS = 6
SHADOW_OFFSET = 10
SHADOW_ALPHA = 0.35


def ground_gray(value: int) -> int:
    """One gray level of the frame as the ground shows it."""
    v = ((value / 255 - 0.5) * tk.GROUND_CONTRAST + 0.5) * tk.T.ground_brightness
    return min(tk.GROUND_CAP, round(max(0.0, v) * 255))


@lru_cache(maxsize=2)
def _tone_table(_brightness: float) -> np.ndarray:
    return np.array([ground_gray(v) for v in range(256)], dtype=np.uint8)


def ground_image(frame: QImage) -> QImage:
    """The frame a few pixels wide, gray, toned for the ground; drawn large and smooth it is the blur."""
    small = frame.scaledToWidth(tk.GROUND_BLUR_WIDTH, Qt.TransformationMode.SmoothTransformation)
    small = small.convertToFormat(QImage.Format.Format_Grayscale8)
    table = _tone_table(tk.T.ground_brightness)
    ptr = small.constBits()
    ptr.setsize(small.sizeInBytes())
    rows = np.frombuffer(ptr, np.uint8).reshape(small.height(), small.bytesPerLine())[:, : small.width()]
    toned = np.ascontiguousarray(table[rows])
    return QImage(toned.data, toned.shape[1], toned.shape[0], toned.shape[1], QImage.Format.Format_Grayscale8).copy()


class Ground(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._small: Optional[QImage] = None
        self._cache: Optional[QPixmap] = None

    def set_frame(self, frame: Optional[QImage]) -> None:
        self._small = ground_image(frame) if frame is not None and not frame.isNull() else None
        self._cache = None
        self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._cache = None
        super().resizeEvent(event)

    def _pixmap(self) -> QPixmap:
        if self._cache is None or self._cache.size() != self.size():
            pixmap = QPixmap(self.size())
            pixmap.fill(tk.T.stage)
            if self._small is not None:
                p = QPainter(pixmap)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                # Cover the window, with a margin so the blurred edge stays outside.
                scale = max(self.width() / self._small.width(), self.height() / self._small.height()) * 1.2
                w, h = self._small.width() * scale, self._small.height() * scale
                p.drawImage(QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), self._small)
                p.end()
            self._cache = pixmap
        return self._cache

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.drawPixmap(0, 0, self._pixmap())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        # The glass shadow: a few widening rounded rects below each visible panel.
        for glass in self.findChildren(Glass):
            if not glass.isVisible() or glass.window() is not self.window():
                continue
            rect = QRectF(glass.rect()).translated(QPointF(glass.mapTo(self, glass.rect().topLeft())))
            # Like a CSS box shadow, nothing of it falls under the translucent panel itself.
            outside = QPainterPath()
            outside.addRect(QRectF(self.rect()))
            p.setClipPath(outside.subtracted(glass_path(rect)))
            for step in range(SHADOW_STEPS, 0, -1):
                grow = step * 3
                color = QColor(0, 0, 0)
                color.setAlphaF(SHADOW_ALPHA / SHADOW_STEPS)
                p.setBrush(color)
                p.drawPath(glass_path(rect.adjusted(-grow, -grow + SHADOW_OFFSET, grow, grow + SHADOW_OFFSET), tk.RADIUS_PANEL + grow))
        p.end()
