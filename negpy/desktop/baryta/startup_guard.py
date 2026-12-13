"""A start that never takes a click or a key makes the next start a safe one, without the graphics card.

startup.json in the user folder holds two flags. `pending` is set at each start and cleared by the
first mouse press, wheel or key press that reaches one of the app's widgets, or by a quit. `safe` turns the
graphics card off and stays on until the user turns it off from the ⋯ menu.
"""

import json
import os
import sys
import threading
import time
import traceback

from PyQt6.QtCore import QEvent, QObject, QTimer
from PyQt6.QtWidgets import QApplication, QWidget

from negpy.kernel.system.config import APP_CONFIG, BASE_USER_DIR
from negpy.kernel.system.logging import get_logger

logger = get_logger(__name__)

STATE_PATH = os.path.join(BASE_USER_DIR, "startup.json")
STALL_SECONDS = 15.0
_INPUT = {
    QEvent.Type.MouseButtonPress,
    QEvent.Type.NonClientAreaMouseButtonPress,
    QEvent.Type.KeyPress,
    QEvent.Type.Wheel,
}


def _read(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path: str, state: dict) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except OSError as e:
        logger.warning("Could not write %s: %s", path, e)


def begin(path: str = STATE_PATH) -> tuple[bool, bool]:
    """Call before the GPU starts. Returns (safe, just_failed): just_failed when the last start took no input."""
    state = _read(path)
    just_failed = bool(state.get("pending"))
    safe = bool(state.get("safe")) or just_failed
    if just_failed:
        logger.warning("The last start took no click or key: this start runs without the graphics card")
    _write(path, {"pending": True, "safe": safe})
    if safe:
        go_without_gpu()
    return safe, just_failed


def go_without_gpu() -> None:
    """The engine renders on the CPU and the canvas never asks for an adapter."""
    from negpy.infrastructure.gpu.device import GPUDevice

    APP_CONFIG.use_gpu = False
    if GPUDevice._instance is None:
        stub = GPUDevice.__new__(GPUDevice)
        stub.adapter, stub.device, stub.limits = None, None, {}
        GPUDevice._instance = stub
    os.environ.pop("QSG_RHI_BACKEND", None)
    logger.info("Graphics card off (safe start)")


def leave_safe(path: str = STATE_PATH) -> None:
    """The next start uses the graphics card again."""
    _write(path, {**_read(path), "safe": False})


class InputWatch(QObject):
    """Clears `pending` at the first real input that reaches a widget, then removes itself."""

    def __init__(self, app: QApplication, path: str = STATE_PATH):
        super().__init__(app)
        self._app, self._path = app, path
        app.installEventFilter(self)
        # Qt drops a close aimed at a window that a modal blocks, so a quit means the window answered.
        app.aboutToQuit.connect(self._answered)

    def _answered(self) -> None:
        self._app.removeEventFilter(self)
        _write(self._path, {**_read(self._path), "pending": False})

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() in _INPUT and isinstance(obj, QWidget):
            self._answered()
            logger.info("First input reached %s", type(obj).__name__)
        return False


def window_report() -> str:
    """Every top-level widget that is shown, and what holds input, for the log."""
    app = QApplication.instance()
    lines = [f"modal={type(app.activeModalWidget()).__name__} popup={type(app.activePopupWidget()).__name__}"]
    for w in app.topLevelWidgets():
        if w.isVisible():
            g = w.frameGeometry()
            line = (
                f"{type(w).__name__} {g.x()},{g.y()} {g.width()}x{g.height()} enabled={w.isEnabled()} flags={int(w.windowFlags().value):#x}"
            )
            if sys.platform == "win32":
                import ctypes

                hwnd = int(w.winId())
                line += f" win32_enabled={bool(ctypes.windll.user32.IsWindowEnabled(hwnd))}"
            lines.append(line)
    lines += [f"screen {s.name()} {s.geometry().getRect()} dpr={s.devicePixelRatio()}" for s in app.screens()]
    return "\n  ".join(lines)


class StallWatch:
    """A main-thread beat; a guard thread logs every thread's stack when the beat stops for STALL_SECONDS."""

    def __init__(self, parent: QObject):
        self._beat = time.monotonic()
        self._timer = QTimer(parent)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        threading.Thread(target=self._guard, name="baryta-stall-watch", daemon=True).start()

    def _tick(self) -> None:
        self._beat = time.monotonic()

    def _guard(self) -> None:
        reported = 0.0
        while True:
            time.sleep(2.0)
            beat = self._beat
            if time.monotonic() - beat > STALL_SECONDS and beat != reported:
                reported = beat
                frame = sys._current_frames().get(threading.main_thread().ident)
                stack = "".join(traceback.format_stack(frame)) if frame else "?"
                logger.warning("The main thread has been busy for %.0f s:\n%s", time.monotonic() - beat, stack)


def watch(app: QApplication, window: QWidget) -> None:
    """Starts the input and stall watches, and logs the windows once the start has settled."""
    window._input_watch = InputWatch(app)
    window._stall_watch = StallWatch(window)
    QTimer.singleShot(10_000, lambda: logger.info("Windows after start:\n  %s", window_report()))
