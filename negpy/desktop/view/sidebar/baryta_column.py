"""Layout A: the top bar's phases pick the page, so the right panel shows one column and no tabs.

Develop leads with one line that names the film and the rig, and its Roll button, then the Frame tabs.
Roll opens the Roll sheet in place of the tabs: Setup, Apply to Roll, Roll Matching, Presets and the
Laboratory fold with the other roll cards. The Roll tab opens the sheet. Crop and Straighten, Export
and Metadata open behind a back row.
Every card stays NegPy's own; this module only moves widgets after RightPanel builds them, so an upstream merge
keeps its own layout code.
"""

import weakref
from string import capwords

import numpy as np
import qtawesome as qta
from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QPainter, QPainterPath, QPen, QTextDocumentFragment
from PyQt6.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from negpy.desktop.session import ToolMode
from negpy.desktop.view.styles.templates import icon_button, labeled_toggle, section_subheader, with_alpha
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.sidebar.baryta_export import export_choices
from negpy.desktop.view.sidebar.baryta_steps import DevelopSteps
from negpy.desktop.view.sidebar.baryta_zones import groups_in, tabs_in
from negpy.desktop.view.sidebar.scan_setup import ScanSetupSidebar
from negpy.desktop.view.widgets.collapsible import CollapsibleSection
from negpy.desktop.view.widgets.elided_label import ElidedLabel
from negpy.desktop.view.widgets.fold import FoldButton, group_fold
from negpy.desktop.view.widgets.overflow_bar import OverflowBar
from negpy.desktop.view.widgets.panel_tab import PanelTab
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
from negpy.desktop.view.widgets.tab_header import TabHeader
from negpy.kernel.system.i18n import tr

# The fold of the roll cards that a roll needs once, or never: Metering to Calibration.
LAB_KEY = "baryta_laboratory"
# Groups that open behind the back row, in its choice order.
VIEW_GROUPS = groups_in("back_row")
# The panel's first width, before the user drags it; the cards fit down to RightPanel's minimum.
PANEL_WIDTH = 380
# The closed Analysis card's histogram well.
STRIP_HEIGHT = 26
# The Frame tab that the top bar's Crop opens instead of a tab of its own.
CROP_TAB = tabs_in("crop")[0]
# Frame tabs with no button, so Tone, Color, Finish and Dust fit in one row: Crop opens the first,
# the toolbar's menu the others.
HIDDEN_TABS = (CROP_TAB, *tabs_in("menu"))
# Words a sub-header keeps in capitals when it leaves all-caps.
_ACRONYMS = {"LED", "RGB", "ICC", "DX", "RAW", "HDR", "ISO", "ISO-R", "UV", "IR", "LUT"}
# (tab key, icon, tooltip) of the tabs the toolbar's menu opens, beside Undo and Redo.
MENU_TABS = (
    ("favourites", "fa5s.star", tr("Your favorite controls from every card, on one page")),
    ("history", "mdi6.history", tr("Every edit of this frame, to go back to any of them")),
)


def apply_column_layout(right) -> None:
    keys = right._group_keys
    right.group_switcher.hide()
    _build_develop_column(right)
    export_choices(right)
    _cap_width(right)
    _title_case_folds(right)
    for section in right.findChildren(CollapsibleSection):
        # A tab's header row is a toolbar, so its tracks stay in view.
        if not isinstance(section, TabHeader):
            _quiet_header(section)
        else:
            _inset_tab_header(section, right.roll_body.isAncestorOf(section))
    cp = right.controls_panel
    # The faint charts behind the Tone, Filtration and Paper Response titles; Analysis shows the print.
    for chart in (cp.tone_histogram, cp.color_histogram, cp.paper_curve):
        chart.hide()
    for setup in right.findChildren(ScanSetupSidebar):
        # Its notes restate the choices above them; refresh() would show them again.
        setup.hint.hide()
        setup.hint.setVisible = lambda _visible: None
    header = _view_header(right)
    native_switch = right._switch_group

    def switch_group(index: int) -> None:
        sheet = keys[index] == "roll"
        if sheet:
            index = keys.index("frame")
        if keys[index] != "frame":
            right.crop_view.close()
        native_switch(index)
        if sheet:
            right.roll_sheet.open()
        key = keys[index]
        header.setVisible(key in VIEW_GROUPS)
        if key in VIEW_GROUPS:
            right.view_choice.blockSignals(True)
            right.view_choice.setCurrentIndex(right.view_choice.findData(key))
            right.view_choice.blockSignals(False)

    right._switch_group = switch_group
    switch_group(right._active_group)
    # NegPy starts on its Roll tab; Develop starts on the Frame tabs.
    right.roll_sheet.close()


def _build_develop_column(right) -> None:
    cp = right.controls_panel
    keys = right._group_keys
    right.roll_body = right.group_stack.widget(keys.index("roll")).takeWidget()
    roll_layout = right.roll_body.layout()
    roll_layout.removeWidget(cp.film_section)
    roll_layout.setContentsMargins(0, 0, 0, 0)
    _laboratory(right)

    page_layout = right.group_stack.widget(keys.index("frame")).layout()
    actions = page_layout.itemAt(0).widget()
    for widget in (actions, right.switcher, right.stack):
        page_layout.removeWidget(widget)
    _fit_stack(right)
    right._switch_tab(right._active_index)

    _drop_hidden_tabs(right)

    edit = QWidget()
    edit_layout = QVBoxLayout(edit)
    edit_layout.setContentsMargins(0, 0, 0, 0)
    edit_layout.setSpacing(0)
    edit_layout.addWidget(right.switcher)
    edit_layout.addWidget(right.stack_fit)

    browse = QWidget()
    browse_layout = QVBoxLayout(browse)
    browse_layout.setContentsMargins(0, 0, 0, 0)
    browse_layout.setSpacing(THEME.space_lg)
    actions.layout().setContentsMargins(THEME.space_xl, 0, THEME.space_xl, 0)
    for widget in (cp.film_section, actions, right.roll_body):
        browse_layout.addWidget(widget)
    right.develop_browse = browse

    crop_header = _back_row(tr("Crop and Straighten"))
    sheet_header = _back_row(tr("Roll"))

    column = QWidget()
    col = QVBoxLayout(column)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(THEME.space_lg)
    for widget in (_setup_row(right), crop_header, sheet_header, edit, browse):
        col.addWidget(widget)
    col.addStretch(1)
    right.develop_scroll = QScrollArea()
    right.develop_scroll.setWidgetResizable(True)
    right.develop_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    right.develop_scroll.setWidget(column)
    _RowWrap(right.develop_scroll)
    page_layout.addWidget(right.develop_scroll, 1)

    right.roll_sheet = _RollSheet(right, edit, browse, sheet_header)
    right.crop_view = _CropView(right, crop_header)
    right.develop_steps = DevelopSteps(right)
    page_layout.addWidget(right.develop_steps)
    _histogram_strip(right)
    _zones_under_header(right)


def _back_row(title: str) -> QWidget:
    """A back arrow and the name of the view it closes."""
    row_widget = QWidget()
    row = QHBoxLayout(row_widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(THEME.space_sm)
    row_widget.back = icon_button("fa5s.chevron-left", tr("Back to Develop"))
    row.addWidget(row_widget.back)
    row.addWidget(section_subheader(title), 1)
    return row_widget


def _laboratory(right) -> None:
    """Roll Matching and Presets stay in view; the roll cards a roll sets once, or never, fold under Laboratory."""
    cp = right.controls_panel
    layout = right.roll_body.layout()
    start = layout.indexOf(cp.baseline_section) + 1
    items = []
    while layout.count() > start:
        item = layout.takeAt(start)
        if item.widget() is not None:
            items.append(item.widget())
    header, right.lab_fold = group_fold(LAB_KEY, tr("Laboratory"), *items)
    # Inset like the cards' titles, as the fold is not a card.
    header.setContentsMargins(THEME.space_lg, THEME.space_xl, THEME.space_lg, 0)
    right.lab_fold.bind(right.controller.session.repo)
    layout.addWidget(cp.presets_section)
    layout.addLayout(header)
    layout.addWidget(right.lab_fold)
    layout.addStretch(1)


def _title_case_folds(right) -> None:
    """FoldButton and section_subheader upper-case their label. The catalog still holds the label's own case."""
    from negpy.kernel.system import i18n

    own_case = {text.upper(): text for text in i18n._messages.values()}
    sentence = i18n.language() != "en"

    def own(text: str) -> str:
        text = own_case.get(text, text)
        if not text.isupper():
            return text
        words = [w if w in _ACRONYMS else w.lower() for w in text.split(" ")]
        return " ".join(
            [words[0][:1].upper() + words[0][1:]]
            + (words[1:] if sentence else [capwords(w) if w not in _ACRONYMS else w for w in words[1:]])
        )

    for fold in right.findChildren(FoldButton):
        if fold.text():
            fold.setText(own(fold.text()))
            fold.updateGeometry()
    # section_subheader's rule; header_row trims its margin to 1px.
    subheader_rule = f"color: {THEME.text_secondary}; font-weight: {THEME.weight_semibold}; margin-top:"
    for label in right.findChildren(QLabel):
        if subheader_rule in label.styleSheet() and label.text().isupper() and "<" not in label.text():
            # Some sub-headers count their items, so their text changes after this.
            # A weak reference, as a closure over the label would tie it to itself in a cycle.
            ref = weakref.ref(label)
            label.setText = lambda text, ref=ref: QLabel.setText(ref(), own(text))
            label.setText(label.text())


class _StateLine(QObject):
    """The tab header's 'n of m edited' line shows only while a card is edited, as the edited dot does."""

    def __init__(self, header: TabHeader, whole: bool = False) -> None:
        super().__init__(header)
        self._header, self._whole = header, whole
        header.edited_dot.installEventFilter(self)
        self._sync()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if self.__dict__ and event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self._sync()
        return False

    def _sync(self) -> None:
        edited = not self._header.edited_dot.isHidden()
        self._header.title_label.setVisible(edited)
        if self._whole:
            # Inside the Roll card the header has nothing else to say: its title is the card's.
            self._header.setVisible(edited)


def _inset_tab_header(header: TabHeader, whole: bool = False) -> None:
    _StateLine(header, whole)
    """The state line and its tracks take the cards' inset, as the cards have no frame to reach the panel edge."""
    native = header._set_lead_visible

    def set_lead_visible(visible: bool) -> None:
        native(visible)
        header._header_row.setContentsMargins(THEME.space_xl, THEME.space_sm, THEME.space_xl, THEME.space_sm)

    header._set_lead_visible = set_lead_visible
    set_lead_visible(not header._lead_track.isHidden())
    # Its icon buttons have no text, so a screen reader reads the tooltip's lead phrase.
    for btn in header.findChildren(QAbstractButton):
        tip = getattr(btn, "plain_tooltip", "") or QTextDocumentFragment.fromHtml(btn.toolTip()).toPlainText()
        if not btn.text() and not btn.accessibleName() and tip:
            btn.setAccessibleName(tip.split(":")[0].strip())


def _setup_row(right) -> QWidget:
    """The roll as one line: the film and the rig in words, and Roll, which opens the Roll sheet."""
    cp = right.controls_panel
    setup, mode = cp.scan_setup_sidebar, cp.process_sidebar.mode_btn
    summary = ElidedLabel("")

    def refresh() -> None:
        parts = [mode.choice_text(mode.currentIndex()), setup.capture_btn.choice_text(setup.capture_btn.currentIndex())]
        if not setup.light_btn.isHidden():
            parts.append(setup.light_btn.choice_text(setup.light_btn.currentIndex()))
        summary.setText(" · ".join(parts))

    right.roll_btn = labeled_toggle(
        "mdi6.filmstrip", tr("Roll"), False, tr("Open the Roll sheet: the film, the scanner and the settings the whole roll shares")
    )
    right.roll_btn.clicked.connect(lambda: right.roll_sheet.toggle())
    for signal in (mode.currentChanged, setup.capture_btn.currentChanged, setup.light_btn.currentChanged):
        signal.connect(lambda _i: refresh())
    # After the panel's resync, which sets the choices with their signals blocked.
    cp._sync_debounce.timeout.connect(refresh)
    refresh()
    right.setup_summary = summary

    row_widget = QWidget()
    row = QHBoxLayout(row_widget)
    # Inset like a card's body, so its edges line up with the controls in the tabs above.
    row.setContentsMargins(THEME.space_xl, 0, THEME.space_xl, 0)
    row.setSpacing(THEME.space_sm)
    row.addWidget(summary, 1)
    row.addWidget(right.roll_btn)
    return row_widget


class _RowWrap(QObject):
    """The column never scrolls sideways. A row that leads with a label and does not fit the column
    puts the label on a line of its own above the row, as a sub-header over its buttons."""

    def __init__(self, scroll: QScrollArea) -> None:
        super().__init__(scroll)
        self._scroll, self._pending = scroll, False
        scroll.viewport().installEventFilter(self)
        scroll.widget().installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if self.__dict__ and not self._pending and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._pending = True
            QTimer.singleShot(0, self.wrap)
        return False

    def wrap(self) -> None:
        self._pending = False
        if sip.isdeleted(self._scroll):
            return
        column, room = self._scroll.widget(), self._scroll.viewport().width()
        # Hidden cards have no geometry to measure a row's inset by, so the column's own minimum decides.
        rows = [row for row in column.findChildren(QHBoxLayout) if self._wrappable(row)]
        for row in sorted(rows, key=lambda r: r.minimumSize().width(), reverse=True):
            before = column.minimumSizeHint().width()
            if before <= room:
                return
            self._unwrap_label(row)
            if column.minimumSizeHint().width() >= before:
                return  # The widest row was not what held the column wide.

    @staticmethod
    def _wrappable(row: QHBoxLayout) -> bool:
        return row.count() > 1 and isinstance(row.itemAt(0).widget(), QLabel) and isinstance(row.parent(), QBoxLayout)

    @staticmethod
    def _unwrap_label(row: QHBoxLayout) -> None:
        label, parent = row.itemAt(0).widget(), row.parent()
        row.removeWidget(label)
        parent.insertWidget(parent.indexOf(row), label)
        if "margin-top: 1px;" in label.styleSheet():
            # A header_row's top margin sits on the row; it goes back to the sub-header.
            label.setStyleSheet(label.styleSheet().replace("margin-top: 1px;", f"margin-top: {THEME.space_xl}px;"))
            margins = row.contentsMargins()
            row.setContentsMargins(margins.left(), 0, margins.right(), margins.bottom())
        for i in range(row.count()):
            row.setStretch(i, 1)


class _HistogramStrip(QWidget):
    """The print's histogram in the closed Analysis header, so the chart opens with a click on it."""

    def __init__(self, curve) -> None:
        super().__init__()
        self._curve = curve
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedHeight(STRIP_HEIGHT)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        counts = self._curve._output_counts
        if counts is None:
            return
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(THEME.bg_input))
        painter.drawRoundedRect(self.rect(), THEME.radius_md, THEME.radius_md)
        # Log counts, so a strip this low still shows the tones beside the tallest peak.
        rows = np.log1p(np.asarray(counts, dtype=float))
        top = float(rows.max())
        if top <= 0:
            return
        w, h = self.width(), self.height()
        for row, color in ((3, THEME.text_secondary), (0, THEME.channel_red), (1, THEME.channel_green), (2, THEME.channel_blue)):
            data = rows[row] / top
            path = QPainterPath()
            path.moveTo(0, h)
            for i, v in enumerate(data.tolist()):
                path.lineTo((i + 0.5) / data.size * w, h - v * h)
            path.lineTo(w, h)
            path.closeSubpath()
            painter.setPen(QPen(with_alpha(color, 140), 1.0))
            painter.setBrush(with_alpha(color, 60))
            painter.drawPath(path)


class _StripPlacer(QObject):
    """Lays the strip over the header between the title and the chevron, under the header's action icons,
    which are faded but still take room in the header's row."""

    def __init__(self, section: CollapsibleSection, strip: QWidget) -> None:
        super().__init__(strip)
        self._section, self._strip = section, strip
        section.toggle_button.installEventFilter(self)
        self._place()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if self.__dict__ and event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.LayoutRequest):
            QTimer.singleShot(0, self._place)
        return False

    def _place(self) -> None:
        if sip.isdeleted(self._strip):
            return
        header, title, chevron = self._section.toggle_button, self._section.title_label, self._section.chevron_label
        left = title.geometry().right() + THEME.space_lg
        right = (chevron.geometry().left() if chevron is not None else header.width()) - THEME.space_lg
        self._strip.setGeometry(left, (header.height() - STRIP_HEIGHT) // 2, max(0, right - left), STRIP_HEIGHT)
        self._strip.lower()


def _histogram_strip(right) -> None:
    """Closed, the Analysis card shows the histogram in its header; open, the full chart."""
    section, curve = right.analysis_section, right.curve_widget
    strip = _HistogramStrip(curve)
    strip.setParent(section.toggle_button)
    _StripPlacer(section, strip)
    native = curve.set_output_histogram

    def set_output_histogram(bins) -> None:
        native(bins)
        strip.update()

    curve.set_output_histogram = set_output_histogram
    section.expanded_changed.connect(lambda on: strip.setVisible(not on))
    strip.setVisible(not section.toggle_button.isChecked())
    right.histogram_strip = strip


def _zones_under_header(right) -> None:
    """Closed, the Analysis card keeps the zone strip under its header, so Zone Placement is one click away."""
    section, strip, well = right.analysis_section, right.zone_strip, right.chart_well
    holder = QWidget()
    row = QVBoxLayout(holder)
    row.setContentsMargins(THEME.space_xl, 0, THEME.space_xl, THEME.space_md)
    section.main_layout.insertWidget(1, holder)
    # The well draws a hairline over each chart it holds, and the strip is not in it while the card is closed.
    well.shown = lambda: [c for c in well._charts if not c.isHidden() and c.parentWidget() is well]

    def follow(expanded: bool) -> None:
        if expanded:
            well.layout().addWidget(strip, 0)
        else:
            row.addWidget(strip)
        holder.setVisible(not expanded)
        # RightPanel sized the closed card before the strip came back under the header.
        right._resize_splitter_for_analysis(expanded)

    section.expanded_changed.connect(follow)
    follow(section.toggle_button.isChecked())


class _HiddenTabsBar(OverflowBar):
    """The Frame tab bar without the tabs in HIDDEN_TABS. It takes the stack's indices, as RightPanel pins by them."""

    def __init__(self, hidden: list[int], **kwargs) -> None:
        super().__init__(**kwargs)
        # Not _hidden: OverflowBar keeps its spilled items under that name.
        self._tab_gaps = hidden

    def set_pinned(self, button_index: int) -> None:
        if button_index in self._tab_gaps:
            button_index = -1
        else:
            button_index -= sum(1 for i in self._tab_gaps if i < button_index)
        super().set_pinned(button_index)


def _drop_hidden_tabs(right) -> None:
    old = right.switcher
    hidden = [right._tab_keys.index(key) for key in HIDDEN_TABS]
    shown = [label for i, label in enumerate(right._tab_tooltips) if i not in hidden]
    bar = _HiddenTabsBar(hidden, height=old.height(), min_item=PanelTab.min_width(shown, stacked=False))
    for i, (button, label) in enumerate(zip(old.buttons, right._tab_tooltips)):
        if i in hidden:
            # RightPanel still checks it on every switch.
            button.setParent(bar)
            button.hide()
        else:
            bar.add_button(button, label)
    old.deleteLater()
    right.switcher = bar


def add_tabs_to_menu(window) -> None:
    """Favorites and History open from the toolbar's menu, after Undo and Redo, in place of tabs of their own."""
    toolbar = window.toolbar
    redo = toolbar._ov_redo_action
    menu = next(obj for obj in redo.associatedObjects() if isinstance(obj, QMenu))
    actions = menu.actions()
    at = actions.index(redo) + 1
    after = actions[at] if at < len(actions) else None
    titles = dict(zip(window.right_panel._tab_keys, window.right_panel._tab_tooltips))
    for key, icon, tip in MENU_TABS:
        action = QAction(qta.icon(icon, color=THEME.text_primary), titles[key], menu)
        menu.insertAction(after, action)
        toolbar._menu_tip(action, tip, f"tab_{key}")
        action.triggered.connect(lambda _checked=False, key=key: window.right_panel.show_tab_by_key(key))


def gate_frame_tools(window) -> None:
    """Tools and the view choice act on an open frame, so they gray out while none is open."""
    toolbar = window.toolbar

    def sync() -> None:
        has_frame = bool(toolbar.session.state.current_file_path)
        toolbar.btn_tools.setEnabled(has_frame)
        toolbar.source_choice.setEnabled(has_frame)

    toolbar.session.state_changed.connect(sync)
    sync()


def tour_on_the_column(window) -> None:
    """The tour's Roll Average step lights the Roll Matching card when the toolbar has no Roll Average button."""
    overlay = window.tutorial_overlay
    native_start = overlay.start
    title = tr("Roll Average")

    def start(steps, at=0) -> None:
        for step in steps:
            if step.title == title and window.toolbar.btn_average.isHidden():
                step.target = lambda w: w.right_panel.controls_panel.baseline_section
                step.pre_hook = lambda w: w.right_panel.show_tab_by_key("roll")
        native_start(steps, at)

    overlay.start = start


class _CropView(QObject):
    """Crop and Straighten in place of the column, opened by the top bar's Crop, Draw or a jump to
    one of its cards. It closes when Draw ends with no tool after it, on the back row, another tab
    or another page; closing ends Draw, and the top bar's Crop opens it with Draw on."""

    changed = pyqtSignal(bool)

    def __init__(self, right, header: QWidget) -> None:
        super().__init__(right)
        self._right = right
        self._header = header
        header.back.clicked.connect(self.close)
        self._crop = right._tab_keys.index(CROP_TAB)
        self._return = right._active_index if right._active_index != self._crop else right._tab_keys.index("tone")
        self._draw = right.controls_panel.autocrop_sidebar.manual_crop_btn
        self.is_open = False
        native_tab = right._switch_tab

        def switch_tab(index: int) -> None:
            if index != self._crop:
                self._return = index
            native_tab(index)
            self._show(index == self._crop)

        right._switch_tab = switch_tab
        self._draw.toggled.connect(self._follow_draw)
        self._show(False)
        if right._active_index == self._crop:
            switch_tab(self._return)

    def open(self) -> None:
        if not self.is_open:
            self._right.show_tab_by_key(CROP_TAB)

    def close(self) -> None:
        if self.is_open:
            self._right._switch_tab(self._return)

    def _follow_draw(self, _on: bool) -> None:
        # The button, not the argument: a refused crop unchecks it inside this same emission.
        # Draw also turns off when Level or Draw Lines takes over, and the view stays for them.
        if self._draw.isChecked():
            self.open()
        elif self._right.controller.state.active_tool == ToolMode.NONE:
            self.close()

    def toggle(self) -> None:
        """The top bar's Crop: the view with the crop tool on, or back to the tabs."""
        if self.is_open:
            self.close()
            return
        self.open()
        if not self._draw.isChecked():
            self._draw.toggle()

    def _show(self, on: bool) -> None:
        right = self._right
        if on:
            right.roll_sheet.close()
        right.switcher.setVisible(not on)
        self._header.setVisible(on)
        if on == self.is_open:
            return
        self.is_open = on
        right.develop_scroll.verticalScrollBar().setValue(0)
        if not on and self._draw.isChecked():
            self._draw.toggle()
        self.changed.emit(on)


class _RollSheet(QObject):
    """The Roll sheet in place of the Frame tabs, opened by Roll, the Roll tab or a jump to one of its
    cards. It closes on the back row, Roll, a Frame tab, Crop or another page."""

    changed = pyqtSignal(bool)

    def __init__(self, right, edit: QWidget, sheet: QWidget, header: QWidget) -> None:
        super().__init__(right)
        self._right = right
        self._edit, self._sheet, self._header = edit, sheet, header
        self.is_open = False
        header.back.clicked.connect(self.close)
        native_tab = right._switch_tab

        def switch_tab(index: int) -> None:
            native_tab(index)
            self.close()

        right._switch_tab = switch_tab
        native_reveal = right.reveal_widget

        def reveal_widget(widget: QWidget) -> None:
            if sheet.isAncestorOf(widget):
                if right.lab_fold.isAncestorOf(widget):
                    right.lab_fold.set_open(True)
                right.crop_view.close()
                self.open()
            elif edit.isAncestorOf(widget):
                self.close()
            native_reveal(widget)

        right.reveal_widget = reveal_widget
        self._show(False)

    def open(self) -> None:
        self._show(True)

    def close(self) -> None:
        self._show(False)

    def toggle(self) -> None:
        self._show(not self.is_open)

    def _show(self, on: bool) -> None:
        if on:
            self._right.crop_view.close()
        self._edit.setVisible(not on)
        self._sheet.setVisible(on)
        self._header.setVisible(on)
        self._right.roll_btn.setChecked(on)
        if on != self.is_open:
            self.is_open = on
            self._right.develop_scroll.verticalScrollBar().setValue(0)
            self.changed.emit(on)


class _FitStack(QWidget):
    """Holds the Frame tab stack and takes the size of the page in front. It has no layout, because
    QWidgetItem asks a widget's layout for its height, and QStackedLayout answers with its tallest page."""

    def __init__(self, stack: QStackedWidget) -> None:
        super().__init__()
        self.stack = stack
        stack.setParent(self)
        stack.currentChanged.connect(lambda _i: self._fit())
        for i in range(stack.count()):
            stack.widget(i).installEventFilter(self)
        self._fit()

    def _fit(self) -> None:
        self.updateGeometry()
        # Lay out the column now, not one posted event per level later, so no frame shows the
        # page over the card under it.
        node = self.parentWidget()
        while node is not None and QWidget.layout(node) is not None:
            QWidget.layout(node).activate()
            node = node.parentWidget()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        # A page that grows or shrinks; pass that on to the column. Teardown sends events after the stack is gone.
        if event.type() == QEvent.Type.LayoutRequest and not sip.isdeleted(self.stack) and obj is self.stack.currentWidget():
            # QWidget.layout: a sidebar shadows layout() with an attribute.
            if QWidget.layout(obj) is not None:
                QWidget.layout(obj).activate()
            self._fit()
        return False

    def _margins(self) -> QSize:
        m = self.stack.contentsMargins()
        return QSize(m.left() + m.right(), m.top() + m.bottom())

    def sizeHint(self) -> QSize:  # noqa: N802
        page = self.stack.currentWidget()
        return (page.sizeHint() if page else QSize(0, 0)) + self._margins()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        page = self.stack.currentWidget()
        return (page.minimumSizeHint() if page else QSize(0, 0)) + self._margins()

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        # Always: the column's layout keeps a stale height when an item turns height-for-width off.
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        page = self.stack.currentWidget()
        if page is None:
            return 0
        margins = self._margins()
        height = page.heightForWidth(width - margins.width()) if page.hasHeightForWidth() else page.sizeHint().height()
        return height + margins.height()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self.stack.setGeometry(self.rect())


def _fit_stack(right) -> None:
    """Move each Frame tab out of its own scroll area into a stack in a _FitStack, since the column scrolls them all."""
    old = right.stack
    stack = QStackedWidget()
    stack.setContentsMargins(old.contentsMargins())
    while old.count():
        scroll = old.widget(0)
        old.removeWidget(scroll)
        stack.addWidget(scroll.takeWidget())
        scroll.deleteLater()
    old.deleteLater()
    right.stack = stack
    right.stack_fit = _FitStack(stack)


def _view_header(right) -> QWidget:
    """Back to Develop, and the choice between Export and Metadata, over those two pages."""
    back = icon_button("fa5s.chevron-left", tr("Back to Develop"))
    back.clicked.connect(lambda: right.show_tab_by_key("frame"))
    right.view_choice = SegmentedChoice(
        (("mdi6.export-variant", tr("Export")), ("mdi6.tag-outline", tr("Metadata"))),
        tr("The export settings, or the metadata written with the frame"),
        data=VIEW_GROUPS,
    )
    right.view_choice.currentChanged.connect(lambda _i: right.show_tab_by_key(right.view_choice.currentData()))
    header = QWidget()
    row = QHBoxLayout(header)
    row.setContentsMargins(0, 0, 0, THEME.space_sm)
    row.setSpacing(THEME.space_sm)
    row.addWidget(back)
    row.addWidget(right.view_choice, 1)
    right.layout().insertWidget(1, header)
    return header


class _WidthHint(QWidget):
    """Holds the panel's body and asks for PANEL_WIDTH, so the widest page does not set the first width."""

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(max(PANEL_WIDTH, self.minimumSizeHint().width()), super().sizeHint().height())


def _cap_width(right) -> None:
    holder = _WidthHint()
    box = QVBoxLayout(holder)
    box.setContentsMargins(0, 0, 0, 0)
    right.layout().replaceWidget(right.splitter, holder)
    box.addWidget(right.splitter)


class _HeaderHover(QObject):
    """Shows a card header's action icons while the pointer or focus is on the header. A checked
    toggle stays in view, as it reports a state; the scope pair's stripe already reports its own.
    Reset and the roll revert appear only on an edited card, so they stay as they are."""

    def __init__(self, section: CollapsibleSection) -> None:
        super().__init__(section)
        self._section = section
        self._header = section.toggle_button
        self._effects: dict[QAbstractButton, QGraphicsOpacityEffect] = {}
        self._header.installEventFilter(self)
        for button in self._header.findChildren(QAbstractButton):
            self._add(button)
        self.refresh()

    def _add(self, button: QAbstractButton) -> None:
        s = self._section
        if button in self._effects or button in (s.reset_btn, s.roll_revert_btn, s.select_box):
            return
        effect = QGraphicsOpacityEffect(button)
        button.setGraphicsEffect(effect)
        self._effects[button] = effect
        button.installEventFilter(self)
        button.toggled.connect(lambda _on: self.refresh())

    def refresh(self) -> None:
        shown = self._header.underMouse() or any(b.hasFocus() for b in self._effects)
        scope = (self._section.frame_btn, self._section.roll_btn)
        for button, effect in self._effects.items():
            lit = button.isChecked() and button not in scope
            effect.setOpacity(1.0 if shown or lit else 0.0)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        # The garbage collector can clear this wrapper while Qt still sends it teardown events.
        if not self.__dict__:
            return False
        kind = event.type()
        if obj is self._header and kind == QEvent.Type.ChildAdded and isinstance(event.child(), QAbstractButton):
            # Header buttons a card adds after the build, such as the scope pair.
            self._add(event.child())
            self.refresh()
        elif kind in (QEvent.Type.Enter, QEvent.Type.Leave, QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.refresh()
        return False


def _quiet_header(section: CollapsibleSection) -> None:
    """A card header shows its name and chevron; its action icons wait for the pointer."""
    if section.icon_label is not None:
        section.icon_label.hide()
    _HeaderHover(section)
