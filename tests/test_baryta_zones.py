"""Every NegPy card, group and Frame tab has exactly one Baryta zone, and the NegPy methods the layer replaces keep their signatures."""

import importlib
import inspect
import json
from collections import Counter
from pathlib import Path

from negpy.desktop.view.sidebar.baryta_zones import CARD_ZONES, FRAME_TAB_CARDS, GROUP_ZONES, REPLACED_METHODS, TAB_ZONES

SURFACE = json.loads(Path(__file__).with_name("negpy_surface.json").read_text(encoding="utf-8"))


def test_every_negpy_card_is_in_exactly_one_zone() -> None:
    placed = Counter(card for cards in CARD_ZONES.values() for card in cards)
    twice = sorted(card for card, n in placed.items() if n > 1)
    missing = sorted(set(SURFACE["cards"]) - set(placed))
    unknown = sorted(set(placed) - set(SURFACE["cards"]))
    assert not (twice or missing or unknown), (
        f"Give each card one zone in baryta_zones.CARD_ZONES. In two zones: {twice}; with no zone: {missing}; not a NegPy card: {unknown}"
    )


def test_every_group_and_frame_tab_has_a_zone() -> None:
    assert set(GROUP_ZONES) == set(SURFACE["groups"]), "Give each RightPanel group a zone in baryta_zones.GROUP_ZONES"
    assert set(TAB_ZONES) == set(SURFACE["frame_tabs"]), "Give each Frame tab a zone in baryta_zones.TAB_ZONES"
    assert set(FRAME_TAB_CARDS) <= set(TAB_ZONES) and set(FRAME_TAB_CARDS) <= set(CARD_ZONES)


def test_the_replaced_negpy_methods_keep_their_signatures() -> None:
    for path, params in REPLACED_METHODS.items():
        module, cls, name = path.rsplit(".", 2)
        method = getattr(getattr(importlib.import_module(module), cls), name, None)
        assert callable(method), f"{cls}.{name} is gone; find the Baryta module that replaces it"
        assert tuple(inspect.signature(method).parameters)[1:] == params, (
            f"{cls}.{name} changed its parameters; update its replacement in the Baryta layer"
        )
