"""Baryta's first views: one prompt in an empty window, then a new roll on the Light Table, with every frame converted."""

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QLabel, QPushButton

from negpy.desktop.view.styles.templates import hint_label, icon_text, wrap_tooltip
from negpy.desktop.view.styles.theme import THEME
from negpy.features.exposure import analysis
from negpy.kernel.system.i18n import tr
from negpy.kernel.system.paths import get_resource_path

LOGO_SIZE = 76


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


def one_prompt_on_first_launch(window) -> None:
    """An empty window asks for one thing, a folder of scans, beside the drop hint. The tour stays
    in the Help menu, and the Library's own import stays in its Import menu."""
    empty = window.empty_state
    empty.load_btn.setText(icon_text(tr("Open a Folder of Scans…")))
    empty.load_btn.setToolTip(wrap_tooltip(tr("Open a folder of scans as a roll, converted and ready to edit")))
    empty.load_btn.clicked.disconnect()
    empty.load_btn.clicked.connect(window.right_panel.library_tree.prompt_import_folder)
    empty.tour_btn.hide()
    _welcome(empty)
    _hide_strip_until_files(window)
    library_empty = window.right_panel.library_tree.empty_label
    for button in library_empty.findChildren(QPushButton):
        button.hide()
    for label in library_empty.findChildren(QLabel):
        if label.wordWrap():
            # A wrapped label held to its own width by a centering layout gets the height of one line.
            library_empty.layout().setAlignment(label, Qt.AlignmentFlag(0))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)


def plain_strip_labels() -> list[tuple[str, str]]:
    """The Test Strip's (column, row) labels in words: only the ends of each ladder are named."""
    densities, last_g = analysis.STRIP_DENSITIES, len(analysis.STRIP_GRADES) - 1
    # A lower density prints lighter, whichever way the ladder runs.
    lighter, darker = densities.index(min(densities)), densities.index(max(densities))
    density = {lighter: tr("Lighter"), darker: tr("Darker")}
    # A higher ISO-R grade prints softer.
    grade = {0: tr("Harder"), last_g: tr("Softer")}
    return [(density.get(d, ""), grade.get(g, "")) for g in range(last_g + 1) for d in range(len(densities))]


def _welcome(empty) -> None:
    """The logo, the name and a sentence over the button, and the three steps of the work under it."""
    layout = empty.layout()
    logo = QLabel()
    logo.setPixmap(QIcon(get_resource_path("media/icons/icon.svg")).pixmap(LOGO_SIZE, LOGO_SIZE))
    title = QLabel(tr("Baryta"))
    title.setStyleSheet(f"color: {THEME.text_primary}; font-size: {THEME.font_size_display}px; font-weight: {THEME.weight_semibold};")
    lead = QLabel(tr("Develop your film scans into prints."))
    lead.setStyleSheet(f"color: {THEME.text_secondary}; font-size: {THEME.font_size_header}px;")
    for at, widget in enumerate((logo, title, lead)):
        layout.insertWidget(at, widget, alignment=Qt.AlignmentFlag.AlignHCenter)
    steps = hint_label(tr("1 Open a roll · 2 Check the contact sheet · 3 Fix the frames that stand out"))
    steps.setWordWrap(False)
    layout.addSpacing(THEME.space_xl)
    layout.addWidget(steps, alignment=Qt.AlignmentFlag.AlignHCenter)


def _hide_strip_until_files(window) -> None:
    """With no frame loaded the Film Strip is an empty band, so it stays closed. A saved choice to close it holds."""
    from negpy.desktop.view.main_window import _STRIP_EXPANDED_KEY

    session = window.controller.session

    def sync() -> None:
        wanted = bool(session.repo.get_global_setting(_STRIP_EXPANDED_KEY, True)) and bool(window.state.uploaded_files)
        if wanted != window.film_strip_expanded():
            window.set_film_strip_expanded(wanted, persist=False)

    session.files_changed.connect(sync)
    session.session_emptied.connect(sync)
    sync()
