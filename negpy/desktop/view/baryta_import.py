"""Baryta's first view of a new roll: the Light Table, with every frame converted."""


def show_new_rolls_converted(window) -> None:
    """A roll imported for the first time opens on the Light Table. Once its quick previews are in,
    every frame renders with its own edit, which meters itself (Auto Density and Auto Grade)."""
    controller = window.controller
    state = {"imported": False, "loaded": False}

    def convert() -> None:
        if state["loaded"] and not controller._thumbnail_queue_active:
            state["imported"] = state["loaded"] = False
            controller.refresh_thumbnails_for([a["hash"] for a in controller.state.uploaded_files])

    def on_new_roll(_path: str) -> None:
        state["imported"] = True

    def on_loaded(_assets) -> None:
        # Connected after the controller's own slot: the frames are in and their quick previews queued.
        if state["imported"]:
            state["loaded"] = True
            window.set_light_table(True)
            convert()

    window.right_panel.library_tree.folder_roll_created.connect(on_new_roll)
    controller.discovery_worker.finished.connect(on_loaded)
    controller.thumbnail_activity_changed.connect(lambda key: key or convert())
