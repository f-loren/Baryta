"""Baryta's grouping of the per-frame cards into Frame tabs, and its order inside them.

The cards stay NegPy's own; baryta_zones.CARD_ZONES says which tab holds which card, so an upstream
merge touches one place. A tab key keeps its upstream name where the tab keeps its job, because shortcuts
and the saved tab resolve by key. arrange_cards moves controls only inside their own card, so each
card's Reset, edited marks and roll values still cover what it shows.
"""

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLayout, QPushButton, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import icon_text, labeled_action, section_subheader, tool_toggle_qss
from negpy.desktop.view.sidebar.baryta_zones import CARD_ZONES, FRAME_TAB_CARDS
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.fold import Fold
from negpy.kernel.system.i18n import tr


def frame_tabs() -> list[tuple[str, str, list[str]]]:
    """(key, title, card section attributes on ControlsPanel), in tab order."""
    titles = {"geometry": tr("Geometry"), "tone": tr("Tone"), "color": tr("Color"), "finish": tr("Finish"), "retouch": tr("Retouch")}
    return [(key, titles[key], list(CARD_ZONES[key])) for key in FRAME_TAB_CARDS]


# A one-card tab has no header; Tone keeps one for Pick Better.
HEADED_TABS = ("tone",)
# The Roll tab's cards set once per scanning rig, under one sub-header at the bottom.
RIG_CARDS = CARD_ZONES["rig"]


def add_rig_cards(panel, layout) -> None:
    """Add the sub-header and RIG_CARDS to the Roll tab; the sub-header shows while one card does."""
    panel.rig_header = section_subheader(tr("Scanner Setup"))
    layout.addWidget(panel.rig_header)
    for attr in RIG_CARDS:
        layout.addWidget(getattr(panel, attr))
    panel.modified_synced.connect(lambda: _sync_rig_header(panel))
    _sync_rig_header(panel)


def _sync_rig_header(panel) -> None:
    panel.rig_header.setVisible(any(not getattr(panel, a).isHidden() for a in RIG_CARDS))


def frame_actions(panel) -> QWidget:
    """Apply to Roll over the Frame tabs: every Frame card in one Apply to Frames picker."""
    cards = tuple(attr.removesuffix("_section") for _key, _title, attrs in frame_tabs() for attr in attrs)
    panel.apply_roll_btn = labeled_action(
        "fa5s.clone", tr("Apply to Roll…"), tr("Copy this frame's settings to the selected frames or the whole roll")
    )
    panel.apply_roll_btn.clicked.connect(lambda: panel._apply_tab(cards))
    row_widget = QWidget()
    row = QHBoxLayout(row_widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(THEME.space_sm)
    row.addWidget(panel.apply_roll_btn, 1)
    return row_widget


def arrange_cards(panel) -> None:
    _arrange_tone(panel.tone_sidebar)
    _arrange_paper(panel.paper_sidebar, panel.controller.session.repo)
    _quiet_lab(panel.lab_sidebar)
    _arrange_retouch(panel.retouch_sidebar)
    _name_strips(panel)
    _join_tone_row(panel.tone_sidebar)
    from negpy.desktop.view.sidebar.baryta_combined import combine_cards, is_combined  # imports this module

    if is_combined(panel.controller.session.repo):
        combine_cards(panel)


def _name_strips(panel) -> None:
    """Each card's proof strip leads it as a named button, so the first gesture is a choice by eye."""
    tone, color, paper = panel.tone_sidebar, panel.color_sidebar, panel.paper_sidebar
    for btn, label, layout in (
        (tone.test_strip_btn, tr("Test Strip"), tone.layout),
        (color.ring_btn, tr("Ring-around"), QWidget.layout(color.color_block)),
        (paper.paper_strip_btn, tr("Paper Test Strip"), paper.layout),
    ):
        btn.setText(icon_text(label))
        btn.setStyleSheet(tool_toggle_qss())
        btn.setMinimumWidth(0)
        btn.setMaximumWidth(16777215)
        _take(btn)
        layout.insertWidget(0, btn)


def _join_tone_row(tone) -> None:
    """Test Strip grows along the row it shares with Auto."""
    row = next(
        item.layout()
        for item in map(tone.layout.itemAt, range(tone.layout.count()))
        if item.layout() and item.layout().indexOf(tone.auto_btn) >= 0
    )
    for i in reversed(range(row.count())):
        if row.itemAt(i).spacerItem() is not None:
            row.takeAt(i)
    _take(tone.test_strip_btn)
    row.insertWidget(0, tone.test_strip_btn, 1)


def _arrange_tone(tone) -> None:
    """Shadows and Highlights in view under Contrast; the channel choice and the split grades join
    Printing Aids behind one fold."""
    layout = tone.layout
    _drop_fold(_fold(tone, "tone_density"))
    at = layout.indexOf(tone.split_grade_fold)
    for offset, slider in enumerate((tone.shadow_density_slider, tone.highlight_density_slider), start=1):
        _take(slider)
        layout.insertWidget(at + offset, slider)
    _drop_fold(tone.split_grade_fold)
    aids = tone.aids_fold.content.layout()
    for slider in (tone.shadow_grade_slider, tone.highlight_grade_slider):
        _take(slider)
        aids.addWidget(slider)
    _take(tone.ch_btn)
    tone.darkroom_fold = _lead_fold(layout, tone.aids_fold, tone.ch_btn)
    # Brightness, Shadows and Highlights grow lighter to the right, as Contrast grows stronger: the
    # values keep NegPy's density, where a higher number prints darker.
    for slider in (tone.density_slider, tone.shadow_density_slider, tone.highlight_density_slider):
        slider.slider.setInvertedAppearance(True)
        slider.slider.setInvertedControls(True)
        slider.set_default(slider.default_value())
    # Contrast reads as a plain number: the ISO-R unit means nothing outside a darkroom.
    for slider in (tone.grade_slider, tone.grade_trim_slider, tone.shadow_grade_slider, tone.highlight_grade_slider):
        slider.spin.setSuffix("")
    auto = tone.auto_btn
    auto.setText(f" {tr('Auto')}")
    auto.setStyleSheet(tool_toggle_qss(icon_only=False))
    auto.setMinimumWidth(0)
    auto.setMaximumWidth(16777215)


def _arrange_paper(paper, repo) -> None:
    """Print Look shows the print stock and Dye Separation; the channel choice and the paper's ends
    join Curve Shape, which starts closed."""
    curve = _fold(paper, "paper_curve_shape")
    row = QHBoxLayout()
    for widget in (paper.ch_btn, paper.paper_black_btn, paper.paper_dmin_btn):
        _take(widget)
        row.addWidget(widget, 1 if widget is paper.ch_btn else 0)
    _drop_empty_rows(paper.layout)
    curve.content.layout().insertLayout(0, row)
    _reset_channel_on_close(curve, paper.ch_btn)
    if repo.get_global_setting(f"fold_{curve.key}") is None:
        curve.set_open(False)


def _arrange_retouch(retouch) -> None:
    """Set Source and Match Tone get a row under Clone, wide enough for their names. Undo and Clear
    show only while there is a heal or a clone stroke to remove."""
    layout = retouch.layout
    at = next(i for i in range(layout.count()) if (row := layout.itemAt(i).layout()) and row.indexOf(retouch.clone_btn) >= 0)
    row = QHBoxLayout()
    for btn in (retouch.clone_source_btn, retouch.clone_match_btn):
        _take(btn)
        row.addWidget(btn, 1)
    layout.insertLayout(at + 1, row)
    for btn in (retouch.undo_btn, retouch.clear_btn, retouch.clone_undo_btn, retouch.clone_clear_btn):
        _show_while_enabled(btn)


def _show_while_enabled(btn: QPushButton) -> None:
    def set_enabled(on: bool) -> None:
        QPushButton.setEnabled(btn, on)
        btn.setVisible(on)

    btn.setEnabled = set_enabled
    set_enabled(btn.isEnabled())


def _quiet_lab(lab) -> None:
    """The card is Detail, so its COLOR and DETAIL sub-headers repeat what the title says."""
    detail = next(label for label in lab.findChildren(QLabel) if label.text() == tr("DETAIL"))
    for header in (lab.color_header, detail):
        keep_hidden(header)


def keep_hidden(widget: QWidget) -> None:
    """Hide a NegPy widget for good: its owner's refresh calls setVisible(True) again."""
    widget.hide()
    widget.setVisible = lambda _visible: None


def _fold(sidebar, key: str) -> Fold:
    return next(fold for fold in sidebar.findChildren(Fold) if fold.key == key)


def _take(widget: QWidget) -> None:
    """Take widget out of whatever layout holds it, nested rows included."""

    def walk(layout: QLayout) -> bool:
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item.widget() is widget:
                layout.takeAt(i)
                return True
            if item.layout() is not None and walk(item.layout()):
                return True
        return False

    parent = widget.parentWidget()
    while parent is not None and not (QWidget.layout(parent) and walk(QWidget.layout(parent))):
        parent = parent.parentWidget()


def _drop_empty_rows(layout: QLayout) -> None:
    for i in reversed(range(layout.count())):
        row = layout.itemAt(i).layout()
        if row is not None and not any(row.itemAt(j).widget() for j in range(row.count())):
            layout.takeAt(i)


def _drop_fold(fold: Fold) -> None:
    """Retire a rail fold whose members moved out: its chevrons leave their rows and give the
    label its gutter back. The fold stays in its layout, hidden: a widget a layout lets go of is
    Python's to delete, and NegPy still holds this one."""
    for button in fold.buttons:
        anchor = button.parentWidget()
        _take(button)
        button.setParent(None)
        if anchor is not None:
            anchor.setProperty("fold_gutter", None)
    fold.buttons.clear()
    fold.content.removeEventFilter(fold)
    fold.hide()


def _lead_fold(layout: QLayout, fold: Fold, lead: QWidget) -> Fold:
    """fold again with lead above its content. NegPy hides the old content by mode (a slide), so the
    new fold shows while either part does."""
    body = QWidget()
    body.setObjectName("collapsible_content_body")
    col = QVBoxLayout(body)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(THEME.space_xs)
    col.addWidget(lead)
    old = fold.content
    fold.content.removeEventFilter(fold)
    fold.button.toggled.disconnect(fold.set_open)
    fold.buttons.clear()
    fold.layout().removeWidget(old)
    col.addWidget(old)
    fold.hide()
    merged = Fold(fold.key, body, fold.button, default_open=fold._default_open)
    merged.set_open(fold.is_open())
    if fold._repo is not None:
        merged.bind(fold._repo)
    layout.insertWidget(layout.indexOf(fold), merged)
    _ShowWithParts(body, (lead, old))
    _reset_channel_on_close(merged, lead)
    return merged


class _ShowWithParts(QObject):
    """Shows body while any of parts shows, so an empty fold hides its chevron."""

    def __init__(self, body: QWidget, parts: tuple[QWidget, ...]) -> None:
        super().__init__(body)
        self._body, self._parts = body, parts
        for part in parts:
            part.installEventFilter(self)
        self._sync()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        # The garbage collector can clear this wrapper while Qt still sends it teardown events.
        if not self.__dict__:
            return False
        if event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self._sync()
        return False

    def _sync(self) -> None:
        self._body.setVisible(any(not part.isHidden() for part in self._parts))


def _reset_channel_on_close(fold: Fold, chooser) -> None:
    """A closed fold hides the channel choice, so the sliders in view go back to all channels."""
    for button in fold.buttons:
        button.toggled.connect(lambda open_: open_ or chooser.setCurrentIndex(0))
