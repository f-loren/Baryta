"""Baryta's Export sheet, ⌘K and the Laboratory: the choices behind them."""

from dataclasses import replace

from negpy.desktop.baryta.commands import Command, matches
from negpy.desktop.baryta.export_sheet import (
    DEVELOPED,
    ROLL,
    THIS,
    TIFF16,
    destination,
    export_choice,
    format_choice,
    with_format,
    with_long_edge,
)
from negpy.domain.models import ExportConfig, ExportFormat, ExportPresetOutputMode, ExportResolutionMode

FILES = [
    {"hash": "a", "path": "/roll/a.tif"},
    {"hash": "b", "path": "/roll/b.tif", "excluded": True},
    {"hash": "c", "path": "/roll/c.tif"},
    {"hash": "d", "path": "/roll/d.tif"},
]


def _hashes(frames):
    return [f["hash"] for f in frames]


def test_developed_is_the_selections_frames_with_an_edit():
    assert _hashes(export_choice(DEVELOPED, FILES, [0, 1, 2], None, {"a", "b", "d"})) == ["a"]


def test_developed_without_a_selection_reads_the_whole_roll():
    assert _hashes(export_choice(DEVELOPED, FILES, [], None, {"c", "d"})) == ["c", "d"]


def test_a_selection_of_rejected_frames_offers_nothing():
    assert export_choice(DEVELOPED, FILES, [1], None, {"a", "b", "c"}) == []


def test_a_rejected_frame_never_goes_out():
    assert _hashes(export_choice(ROLL, FILES, [], None, set())) == ["a", "c", "d"]
    assert export_choice(THIS, FILES, [], "b", {"b"}) == []
    assert _hashes(export_choice(THIS, FILES, [], "c", set())) == ["c"]


def test_the_folder_follows_negpys_output_mode():
    export = ExportConfig(output_mode=ExportPresetOutputMode.SUBFOLDER_OF_SOURCE, output_subfolder="export", export_path="/out")
    assert destination(export, FILES) == "/roll/export"
    assert destination(replace(export, output_mode=ExportPresetOutputMode.SAME_AS_SOURCE), FILES) == "/roll"
    assert destination(replace(export, output_mode=ExportPresetOutputMode.ABSOLUTE), FILES) == "/out"


def test_tiff_16_is_one_choice():
    export = with_format(ExportConfig(export_bit_depth=8), TIFF16)
    assert (export.export_fmt, export.export_bit_depth, format_choice(export)) == (ExportFormat.TIFF, 16, TIFF16)
    assert format_choice(replace(export, export_bit_depth=8)) == "TIFF"


def test_an_empty_long_edge_keeps_full_size_or_the_print_size():
    sized = with_long_edge(ExportConfig(), "3000")
    assert (sized.export_resolution_mode, sized.export_target_long_edge_px) == (ExportResolutionMode.TARGET_PX, 3000)
    assert with_long_edge(sized, "").export_resolution_mode == ExportResolutionMode.ORIGINAL
    printed = ExportConfig(export_resolution_mode=ExportResolutionMode.PRINT)
    assert with_long_edge(printed, " ") == printed


def test_find_needs_every_word_in_the_name_or_the_hint():
    commands = [
        Command("Toning", lambda: None, hint="Laboratory"),
        Command("Export…", lambda: None),
        Command("Tone", lambda: None, hint="Laboratory"),
    ]
    assert [c.name for c in matches(commands, "ton lab")] == ["Toning", "Tone"]
    assert [c.name for c in matches(commands, "")] == ["Toning", "Export…", "Tone"]
    assert matches(commands, "zzz") == []
