"""Baryta's look on the NegPy widgets it keeps: the photo, the Laboratory's cards and the rare dialogs.

NegPy reads THEME into stylesheets and constants when a view module imports, so ``use`` runs first.
"""

from PyQt6.QtGui import QColor

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.view.styles.theme import THEME

APPEARANCE_SETTING = "ui_appearance"
APPEARANCES = ("night", "day")

# Baryta's type and spacing on NegPy's scale: nothing under 13 px, controls 36 px tall.
SIZES = {
    "font_size_micro": tk.FONT_CAPTION,
    "font_size_small": tk.FONT_CAPTION,
    "font_size_base": tk.FONT_BASE,
    "font_size_header": tk.FONT_GROUP,
    "font_size_title": tk.FONT_GROUP,
    "space_sm": 6,
    "space_md": 9,
    "space_lg": tk.SPACE_M,
    "space_xl": 14,
    "radius_md": tk.RADIUS_CELL,
    "radius_lg": tk.RADIUS_FIELD,
}


def _over(top: QColor, base: QColor) -> str:
    """*top* laid over the opaque *base*, as an opaque hex color."""
    a = top.alphaF()
    mix = QColor.fromRgbF(*(a * t + (1 - a) * b for t, b in zip(top.getRgbF()[:3], base.getRgbF()[:3])))
    return mix.name()


def colors(t: tk.Tokens) -> dict[str, str]:
    """NegPy's color tokens from the kit's: opaque, since NegPy paints them on plain widgets."""
    ground = QColor(t.sheet)
    ground.setAlphaF(1.0)
    on = lambda c: _over(c, ground)  # noqa: E731
    muted = QColor(t.ink3)
    muted.setAlphaF(0.5)
    return {
        "bg_dark": ground.name(),
        "bg_panel": ground.name(),
        "bg_input": on(t.field),
        "bg_card": on(t.line),
        "bg_header": on(t.ctl),
        "bg_selected": t.sel.name(),
        "bg_hover": on(t.ctlh),
        "bg_menu_selected": on(t.ctlh),
        "bg_checked": t.sel.name(),
        "bg_checked_hover": _over(t.ctl, t.sel),
        "border_checked": t.ink3.name(),
        "border_checked_hover": t.ink.name(),
        "bg_primary": t.accent.name(),
        "bg_primary_hover": t.accenth.name(),
        "text_on_accent": t.on_accent.name(),
        "mark_edited": t.accent.name(),
        "progress_fill": t.accent.name(),
        "bg_accent_muted": on(t.ctl),
        "border_input": on(t.line),
        "border_primary": t.track.name(),
        "border_color": t.track.name(),
        "border_hover": t.sel.name(),
        "border_focus": t.ring.name(),
        "border_indicator": t.track.name(),
        "slider_disabled": on(muted),
        "text_primary": t.ink.name(),
        "text_secondary": t.ink2.name(),
        "text_hint": t.ink3.name(),
        "text_muted": on(muted),
        "text_unit": t.ink3.name(),
        "surface_overlay": tk.css(t.sheet),
        "surface_overlay_hover": tk.css(t.sel),
        "surface_reveal_flash": tk.css(QColor(t.accent.red(), t.accent.green(), t.accent.blue(), 80)),
        "header_veil": tk.css(t.ctl),
        "header_veil_hover": tk.css(t.ctlh),
    }


def use(repo) -> str:
    """Set the saved appearance on the kit and on NegPy's THEME, and Phosphor on NegPy's icons."""
    from negpy.desktop.baryta.icons import use_phosphor_icons

    appearance = str(repo.get_global_setting(APPEARANCE_SETTING, "night") or "night")
    tk.use(appearance)
    for key, value in {**colors(tk.T), **SIZES}.items():
        # THEME is frozen against stray edits; this is the one change, before any view reads it.
        object.__setattr__(THEME, key, value)
    use_phosphor_icons()
    return appearance
