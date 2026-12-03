"""Baryta's names over NegPy's: the strings and guides keep NegPy's text, so upstream merges stay clean."""

import json
import re
from pathlib import Path
from typing import NamedTuple

APP_NAME = "Baryta"
UPSTREAM_NAME = "NegPy"
UPSTREAM_REPO = "marcinz606/NegPy"
NAMES_CATALOG = "negpy/translations/baryta_names.json"
# Settings Baryta starts from where NegPy's differ: no tour over the first window, no question
# before a roll loads, and the Analysis card closed to its histogram strip.
BARYTA_DEFAULTS = {
    "tutorial_seen": True,
    "library_autoload_folders": True,
    "section_expanded_analysis": False,
    "section_expanded_analysis_roll": False,
    # The top bar names the open frame, so the line of frame info above the photo starts off.
    "canvas_info_level": 0,
    # The bar under the photo keeps Zoom: the strip moves between frames, and Tools and Print or
    # Peek are in the ⋯ menu. The added-items record keeps load_toolbar_items from putting them back.
    "toolbar_items": ["zoom"],
    "toolbar_added_items": ["average", "export", "tools"],
}
# A stored value equal to an earlier Baryta default was never the user's choice, so it takes the new one.
FORMER_DEFAULTS = {"toolbar_items": (["prev", "position", "next", "zoom", "tools", "source"],)}
# Languages that join a word to the next one (no spaces, or Korean particles), so a name has no word edge.
_JOINED = ("ja", "ko", "zh_CN")


def strip_lighter_to_the_right() -> None:
    """Brightness grows lighter to the right, so the Test Strip's columns do too. The strip reads
    the ladder at call time, so its renders, clicks and labels follow the reversed order."""
    from negpy.features.exposure import analysis

    setattr(analysis, "STRIP_DENSITIES", tuple(sorted(analysis.STRIP_DENSITIES, reverse=True)))


class _Name(NamedTuple):
    in_source: re.Pattern
    plain: str
    local: list[tuple[re.Pattern, str]]
    local_plain: str


_names: list[_Name] = []


def _word(term: str, edges: bool = True) -> re.Pattern:
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)" if edges else re.escape(term))


def seed_defaults(repo) -> None:
    """Save BARYTA_DEFAULTS that the user has not set, so Preferences shows them and they can change."""
    for key, value in BARYTA_DEFAULTS.items():
        stored = repo.get_global_setting(key)
        if stored is None or stored in FORMER_DEFAULTS.get(key, ()):
            repo.save_global_setting(key, value)


def use_plain_names(language: str) -> None:
    """Show Baryta's plain control names in place of NegPy's darkroom names. Off until the app starts,
    so NegPy's own tests read NegPy's names."""
    from negpy.kernel.system.paths import get_resource_path

    def read(path: str) -> dict:
        return json.loads(Path(get_resource_path(path)).read_text(encoding="utf-8"))

    table = read(NAMES_CATALOG)
    local = table.get(language, {}) if language != "en" else {}
    catalog = read(f"negpy/translations/{language}.json") if local else {}
    edges = language not in _JOINED
    _names.clear()
    for term, plain in sorted(table["en"].items(), key=lambda item: len(item[0]), reverse=True):
        # A plain name, or {phrase: plain phrase} where an article changes with it ("la Filtratura").
        forms = local.get(term, {})
        forms = {catalog[term]: forms} if isinstance(forms, str) and term in catalog else forms if isinstance(forms, dict) else {}
        ordered = sorted(forms.items(), key=lambda item: len(item[0]), reverse=True)
        _names.append(_Name(_word(term), plain, [(_word(a, edges), b) for a, b in ordered], forms.get(catalog.get(term, ""), "")))


def stop_plain_names() -> None:
    _names.clear()


def brand(text: str, source: str | None = None) -> str:
    """The app's name in place of the upstream one, in display text only (never in values, paths or keys).
    source is the English text that text translates: a name changes only where the source holds it, since
    one translated word can stand for two English names (Finish and Finishing)."""
    translated = source is not None and text != source
    text = text.replace(UPSTREAM_NAME, APP_NAME)
    source = text if source is None else source
    for name in _names:
        if name.in_source.search(source):
            for pattern, plain in name.local:
                text = pattern.sub(plain, text)
            # A translation can keep the English name (Lab, CLAHE).
            text = name.in_source.sub(name.local_plain if translated and name.local_plain else name.plain, text)
    return text
