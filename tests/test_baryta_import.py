from types import SimpleNamespace
from unittest.mock import MagicMock

from PyQt6.QtCore import QObject, pyqtSignal

from negpy.desktop.view.baryta_import import show_new_rolls_converted


class _Signals(QObject):
    folder_roll_created = pyqtSignal(str)
    finished = pyqtSignal(list)
    thumbnail_activity_changed = pyqtSignal(str)


def _window():
    signals = _Signals()
    controller = SimpleNamespace(
        discovery_worker=SimpleNamespace(finished=signals.finished),
        thumbnail_activity_changed=signals.thumbnail_activity_changed,
        _thumbnail_queue_active=False,
        refresh_thumbnails_for=MagicMock(),
        state=SimpleNamespace(uploaded_files=[{"hash": "a"}, {"hash": "b"}]),
    )
    window = SimpleNamespace(
        controller=controller,
        right_panel=SimpleNamespace(library_tree=SimpleNamespace(folder_roll_created=signals.folder_roll_created)),
        set_light_table=MagicMock(),
    )
    show_new_rolls_converted(window)
    return window, signals


def test_a_new_roll_opens_on_the_light_table_and_renders_after_the_quick_previews(qapp) -> None:
    window, signals = _window()
    controller = window.controller
    controller._thumbnail_queue_active = True
    signals.folder_roll_created.emit("/roll")
    signals.finished.emit([])
    window.set_light_table.assert_called_once_with(True)
    controller.refresh_thumbnails_for.assert_not_called()
    controller._thumbnail_queue_active = False
    signals.thumbnail_activity_changed.emit("")
    controller.refresh_thumbnails_for.assert_called_once_with(["a", "b"])
    signals.thumbnail_activity_changed.emit("")
    assert controller.refresh_thumbnails_for.call_count == 1


def test_a_known_roll_opens_as_before(qapp) -> None:
    window, signals = _window()
    signals.finished.emit([])
    signals.thumbnail_activity_changed.emit("")
    window.set_light_table.assert_not_called()
    window.controller.refresh_thumbnails_for.assert_not_called()
