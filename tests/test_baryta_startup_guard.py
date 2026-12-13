import json

import pytest
from PyQt6.QtCore import QEvent, QPointF, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QWidget

from negpy.desktop.baryta import startup_guard
from negpy.infrastructure.gpu.device import GPUDevice
from negpy.kernel.system.config import APP_CONFIG


@pytest.fixture
def gpu_untouched():
    instance, use_gpu = GPUDevice._instance, APP_CONFIG.use_gpu
    yield
    GPUDevice._instance, APP_CONFIG.use_gpu = instance, use_gpu


def test_a_start_after_a_start_with_input_uses_the_gpu(tmp_path, gpu_untouched):
    path = str(tmp_path / "startup.json")
    assert startup_guard.begin(path) == (False, False)
    assert json.loads(open(path).read()) == {"pending": True, "safe": False}


def test_a_start_after_a_start_without_input_runs_without_the_gpu(tmp_path, gpu_untouched):
    path = str(tmp_path / "startup.json")
    open(path, "w").write(json.dumps({"pending": True, "safe": False}))
    GPUDevice._instance = None
    assert startup_guard.begin(path) == (True, True)
    assert not GPUDevice.get().is_available
    assert APP_CONFIG.use_gpu is False


def test_safe_stays_until_the_user_leaves_it(tmp_path, gpu_untouched):
    path = str(tmp_path / "startup.json")
    open(path, "w").write(json.dumps({"pending": False, "safe": True}))
    assert startup_guard.begin(path) == (True, False)
    startup_guard.leave_safe(path)
    assert json.loads(open(path).read())["safe"] is False


def test_the_first_click_clears_pending(tmp_path, qapp):
    path = str(tmp_path / "startup.json")
    open(path, "w").write(json.dumps({"pending": True, "safe": False}))
    watch = startup_guard.InputWatch(qapp, path)
    widget = QWidget()
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(1, 1),
        QPointF(1, 1),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    qapp.sendEvent(widget, press)
    assert json.loads(open(path).read()) == {"pending": False, "safe": False}
    watch.deleteLater()


def test_the_window_report_names_the_shown_windows(qapp):
    widget = QWidget()
    widget.show()
    assert "QWidget" in startup_guard.window_report()
    widget.close()
