"""Baryta's first view of a new roll: the Light Table, with every frame converted."""

from PyQt6.QtCore import QTimer


def show_new_rolls_converted(window) -> None:
    """A roll imported for the first time opens on the Light Table. Once its quick previews are in,
    every frame renders with its own edit, which meters itself (Auto Density and Auto Grade).
    The first frame opened from it shows the Test Strip, so the first gesture is a choice by eye."""
    controller = window.controller
    state = {"imported": False, "loaded": False, "strip": False}

    def convert() -> None:
        if state["loaded"] and not controller._thumbnail_queue_active:
            state["imported"] = state["loaded"] = False
            state["strip"] = True
            controller.refresh_thumbnails_for([a["hash"] for a in controller.state.uploaded_files])

    def on_new_roll(_path: str) -> None:
        state["imported"] = True

    def on_failed(_message: str) -> None:
        # A failed discovery emits no finished, so the next roll opened would take this one's first view.
        state["imported"] = False

    def on_loaded(_assets) -> None:
        # Connected after the controller's own slot: the frames are in and their quick previews queued.
        if state["imported"]:
            state["loaded"] = True
            window.set_light_table(True)
            convert()

    def open_strip() -> None:
        # The strip prints from the decoded frame, and a render of a frame still loading drops it.
        if (
            state["strip"]
            and not window.light_table_active()
            and controller._foreground_preview_generation is None
            and controller.state.preview_raw is not None
            and not controller.state.last_metrics.get("splash")
        ):
            state["strip"] = False
            controller.toggle_test_strip(force=True)

    window.right_panel.library_tree.folder_roll_created.connect(on_new_roll)
    controller.discovery_worker.finished.connect(on_loaded)
    controller.discovery_worker.error.connect(on_failed)
    controller.thumbnail_activity_changed.connect(lambda key: key or convert())
    # Opening the frame already loaded repaints nothing, so the strip cannot wait for a render.
    window.file_browser.light_table_opened.connect(lambda: QTimer.singleShot(0, open_strip))
    controller.image_updated.connect(open_strip)
