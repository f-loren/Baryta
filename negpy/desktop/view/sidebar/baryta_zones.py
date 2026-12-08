"""Where each NegPy card, panel group and Frame tab shows in Baryta: every one in exactly one zone.

This is the one table to change when a card moves. tests/test_baryta_zones.py checks it against
NegPy's surface (tests/negpy_surface.json), so a card that NegPy adds or renames fails until it has a zone.
"""

# Card section attributes on ControlsPanel. A Frame tab key keeps its upstream name, because
# shortcuts and the saved tab resolve by key; "retouch" shows as Dust.
CARD_ZONES = {
    "geometry": ("autocrop_section", "geometry_section"),
    "tone": ("tone_section",),
    "color": ("color_section",),
    "finish": ("paper_section", "lab_section", "finish_section", "toning_section", "altproc_section"),
    "retouch": ("retouch_section", "local_section"),
    "roll": ("film_section", "baseline_section", "process_section", "fade_section", "assembly_section", "presets_section"),
    # Set once per scanning rig, under the Roll card's Scanner Setup sub-header.
    "rig": ("demosaic_section", "optics_section", "sensor_section"),
}

# The Frame tabs that hold cards, in tab order. Crop opens "geometry" in place of the column.
FRAME_TAB_CARDS = ("geometry", "tone", "color", "finish", "retouch")

# RightPanel's groups. "column" is the Develop column; "back_row" opens behind its back row, in this order;
# "page" is a page of its own that the top bar opens.
GROUP_ZONES = {
    "library": "page",
    "roll": "column",
    "frame": "column",
    "export": "back_row",
    "metadata": "back_row",
    "scan": "page",
}

# RightPanel's Frame tabs. "tabs" have a button in the column; "crop" is the top bar's Crop;
# "menu" opens from the toolbar's ⋯ menu; "rail" is a tab in the Laboratory layout, and the tool rail
# beside the photo opens it in Develop.
TAB_ZONES = {
    "geometry": "crop",
    "tone": "tabs",
    "color": "tabs",
    "finish": "tabs",
    "retouch": "rail",
    "favourites": "menu",
    "history": "menu",
}

# NegPy methods that the layer replaces on an instance: a renamed one would leave the replacement uncalled.
_VIEW = "negpy.desktop.view"
REPLACED_METHODS = {
    f"{_VIEW}.sidebar.right_panel.RightPanel._switch_tab": ("index",),
    f"{_VIEW}.sidebar.right_panel.RightPanel._switch_group": ("index",),
    f"{_VIEW}.sidebar.right_panel.RightPanel.reveal_widget": ("widget",),
    f"{_VIEW}.sidebar.right_panel.RightPanel._resize_splitter_for_analysis": ("expanded",),
    f"{_VIEW}.sidebar.controls_panel.ControlsPanel._card_off_config": ("key",),
    f"{_VIEW}.sidebar.files._FilmGridView._paint_marks": ("painter", "delegate", "area"),
    f"{_VIEW}.widgets.tab_header.TabHeader._set_lead_visible": ("visible",),
    f"{_VIEW}.canvas.toolbar.ActionToolbar._sync_rows": (),
    f"{_VIEW}.canvas.toolbar.ActionToolbar.set_available_width": ("w",),
    f"{_VIEW}.canvas.toolbar.ActionToolbar._swap_tool_slider": ("path",),
    f"{_VIEW}.canvas.widget.ImageCanvas._raise_floating_widgets": (),
}


def groups_in(zone: str) -> tuple[str, ...]:
    return tuple(key for key, where in GROUP_ZONES.items() if where == zone)


def tabs_in(zone: str) -> tuple[str, ...]:
    return tuple(key for key, where in TAB_ZONES.items() if where == zone)
