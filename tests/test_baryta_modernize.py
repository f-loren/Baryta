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


def test_the_new_bar_is_the_stock_bar_without_export():
    assert BARYTA_DEFAULTS["toolbar_items"] == [i for i in DEFAULT_TOOLBAR_IDS if i != "export"]
    assert BARYTA_DEFAULTS["toolbar_added_items"] == sorted(_ADDED_IDS)


def test_load_toolbar_items_keeps_export_off_the_new_bar():
    repo = _Repo({k: BARYTA_DEFAULTS[k] for k in ("toolbar_items", "toolbar_added_items")})
    assert "export" not in load_toolbar_items(repo)
