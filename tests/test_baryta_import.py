from types import SimpleNamespace
from unittest.mock import MagicMock

from PyQt6.QtCore import QObject, pyqtSignal

from negpy.desktop.view.baryta_import import show_new_rolls_converted


class _Signals(QObject):
    folder_roll_created = pyqtSignal(str)
    finished = pyqtSignal(list)
    error = pyqtSignal(str)
    thumbnail_activity_changed = pyqtSignal(str)
    image_updated = pyqtSignal()
    light_table_opened = pyqtSignal()


def _window():
    signals = _Signals()
    controller = SimpleNamespace(
        discovery_worker=SimpleNamespace(finished=signals.finished, error=signals.error),
        thumbnail_activity_changed=signals.thumbnail_activity_changed,
        _thumbnail_queue_active=False,
        refresh_thumbnails_for=MagicMock(),
        image_updated=signals.image_updated,
        _foreground_preview_generation=None,
        toggle_test_strip=MagicMock(),
        state=SimpleNamespace(uploaded_files=[{"hash": "a"}, {"hash": "b"}], preview_raw=object(), last_metrics={}),
    )
    window = SimpleNamespace(
        controller=controller,
        right_panel=SimpleNamespace(library_tree=SimpleNamespace(folder_roll_created=signals.folder_roll_created)),
        set_light_table=MagicMock(),
        light_table_active=MagicMock(return_value=False),
        file_browser=SimpleNamespace(light_table_opened=signals.light_table_opened),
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


def test_a_failed_import_leaves_the_next_roll_as_before(qapp) -> None:
    window, signals = _window()
    signals.folder_roll_created.emit("/roll")
    signals.error.emit("unreadable")
    signals.finished.emit([])
    signals.thumbnail_activity_changed.emit("")
    window.set_light_table.assert_not_called()
    window.controller.refresh_thumbnails_for.assert_not_called()


def test_a_known_roll_opens_as_before(qapp) -> None:
    window, signals = _window()
    signals.finished.emit([])
    signals.thumbnail_activity_changed.emit("")
    window.set_light_table.assert_not_called()
    window.controller.refresh_thumbnails_for.assert_not_called()


def test_the_first_frame_opened_from_a_new_roll_shows_the_test_strip(qapp) -> None:
    window, signals = _window()
    controller = window.controller
    signals.folder_roll_created.emit("/roll")
    signals.finished.emit([])
    window.light_table_active.return_value = True
    signals.image_updated.emit()
    controller.toggle_test_strip.assert_not_called()
    window.light_table_active.return_value = False
    controller._foreground_preview_generation = 7
    signals.image_updated.emit()
    controller.toggle_test_strip.assert_not_called()
    controller._foreground_preview_generation = None
    signals.image_updated.emit()
    controller.toggle_test_strip.assert_called_once_with(force=True)
    signals.image_updated.emit()
    assert controller.toggle_test_strip.call_count == 1


def test_a_known_roll_never_opens_the_test_strip(qapp) -> None:
    window, signals = _window()
    signals.finished.emit([])
    signals.image_updated.emit()
    window.controller.toggle_test_strip.assert_not_called()
