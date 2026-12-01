"""NegPy's panel surface that Baryta's layer reshapes: groups, tabs, cards and each sidebar's controls.

A NegPy release that adds, renames or drops one of them fails here, so a person checks how Baryta
shows it before the release lands. Write the new surface with `uv run python tests/test_negpy_surface.py`.
"""

import json
import sys
from pathlib import Path

from PyQt6.QtWidgets import QAbstractButton, QWidget

from conftest import FakeController, FakeRepo

SNAPSHOT = Path(__file__).with_name("negpy_surface.json")


def _surface() -> dict:
    from negpy.desktop.view.sidebar.right_panel import RightPanel
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection
    from negpy.desktop.view.widgets.sliders import BaseSlider

    right = RightPanel(FakeController(FakeRepo()))
    cp = right.controls_panel
    surface = {
        "groups": list(right._group_keys),
        "frame_tabs": list(right._tab_keys),
        "cards": sorted(name for name, value in vars(cp).items() if isinstance(value, CollapsibleSection)),
    }
    for owner in (cp, right):
        for name, sidebar in sorted(vars(owner).items()):
            if name.endswith("_sidebar") and isinstance(sidebar, QWidget):
                surface[name] = sorted(a for a, v in vars(sidebar).items() if isinstance(v, (QAbstractButton, BaseSlider)))
    return surface


def test_negpy_panels_match_the_surface_baryta_was_built_on(qapp) -> None:
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    actual = _surface()
    changed = {
        key: {"gone": sorted(set(expected.get(key, [])) - set(value)), "new": sorted(set(value) - set(expected.get(key, [])))}
        for key, value in actual.items()
        if value != expected.get(key)
    }
    changed.update({key: {"gone": expected[key], "new": []} for key in expected.keys() - actual.keys()})
    assert not changed, (
        "NegPy changed a panel that Baryta reshapes. Check the change in the app (baryta_column.py, "
        f"baryta_layout.py, baryta_combined.py), then run `uv run python tests/test_negpy_surface.py`: {changed}"
    )


if __name__ == "__main__":
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    SNAPSHOT.write_text(json.dumps(_surface(), indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {SNAPSHOT}")
