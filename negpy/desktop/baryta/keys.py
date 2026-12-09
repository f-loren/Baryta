"""Baryta's keys come from NegPy's shortcut REGISTRY, so Preferences > Customize Shortcuts changes them.

Select All, Enter and the arrows inside a control stay the platform's keys.
"""

from PyQt6.QtCore import QKeyCombination, Qt
from PyQt6.QtGui import QKeyEvent, QKeySequence

from negpy.desktop.view.shortcut_registry import display_key, key_for

# Keep and Reject take P and X, the keys photographers know; the NegPy actions on those keys go unbound.
BARYTA_BINDINGS = {"toggle_keep": "P", "toggle_reject": "X"}
SEEDED_SETTING = "baryta_bindings_seeded"
BINDINGS_SETTING = "shortcut_bindings"


def seed(repo) -> None:
    """Save Baryta's bindings once, under any the user chose: the shortcut editor then shows them."""
    if repo.get_global_setting(SEEDED_SETTING):
        return
    saved = repo.get_global_setting(BINDINGS_SETTING, {}) or {}
    repo.save_global_setting(BINDINGS_SETTING, {**BARYTA_BINDINGS, **(saved if isinstance(saved, dict) else {})})
    repo.save_global_setting(SEEDED_SETTING, True)


def pressed(event: QKeyEvent, action: str) -> bool:
    """True when *event* is the key bound to *action*. The arrows carry the keypad flag on macOS."""
    key = key_for(action)
    if not key:
        return False
    modifiers = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
    return QKeySequence(QKeyCombination(modifiers, Qt.Key(event.key()))).matches(QKeySequence(key)) == QKeySequence.SequenceMatch.ExactMatch


def shown(action: str) -> str:
    """The key of *action* as the platform writes it, for a button or a line of help."""
    return display_key(key_for(action))
