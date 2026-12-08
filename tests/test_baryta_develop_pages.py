from types import SimpleNamespace
from unittest.mock import MagicMock

from conftest import FakeController, FakeRepo
from negpy.desktop.session import ToolMode


def _develop():
    from negpy.desktop.view.sidebar import baryta_develop as dev
    from negpy.desktop.view.sidebar.baryta_column import apply_column_layout
    from negpy.desktop.view.sidebar.right_panel import RightPanel

    right = RightPanel(FakeController(FakeRepo()))
    apply_column_layout(right, tools_on_rail=True)
    window = SimpleNamespace(right_panel=right, toolbar=MagicMock())
    dev._fix_top_and_bottom(right)
    for key, step in dev._steps(right.controls_panel).items():
        dev._dress_step(right, key, step)
    tone = right.controls_panel.tone_sidebar
    fold = dev._page_fold(tone.darkroom_fold, tone.layout, "caption")
    right.develop_tools = dev._ToolPages(window)
    return right, fold


def test_develop_walks_tone_color_and_finish_and_dust_is_a_rail_tool(qapp) -> None:
    right, _fold = _develop()
    assert right.develop_steps._steps == ("tone", "color", "finish")
    from negpy.desktop.view.widgets.panel_tab import PanelTab

    assert len([tab for tab in right.switcher.findChildren(PanelTab) if not tab.isHidden()]) == 3


def test_a_step_page_leads_with_its_title_and_hides_its_card_header(qapp) -> None:
    from PyQt6.QtWidgets import QLabel

    right, _fold = _develop()
    cp = right.controls_panel
    for key, card in (("tone", cp.tone_section), ("color", cp.color_section), ("finish", cp.paper_section)):
        page = right.stack.widget(right._tab_keys.index(key))
        titles = [label for label in page.findChildren(QLabel) if label.objectName() == "baryta_step_title"]
        assert len(titles) == 1
        assert card.toggle_button.isHidden() or card.toggle_button.parentWidget().isHidden()
    assert cp.tone_sidebar.auto_btn.parentWidget() is not cp.tone_sidebar


def test_more_adjustments_counts_the_edited_controls_behind_it(qapp) -> None:
    from negpy.desktop.view.styles.templates import EditedDot

    _right, fold = _develop()
    dots = fold._fold.content.findChildren(EditedDot)
    assert dots
    for dot in dots:
        dot.hide()
    assert fold.edited() == 0
    dots[0].show()
    assert fold.edited() == 1


def test_an_armed_rail_tool_takes_the_column_until_done(qapp) -> None:
    right, _fold = _develop()
    pages = right.develop_tools
    state = right.controller.state
    right.show_tab_by_key("color")
    state.active_tool = ToolMode.CLONE
    pages.sync()
    assert pages.tool == "clone"
    assert right._tab_keys[right._active_index] == "retouch"
    assert pages._clone_part.isVisibleTo(right) and not pages._dust_part.isVisibleTo(right)
    assert right.steps_holder.isHidden() and right.develop_steps.isHidden() and not pages.footer.isHidden()
    state.active_tool = ToolMode.NONE
    pages.sync()
    assert pages.tool is None
    assert right._tab_keys[right._active_index] == "color"
    assert pages.footer.isHidden() and not right.develop_steps.isHidden()


def test_a_card_header_names_each_button_under_a_larger_icon(qapp) -> None:
    from negpy.desktop.view.sidebar import baryta_develop as dev
    from negpy.desktop.view.styles.templates import LABELED_BUTTON_HEIGHT, LABELED_HEADER_HEIGHT, LABELED_ICON_SIZE
    from negpy.desktop.view.widgets.collapsible import CollapsibleSection

    card = CollapsibleSection("Card", info=True)
    toggle = card.add_header_toggle("fa5s.adjust", "Overlay Mode: show it on the photo")
    dev._labeled_header(card, {toggle: "Overlay"})
    assert card.toggle_button.height() == LABELED_HEADER_HEIGHT
    assert card.info_btn.accessibleName() == "Guide" and toggle.accessibleName() == "Overlay"
    assert toggle.height() == LABELED_BUTTON_HEIGHT and toggle.iconSize().width() == LABELED_ICON_SIZE
    later = card.add_header_button("fa5s.undo", "Later: built on first use")
    assert later.accessibleName() == "Later"
    card.set_scope_buttons(True, "frame")
    assert card.frame_btn.accessibleName() == "Frame" and card.roll_btn.accessibleName() == "Roll"
    toggle.grab()
