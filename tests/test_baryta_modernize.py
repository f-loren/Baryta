from negpy.desktop.view.canvas.toolbar import _ADDED_IDS, DEFAULT_TOOLBAR_IDS, load_toolbar_items
from negpy.kernel.system.brand import BARYTA_DEFAULTS


class _Repo:
    def __init__(self, values):
        self.values = dict(values)

    def get_global_setting(self, key, default=None):
        return self.values.get(key, default)

    def save_global_setting(self, key, value):
        self.values[key] = value

    def save_global_settings(self, values):
        self.values.update(values)


def test_the_bar_under_the_photo_keeps_zoom_only():
    assert BARYTA_DEFAULTS["toolbar_items"] == ["zoom"]
    assert set(BARYTA_DEFAULTS["toolbar_items"]) <= set(DEFAULT_TOOLBAR_IDS)
    assert BARYTA_DEFAULTS["toolbar_added_items"] == sorted(_ADDED_IDS)


def test_load_toolbar_items_keeps_export_off_the_new_bar():
    repo = _Repo({k: BARYTA_DEFAULTS[k] for k in ("toolbar_items", "toolbar_added_items")})
    assert load_toolbar_items(repo) == ["zoom"]


def test_an_earlier_baryta_default_bar_takes_the_new_one():
    from negpy.kernel.system.brand import FORMER_DEFAULTS, seed_defaults

    repo = _Repo({"toolbar_items": list(FORMER_DEFAULTS["toolbar_items"][0])})
    seed_defaults(repo)
    assert repo.values["toolbar_items"] == ["zoom"]
    repo = _Repo({"toolbar_items": ["zoom", "tools"]})
    seed_defaults(repo)
    assert repo.values["toolbar_items"] == ["zoom", "tools"]


def test_every_icon_in_the_table_exists_in_phosphor():
    import json
    from pathlib import Path

    import qtawesome

    from negpy.desktop.view.styles.baryta_icons import PHOSPHOR

    charmap = json.loads((Path(qtawesome.__file__).parent / "fonts" / "phosphor-charmap-1.3.0.json").read_text())
    assert [name for name in PHOSPHOR.values() if name.removeprefix("ph.") not in charmap] == []


def test_importing_the_icon_table_leaves_the_theme_alone():
    import subprocess
    import sys

    code = "import sys, negpy.desktop.view.styles.baryta_icons; sys.exit('negpy.desktop.view.styles.theme' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
