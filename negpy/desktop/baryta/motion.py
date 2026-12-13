"""Baryta's transitions: their length, and the system's Reduce Motion, which Qt does not read."""

import ctypes
import subprocess
import sys
from functools import cache
from typing import Optional

from PyQt6.QtCore import QEasingCurve, QEvent, QObject, QVariantAnimation
from PyQt6.QtGui import QColor

HOVER_MS = 150


def _read(command: list[str]) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=0.5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


@cache
def reduce_motion() -> bool:
    """Whether the system asks for no animation: Reduce Motion on macOS, animations off on Windows and GNOME."""
    if sys.platform == "darwin":
        return _read(["defaults", "read", "com.apple.universalaccess", "reduceMotion"]) == "1"
    if sys.platform == "win32":
        animate = ctypes.c_bool(True)
        spi_getclientareaanimation = 0x1042
        ok = ctypes.windll.user32.SystemParametersInfoW(spi_getclientareaanimation, 0, ctypes.byref(animate), 0)  # type: ignore[attr-defined]
        return bool(ok) and not animate.value
    return _read(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"]) == "false"


def duration(ms: int) -> int:
    """*ms*, or no time at all when the system asks for no motion."""
    return 0 if reduce_motion() else ms


def blend(a: Optional[QColor], b: Optional[QColor], t: float) -> Optional[QColor]:
    """*a* at ``t`` 0 to *b* at 1; ``None`` is no fill, which fades as *b* or *a* at zero alpha."""
    if a is None and b is None:
        return None
    if a is None:
        a = QColor(b)
        a.setAlpha(0)
    elif b is None:
        b = QColor(a)
        b.setAlpha(0)
    return QColor.fromRgbF(*(x + (y - x) * t for x, y in zip(a.getRgbF(), b.getRgbF())))


class HoverFade(QObject):
    """A 0 to 1 value that follows the pointer over *widget* in 150 ms, so its colors ease in and out.

    A hidden widget drops to 0 at once: it gets no Leave while it is hidden."""

    def __init__(self, widget):
        super().__init__(widget)
        self.value = 0.0
        self._widget = widget
        self._animation = QVariantAnimation(self)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._step)
        widget.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.Enter:
            self.go(True)
        elif kind == QEvent.Type.Leave:
            self.go(False)
        elif kind == QEvent.Type.Hide:
            self._animation.stop()
            self.value = 0.0
        return False

    def _step(self, value) -> None:
        self.value = float(value)
        self._widget.update()

    def go(self, inside: bool) -> None:
        target = 1.0 if inside else 0.0
        ms = duration(HOVER_MS)
        self._animation.stop()
        if not ms:
            self._step(target)
            return
        self._animation.setDuration(ms)
        self._animation.setStartValue(self.value)
        self._animation.setEndValue(target)
        self._animation.start()
