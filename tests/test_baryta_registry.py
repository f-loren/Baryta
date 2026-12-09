"""Every engine setting and every controller or session action has a place in Baryta's interface.

``tests/baryta_registry.json`` names that place for each one: a place Baryta draws, or ``laboratory``,
where NegPy's own cards and dialogs reach it. A NegPy release that adds a setting or an action fails
here until someone decides where it shows. Run ``uv run python tests/test_baryta_registry.py`` to
add the new ones as ``laboratory`` and drop the gone ones.
"""

import inspect
import json
from dataclasses import fields, is_dataclass
from pathlib import Path

from negpy.desktop.controller import AppController
from negpy.desktop.session import DesktopSessionManager
from negpy.domain.models import WorkspaceConfig

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = Path(__file__).with_name("baryta_registry.json")
PACKAGE = ROOT / "negpy" / "desktop" / "baryta"
LAB = "laboratory"
PLACES = {"import", "contact_sheet", "export", "menu", "window", LAB}
FIX = "Show it in a Baryta place or mark it laboratory in tests/baryta_registry.json; `uv run python tests/test_baryta_registry.py` adds new ones as laboratory."


def current_values() -> set[str]:
    config = WorkspaceConfig()
    return {f"{s.name}.{f.name}" for s in fields(config) if is_dataclass(section := getattr(config, s.name)) for f in fields(section)}


def current_actions() -> set[str]:
    out = set()
    for cls, prefix in ((AppController, "controller"), (DesktopSessionManager, "session")):
        out |= {f"{prefix}.{name}" for name, v in vars(cls).items() if not name.startswith("_") and inspect.isfunction(v)}
    return out


def load() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def _check(kind: str, current: set[str]) -> None:
    listed = load()[kind]
    new, gone = sorted(current - listed.keys()), sorted(listed.keys() - current)
    assert not new, f"NegPy {kind} with no place in Baryta: {new}. {FIX}"
    assert not gone, f"tests/baryta_registry.json lists {kind} NegPy no longer has: {gone}. Run the file to drop them."
    assert set(listed.values()) <= PLACES, set(listed.values()) - PLACES


def test_every_setting_has_a_place():
    _check("values", current_values())


def test_every_action_has_a_place():
    _check("actions", current_actions())


def test_a_place_baryta_draws_uses_what_it_claims():
    source = "\n".join(p.read_text(encoding="utf-8") for p in PACKAGE.glob("*.py"))
    for kind in ("values", "actions"):
        for key, place in load()[kind].items():
            if place != LAB:
                assert key.rsplit(".", 1)[1] in source, f"{key} is marked {place} but negpy/desktop/baryta never names it"


def main() -> None:
    old = load() if REGISTRY.exists() else {"values": {}, "actions": {}}
    data = {
        kind: {key: old[kind].get(key, LAB) for key in sorted(current)}
        for kind, current in (("values", current_values()), ("actions", current_actions()))
    }
    REGISTRY.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"{REGISTRY.name}: {len(data['values'])} settings, {len(data['actions'])} actions")


if __name__ == "__main__":
    main()
