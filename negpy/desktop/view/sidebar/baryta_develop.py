"""Develop as Baryta draws it, over NegPy's cards.

The panel keeps the roll line, the histogram and the steps fixed at the top, one step's page in the
scrolling middle and the step's buttons fixed at the bottom. A page leads with its title, a line that
says what to do and the step's proof strip, then the controls in view and one More Adjustments fold.
A tool armed from the rail beside the photo takes the panel for its own page, which Done closes.
The controls stay NegPy's own, with their bindings, edited marks and resyncs; this module only moves
them. Preferences > Show Laboratory keeps NegPy's cards as they are.
"""

from dataclasses import dataclass

import qtawesome as qta
from PyQt6.QtCore import QEvent, QObject, QPointF, QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QAction, QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QTextDocumentFragment
from PyQt6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QMenu, QVBoxLayout, QWidget

from negpy.desktop.session import ToolMode
from negpy.desktop.view.sidebar.baryta_column import STRIP_HEIGHT, _StripPlacer
from negpy.desktop.view.sidebar.baryta_layout import _drop_empty_rows, _take
from negpy.desktop.view.styles.fonts import ui_font_family
from negpy.desktop.view.styles.templates import (
    BAR_BUTTON_HEIGHT,
    LABELED_BUTTON_HEIGHT,
    LABELED_HEADER_HEIGHT,
    LABELED_ICON_SIZE,
    EditedDot,
    header_button,
    labeled_action,
)
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.collapsible import CollapsibleSection
from negpy.desktop.view.widgets.fold import Fold, FoldButton
from negpy.desktop.view.widgets.tab_header import TabHeader
from negpy.kernel.system.i18n import tr

SHOW_LAB_SETTING = "baryta_show_lab"
# The Analysis chart's least height in an open card, so a saved split never squeezes it flat.
ANALYSIS_CHART_MIN_HEIGHT = 120

# The rail's tools: the canvas tools each one arms.
TOOL_MODES = {
    "dust": frozenset({ToolMode.DUST_PICK, ToolMode.SCRATCH_PICK, ToolMode.SCRATCH_LINE}),
    "clone": frozenset({ToolMode.CLONE}),
    "dodge": frozenset({ToolMode.LOCAL_DRAW, ToolMode.LOCAL_OVAL, ToolMode.LOCAL_GRADIENT}),
}
# The Frame tab that holds each rail tool's card.
TOOL_TABS = {"crop": "geometry", "dust": "retouch", "clone": "retouch", "dodge": "retouch"}


def develop_on(repo) -> bool:
    return not repo.get_global_setting(SHOW_LAB_SETTING, False)


def tool_names() -> dict:
    """A tool's name on the rail; its page's title is page_titles()."""
    return {"crop": tr("Crop"), "dust": tr("Dust"), "clone": tr("Clone"), "dodge": tr("Dodge")}


def page_titles() -> dict:
    return {**tool_names(), "dodge": tr("Dodge and Burn")}


@dataclass
class _Step:
    title: str
    lead: str
    card: str  # the card the page title stands in for, so its header hides
    strip: QAbstractButton | None
    action: QAbstractButton | None


def _steps(cp) -> dict:
    tone, color, paper = cp.tone_sidebar, cp.color_sidebar, cp.paper_sidebar
    return {
        "tone": _Step(tr("Tone"), tr("How light? Open the Test Strip, then refine."), "tone_section", tone.test_strip_btn, tone.auto_btn),
        "color": _Step(tr("Color"), tr("Which color? Open the Ring-around, then refine."), "color_section", color.ring_btn, None),
        "finish": _Step(
            tr("Finish"), tr("Which paper? Open the Paper Test Strip, then refine."), "paper_section", paper.paper_strip_btn, None
        ),
    }


def apply_develop(window) -> None:
    right = window.right_panel
    cp = right.controls_panel
    _fix_top_and_bottom(right)
    for key, step in _steps(cp).items():
        _dress_step(right, key, step)
    _page_fold(cp.tone_sidebar.darkroom_fold, cp.tone_sidebar.layout, tr("Color layers, split grades and printing aids"))
    _finish_fold(right)
    right.develop_tools = _ToolPages(window)
    names = {
        right.clipping_btn: tr("Clipping"),
        right.zone_highlight_btn: tr("Zones"),
        right.analysis_overlay_btn: tr("On Photo"),
    }
    for card in right.findChildren(CollapsibleSection):
        _labeled_header(card, names)
    _histogram_over_zones(right)
    _analysis_pane(right)
    _hint_only_pill(window)
    window.menuWidget().crop_btn.hide()


def _hint_only_pill(window) -> None:
    """The pill over the photo keeps the tool's hint: its settings, Undo and Done are in the panel."""
    toolbar = window.toolbar
    for widget in (toolbar.tool_name, toolbar.btn_tool_undo, toolbar.btn_tool_redo, toolbar.btn_tool_done):
        widget.hide()
        widget.setVisible = lambda _visible: None
    layout = toolbar._tool_layout
    for i in range(layout.count()):
        item = layout.itemAt(i).widget()
        if item is not None and item.objectName() == "toolbar_separator":
            item.hide()
    native = toolbar._swap_tool_slider
    toolbar._swap_tool_slider = lambda _path: native("")


def _tab_page(right, key: str) -> QWidget:
    return right.stack.widget(right._tab_keys.index(key))


def _fix_top_and_bottom(right) -> None:
    """The roll line over Analysis and the steps under it stay in view; the column scrolls the page."""
    setup = right.setup_summary.parentWidget()
    right.layout().insertWidget(right.layout().count() - 1, setup)
    setup.layout().setContentsMargins(THEME.space_xl, THEME.space_lg, THEME.space_xl, THEME.space_sm)
    page_layout = right.develop_scroll.parentWidget().layout()
    switcher = right.switcher
    switcher.parentWidget().layout().removeWidget(switcher)
    holder = QWidget()
    row = QVBoxLayout(holder)
    row.setContentsMargins(THEME.space_xl, THEME.space_sm, THEME.space_xl, THEME.space_sm)
    row.addWidget(switcher)
    page_layout.insertWidget(page_layout.indexOf(right.develop_scroll), holder)
    right.steps_holder = holder
    for button in right.develop_steps.findChildren(QAbstractButton):
        if button is not right.develop_steps.next_btn:
            button.setObjectName("baryta_quiet")
    native = right._switch_group

    def switch_group(index: int) -> None:
        native(index)
        setup.setVisible(right._group_keys[index] in ("frame", "roll") and not getattr(right, "tool_open", False))

    right._switch_group = switch_group
    switch_group(right._active_group)
    # The Roll sheet takes the place of the steps, as it does of their pages.
    right.roll_sheet.changed.connect(lambda on: holder.setVisible(not on))


def _head(title: str) -> tuple[QWidget, QLabel, QHBoxLayout]:
    """A page's title row: the title, then its icons."""
    head = QWidget()
    row = QHBoxLayout(head)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(THEME.space_sm)
    label = QLabel(title)
    label.setObjectName("baryta_step_title")
    row.addWidget(label, 1)
    return head, label, row


def _dress_step(right, key: str, step: _Step) -> None:
    cp = right.controls_panel
    page = _tab_page(right, key)
    card: CollapsibleSection = getattr(cp, step.card)
    head, _title, row = _head(step.title)
    headers = [h for h in page.findChildren(TabHeader) if h.parentWidget() is page]
    _move_header_actions(row, card, headers)
    if step.action is not None:
        _take(step.action)
        row.addWidget(step.action)
    top = QWidget()
    col = QVBoxLayout(top)
    col.setContentsMargins(THEME.space_xl, THEME.space_md, THEME.space_xl, 0)
    col.setSpacing(THEME.space_sm)
    col.addWidget(head)
    lead = QLabel(step.lead)
    lead.setObjectName("baryta_step_lead")
    lead.setWordWrap(True)
    col.addWidget(lead)
    if step.strip is not None:
        _take(step.strip)
        col.addWidget(step.strip)
    refine = QLabel(tr("Refine"))
    refine.setObjectName("baryta_group_title")
    col.addWidget(refine)
    QWidget.layout(page).insertWidget(0, top)
    for layout in _sub_layouts(card):
        _drop_empty_rows(layout)
    _headless(card)


def _headless(card: CollapsibleSection) -> None:
    """Open the card and hide its header row, wrapper included: the page's title row stands in for it."""
    card.set_expanded(True)
    header = card.toggle_button
    (header.parentWidget() if header.parentWidget() is not card else header).hide()


def _sub_layouts(card: CollapsibleSection) -> list:
    """The layouts of the panels nested in a card's body, where a moved strip can leave an empty row."""
    return [QWidget.layout(w) for w in card.content_area.findChildren(QWidget, "collapsible_content_body") if QWidget.layout(w) is not None]


def _move_header_actions(row: QHBoxLayout, card: CollapsibleSection, headers: list) -> None:
    """The card's guide stays an icon; its other header buttons and the tab header's join one menu."""
    info = getattr(card, "info_btn", None)
    buttons = [b for b in card.toggle_button.findChildren(QAbstractButton) if b is not info]
    for header in headers:
        buttons += header.toggle_button.findChildren(QAbstractButton)
        header.hide()
        header.setVisible = lambda _visible: None
    more = header_button(qta.icon("fa5s.ellipsis-h", color=THEME.text_secondary), tr("More actions for this step"))
    more.setAccessibleName(tr("More actions"))
    menu = _ActionsMenu(more, [b for b in buttons if b.parentWidget() is not None])
    more.clicked.connect(menu.popup_under)
    if info is not None:
        _take(info)
        _label_button(info, tr("Guide"))
        row.addWidget(info)
    _label_button(more, tr("More"))
    row.addWidget(more)


def _labeled_header(card: CollapsibleSection, names: dict) -> None:
    """A card header's buttons show a larger icon with a short name under it; the header grows to fit."""
    header, row = card.toggle_button, card._header_row
    holder = header.parentWidget()
    if header.isHidden() or (holder is not card and holder.isHidden()):
        return
    for widget in (header, holder) if holder is not card else (header,):
        widget.setFixedHeight(LABELED_HEADER_HEIGHT)
    # A long title takes a second line rather than slide under the buttons.
    card.title_label.setWordWrap(True)

    def name_of(button: QAbstractButton) -> str:
        own = {
            card.info_btn: tr("Guide"),
            card.reset_btn: tr("Reset"),
            card.roll_revert_btn: tr("To Roll"),
            card.compare_btn: tr("Compare"),
            card.frame_btn: tr("Frame"),
            card.roll_btn: tr("Roll"),
        }
        if button in own:
            return own[button]
        if button in names:
            return names[button]
        tip = getattr(button, "plain_tooltip", "") or QTextDocumentFragment.fromHtml(button.toolTip()).toPlainText()
        return tip.split(":")[0].split()[0] if tip.strip() else ""

    def label_all() -> None:
        for i in range(row.count()):
            button = row.itemAt(i).widget()
            if isinstance(button, QAbstractButton) and button is not card.select_box and not button.property("labeled"):
                text = name_of(button)
                if text:
                    _label_button(button, text)

    # Some headers build a button on first use, such as the Frame and Roll pair.
    for method in ("set_scope_buttons", "add_header_toggle", "add_header_button", "add_compare_button"):
        native = getattr(card, method)

        def wrapped(*args, _native=native, **kwargs):
            result = _native(*args, **kwargs)
            label_all()
            return result

        setattr(card, method, wrapped)
    label_all()


def _histogram_over_zones(right) -> None:
    """The named buttons fill the Analysis header, so a closed card draws its histogram over the zone strip."""
    strip = right.histogram_strip
    for placer in strip.findChildren(_StripPlacer):
        right.analysis_section.toggle_button.removeEventFilter(placer)
        placer.deleteLater()
    strip.setFixedHeight(STRIP_HEIGHT)
    right.zones_holder.layout().insertWidget(0, strip)
    right.zones_holder.layout().setSpacing(THEME.space_xs)


def _analysis_pane(right) -> None:
    """An open Analysis card keeps a readable chart; a closed one has nothing to resize, so its grip hides."""
    right.curve_widget.setMinimumHeight(ANALYSIS_CHART_MIN_HEIGHT)
    native, grip = right._resize_splitter_for_analysis, right.splitter.handleWidth()

    def resize(expanded: bool) -> None:
        if expanded:
            right._analysis_expanded_size = max(right._analysis_expanded_size, right.analysis_section.sizeHint().height())
        native(expanded)
        right.splitter.setHandleWidth(grip if expanded else 0)

    right._resize_splitter_for_analysis = resize
    right.analysis_section.expanded_changed.connect(resize)
    resize(right.analysis_section.toggle_button.isChecked())


def _label_button(button: QAbstractButton, text: str) -> None:
    font = _caption_font()
    width = max(BAR_BUTTON_HEIGHT, QFontMetrics(font).horizontalAdvance(text) + 2 * THEME.space_sm)
    button.setProperty("labeled", True)
    button.setFixedSize(width, LABELED_BUTTON_HEIGHT)
    button.setIconSize(QSize(LABELED_ICON_SIZE, LABELED_ICON_SIZE))
    button.setAccessibleName(text)
    button.installEventFilter(_LabeledPaint(text, button))


def _caption_font() -> QFont:
    font = QFont(ui_font_family())
    font.setPixelSize(THEME.font_size_small)
    font.setWeight(QFont.Weight(THEME.weight_medium))
    return font


class _LabeledPaint(QObject):
    """Paints a header button as its icon over its name, with the chip of a checked or hovered button."""

    def __init__(self, text: str, parent: QAbstractButton) -> None:
        super().__init__(parent)
        self._text = text
        parent.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.Paint:
            return False
        button: QAbstractButton = obj
        p = QPainter(button)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        enabled, hover, checked = button.isEnabled(), button.underMouse() and button.isEnabled(), button.isChecked()
        if checked or hover or button.isDown():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(THEME.bg_checked if checked else THEME.surface_hover_faint))
            chip = QRectF(button.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            p.drawRoundedRect(chip, THEME.radius_lg, THEME.radius_lg)
        font = _caption_font()
        line = QFontMetrics(font).height()
        size = LABELED_ICON_SIZE
        top = (button.height() - size - THEME.space_xs - line) // 2
        mode = QIcon.Mode.Disabled if not enabled else QIcon.Mode.Active if hover else QIcon.Mode.Normal
        state = QIcon.State.On if checked else QIcon.State.Off
        button.icon().paint(p, QRect((button.width() - size) // 2, top, size, size), Qt.AlignmentFlag.AlignCenter, mode, state)
        p.setFont(font)
        color = THEME.text_muted if not enabled else THEME.text_primary if (hover or checked) else THEME.text_secondary
        p.setPen(QColor(color))
        p.drawText(QRect(0, top + size + THEME.space_xs, button.width(), line), Qt.AlignmentFlag.AlignCenter, self._text)
        if button.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QColor(THEME.border_focus))
            p.drawRoundedRect(QRectF(button.rect()).adjusted(0.5, 0.5, -0.5, -0.5), THEME.radius_lg, THEME.radius_lg)
        p.end()
        return True


class _ActionsMenu(QMenu):
    """One action per header button, named by its tooltip's lead phrase; each runs the button itself."""

    def __init__(self, anchor: QWidget, buttons: list) -> None:
        super().__init__(anchor)
        self._anchor = anchor
        self._pairs = []
        for button in buttons:
            self.add(button)
        self.aboutToShow.connect(self._sync)

    def add(self, button: QAbstractButton) -> None:
        tip = getattr(button, "plain_tooltip", "") or QTextDocumentFragment.fromHtml(button.toolTip()).toPlainText()
        if not tip:
            return
        action = QAction(button.icon(), tip.split(":")[0].strip(), self)
        action.setCheckable(button.isCheckable())
        action.triggered.connect(lambda _checked=False, b=button: b.click())
        self.addAction(action)
        self._pairs.append((action, button))

    def _sync(self) -> None:
        for action, button in self._pairs:
            action.setVisible(not button.isHidden())
            action.setEnabled(button.isEnabled())
            action.setChecked(button.isChecked())

    def popup_under(self) -> None:
        self.popup(self._anchor.mapToGlobal(self._anchor.rect().bottomLeft()))


class _PageFoldButton(FoldButton):
    """A fold's full row: its name, a count of the edited controls behind it, a line of what it
    holds while closed, and a chevron."""

    def __init__(self, text: str, caption: str) -> None:
        super().__init__("")
        self.setFixedWidth(16777215)
        self.setText(text)
        self._caption = caption
        self._fold: Fold | None = None
        self._name_font = QFont(self.font())
        self._name_font.setPixelSize(THEME.font_size_base)
        self._name_font.setWeight(QFont.Weight(THEME.weight_medium))
        self._small_font = QFont(self.font())
        self._small_font.setPixelSize(THEME.font_size_small)
        self.setAccessibleName(text)

    def edited(self) -> int:
        if self._fold is None:
            return 0
        return sum(1 for dot in self._fold.content.findChildren(EditedDot) if not dot.isHidden())

    def sizeHint(self) -> QSize:  # noqa: N802
        lines = QFontMetrics(self._name_font).height() + (0 if self.isChecked() else QFontMetrics(self._small_font).height() + 2)
        return QSize(0, lines + 2 * THEME.space_lg)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(0, self.sizeHint().height())

    def nextCheckState(self) -> None:  # noqa: N802
        super().nextCheckState()
        self.updateGeometry()

    def checkStateSet(self) -> None:  # noqa: N802
        self.updateGeometry()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), THEME.radius_xl, THEME.radius_xl)
        p.fillPath(path, QColor(THEME.bg_selected if self.underMouse() else THEME.bg_header))
        pad = THEME.space_xl
        name_h = QFontMetrics(self._name_font).height()
        y = THEME.space_lg
        p.setFont(self._name_font)
        p.setPen(QColor(THEME.text_primary))
        p.drawText(QRectF(pad, y, self.width(), name_h), Qt.AlignmentFlag.AlignVCenter, self.text())
        x = pad + QFontMetrics(self._name_font).horizontalAdvance(self.text()) + THEME.space_md
        count = self.edited()
        if count:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(THEME.mark_edited))
            p.drawEllipse(QPointF(x + 3, y + name_h / 2), 3, 3)
            p.setFont(self._small_font)
            p.setPen(QColor(THEME.text_secondary))
            p.drawText(QRectF(x + THEME.space_md, y, self.width(), name_h), Qt.AlignmentFlag.AlignVCenter, tr("{n} edited", n=count))
        if not self.isChecked():
            p.setFont(self._small_font)
            p.setPen(QColor(THEME.text_hint))
            room = self.width() - 2 * pad - THEME.space_2xl
            caption = QFontMetrics(self._small_font).elidedText(self._caption, Qt.TextElideMode.ElideRight, int(room))
            p.drawText(QRectF(pad, y + name_h + 2, room, QFontMetrics(self._small_font).height()), Qt.AlignmentFlag.AlignVCenter, caption)
        icon = qta.icon("fa5s.chevron-down" if self.isChecked() else "fa5s.chevron-right", color=THEME.text_secondary)
        size = THEME.font_size_base
        p.drawPixmap(self.width() - pad - size, (self.height() - size) // 2, icon.pixmap(size, size))


def _page_fold(fold: Fold, layout, caption: str) -> _PageFoldButton:
    """Hand fold to a full-row button above it; its own chevron row hides."""
    button = _PageFoldButton(tr("More Adjustments"), caption)
    button._fold = fold
    for old in fold.buttons:
        old.hide()
        old.setVisible = lambda _visible: None
        old.toggled.disconnect(fold.set_open)
    fold.buttons.clear()
    fold._add(button)
    for mark in fold._marks():
        mark.installEventFilter(_Repaint(button, mark))
    layout.insertWidget(layout.indexOf(fold), button)
    fold.layout().setContentsMargins(0, THEME.space_sm, 0, 0)
    return button


class _Repaint(QObject):
    def __init__(self, button: QWidget, parent: QObject) -> None:
        super().__init__(parent)
        self._button = button

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self._button.update()
        return False


def _finish_fold(right) -> None:
    """Finish shows the print look and Detail; Border, Toning and Alternative Process fold under them."""
    cp = right.controls_panel
    page = _tab_page(right, "finish")
    layout = QWidget.layout(page)
    cards = [cp.finish_section, cp.toning_section, cp.altproc_section]
    at = layout.indexOf(cards[0])
    content = QWidget()
    col = QVBoxLayout(content)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(0)
    for card in cards:
        layout.removeWidget(card)
        col.addWidget(card)
    fold = Fold("baryta_finish_more", content, FoldButton())
    fold.bind(right.controller.session.repo)
    layout.insertWidget(at, fold)
    holder = QWidget()
    inset = QVBoxLayout(holder)
    inset.setContentsMargins(THEME.space_xl, THEME.space_lg, THEME.space_xl, 0)
    layout.insertWidget(at, holder)
    button = _page_fold(fold, layout, ", ".join(card.title_label.text() for card in cards))
    layout.removeWidget(button)
    inset.addWidget(button)


class _ToolPages(QObject):
    """An armed rail tool shows its card in place of the step, under a title row, with Clear All and
    Done at the bottom; the roll line, Analysis and the steps hide until Done."""

    def __init__(self, window) -> None:
        super().__init__(window.right_panel)
        self._window = window
        right = window.right_panel
        self._right = right
        cp = right.controls_panel
        self._retouch, self._local = cp.retouch_sidebar, cp.local_sidebar
        self._dust_part, self._clone_part = _split_retouch(self._retouch)
        self.tool: str | None = None
        self._step = "tone"

        self._title, self._infos = {}, {}
        self._head_on(right, "retouch", (("retouch", cp.retouch_section), ("local", cp.local_section)))
        self._head_on(right, "geometry", (("geometry", cp.autocrop_section),))
        self._title["geometry"].setText(page_titles()["crop"])
        for card in (cp.retouch_section, cp.local_section):
            _headless(card)
        # Done closes Crop, so its back row has nothing left to do.
        right.crop_view._header.hide()
        right.crop_view._header.setVisible = lambda _visible: None

        self.clear_btn = labeled_action("fa5s.trash-alt", tr("Clear All"), tr("Remove every stroke of this tool from the frame"))
        self.clear_btn.setObjectName("baryta_quiet")
        self.clear_btn.clicked.connect(self._clear_all)
        self.done_btn = labeled_action("fa5s.check", tr("Done"), tr("Leave the tool and go back to the step"), primary=True)
        self.done_btn.clicked.connect(self.done)
        self.footer = QWidget()
        foot = QHBoxLayout(self.footer)
        foot.setContentsMargins(THEME.space_xl, THEME.space_md, THEME.space_xl, THEME.space_md)
        foot.addWidget(self.clear_btn)
        foot.addStretch(1)
        foot.addWidget(self.done_btn)
        page_layout = right.develop_scroll.parentWidget().layout()
        page_layout.addWidget(self.footer)

        session = right.controller.session
        session.state_changed.connect(self.sync)
        right.crop_view.changed.connect(lambda _on: self.sync())
        native = right._switch_group

        def switch_group(index: int) -> None:
            native(index)
            self.sync()

        right._switch_group = switch_group
        self.footer.hide()
        self.sync()

    def _head_on(self, right, tab: str, cards: tuple) -> None:
        """A title row over the tab's cards; the tab's own header hides."""
        page = _tab_page(right, tab)
        head, self._title[tab], row = _head("")
        for key, card in cards:
            info = getattr(card, "info_btn", None)
            if info is not None:
                _take(info)
                row.addWidget(info)
                self._infos[key] = info
        for header in [h for h in page.findChildren(TabHeader) if h.parentWidget() is page]:
            header.hide()
            header.setVisible = lambda _visible: None
        top = QWidget()
        col = QVBoxLayout(top)
        col.setContentsMargins(THEME.space_xl, THEME.space_md, THEME.space_xl, THEME.space_sm)
        col.addWidget(head)
        QWidget.layout(page).insertWidget(0, top)

    def arm(self, tool: str) -> None:
        """Turn tool on from the rail, or off when it is the one on."""
        if tool == self.tool:
            self.done()
            return
        if self.tool is not None:
            self.done()
        if tool == "crop":
            self._right.crop_view.toggle()
        elif tool == "dust":
            self._retouch.pick_dust_btn.setChecked(True)
        elif tool == "clone":
            self._retouch.clone_btn.setChecked(True)
        elif tool == "dodge":
            self._local.draw_btn.setChecked(True)
        self.sync()

    def done(self) -> None:
        tool = self.tool
        self._window.toolbar._on_tool_done()
        if tool == "crop":
            self._right.crop_view.close()
        self.sync()

    def _clear_all(self) -> None:
        if self.tool == "dust":
            self._retouch.clear_btn.click()
        elif self.tool == "clone":
            self._retouch.clone_clear_btn.click()

    def _current(self) -> str | None:
        right = self._right
        if right._group_keys[right._active_group] != "frame":
            return None
        if right.crop_view.is_open:
            return "crop"
        active = right.controller.state.active_tool
        return next((tool for tool, modes in TOOL_MODES.items() if active in modes), None)

    def sync(self, *_args) -> None:
        right = self._right
        tool = self._current()
        if tool == self.tool:
            self._sync_footer()
            return
        if self.tool is None:
            key = right._tab_keys[right._active_index]
            if key in ("tone", "color", "finish"):
                self._step = key
        self.tool = tool
        right.tool_open = tool is not None
        on = tool is not None
        if not on:
            right.crop_view.close()
            if right._tab_keys[right._active_index] == "retouch":
                right.show_tab_by_key(self._step)
        elif tool != "crop":
            right.show_tab_by_key("retouch")
            self._title["retouch"].setText(page_titles()[tool])
        # After the tab switch, which shows Analysis again.
        develop = right._group_keys[right._active_group] in ("frame", "roll")
        for widget in (right.setup_summary.parentWidget(), right.steps_holder, right.develop_steps, right.analysis_section):
            widget.setVisible(not on and develop)
        self.footer.setVisible(on)
        if not on:
            return
        cp = right.controls_panel
        cp.retouch_section.setVisible(tool in ("dust", "clone"))
        cp.local_section.setVisible(tool == "dodge")
        self._dust_part.setVisible(tool == "dust")
        self._clone_part.setVisible(tool == "clone")
        for key, info in self._infos.items():
            info.setVisible({"retouch": tool in ("dust", "clone"), "local": tool == "dodge", "geometry": tool == "crop"}[key])
        self._sync_footer()

    def _sync_footer(self) -> None:
        source = {"dust": self._retouch.clear_btn, "clone": self._retouch.clone_clear_btn}.get(self.tool)
        self.clear_btn.setVisible(source is not None and source.isEnabled())


def _split_retouch(retouch) -> tuple[QWidget, QWidget]:
    """The Retouch card's dust controls and its clone controls, each in a part of its own, so the
    Dust and Clone pages each show one."""
    layout = retouch.layout
    clone_at = next(i for i in range(layout.count()) if (row := layout.itemAt(i).layout()) and row.indexOf(retouch.clone_subheader) >= 0)
    parts = []
    for start, stop in ((0, clone_at), (clone_at, layout.count())):
        part = QWidget()
        col = QVBoxLayout(part)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(layout.spacing())
        parts.append((part, col, start, stop))
    items = [layout.takeAt(0) for _ in range(layout.count())]
    for part, col, start, stop in parts:
        for item in items[start:stop]:
            if item.widget() is not None:
                col.addWidget(item.widget())
            elif item.layout() is not None:
                col.addLayout(item.layout())
            else:
                col.addItem(item)
        layout.addWidget(part)
    layout.addStretch()
    return parts[0][0], parts[1][0]
