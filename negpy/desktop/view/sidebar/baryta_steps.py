"""The steps of Develop under the column: the Tone, Color, Finish and Dust tabs of each frame.
Next walks them and then opens the next frame in the strip; the strip shows only the frames Pick kept."""

from dataclasses import replace

from PyQt6.QtWidgets import QHBoxLayout, QWidget

from negpy.desktop.view.styles.templates import icon_text, labeled_action
from negpy.desktop.view.styles.theme import THEME
from negpy.kernel.system.i18n import tr

STEPS = ("tone", "color", "finish", "retouch")
# The sections Copy from Previous takes: the Tone, Color and Finish tabs. Crop and dust stay per frame.
LOOK_SECTIONS = ("exposure", "lab", "toning", "altproc", "finish")


def step_names() -> dict:
    return {"tone": tr("Tone"), "color": tr("Color"), "finish": tr("Finish"), "retouch": tr("Retouch")}


class DevelopSteps(QWidget):
    """Back, or Copy from Previous on the first tab, and Next. Over the Roll sheet or Crop, Next goes to Tone."""

    def __init__(self, right, steps: tuple[str, ...] = STEPS) -> None:
        super().__init__()
        self._right = right
        self._steps = steps
        self._session = right.controller.session
        self._step = steps[0]
        self.back_btn = labeled_action("fa5s.chevron-left", tr("Back"), tr("Go back one step"))
        self.back_btn.clicked.connect(lambda: self.go(self._steps[max(0, self._steps.index(self._step) - 1)]))
        self.copy_btn = labeled_action(
            "fa5s.clone", tr("Copy from Previous"), tr("Give this frame the Tone, Color and Finish of the frame before it")
        )
        self.copy_btn.clicked.connect(self.copy_from_previous)
        self.next_btn = labeled_action(
            "fa5s.chevron-right", tr("Next"), tr("Go to the next step, and after the last step to the next frame"), primary=True
        )
        self.next_btn.clicked.connect(self.next)

        row = QHBoxLayout(self)
        row.setContentsMargins(THEME.space_xl, THEME.space_md, THEME.space_xl, THEME.space_md)
        row.setSpacing(THEME.space_sm)
        row.addWidget(self.back_btn)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        row.addWidget(self.next_btn)

        right.stack.currentChanged.connect(self._follow)
        right.crop_view.changed.connect(self._follow)
        right.roll_sheet.changed.connect(self._follow)
        self._session.files_changed.connect(self._sync)
        self._session.state_changed.connect(self._sync)
        self._sync()

    def _aside(self) -> bool:
        return self._right.crop_view.is_open or self._right.roll_sheet.is_open

    def go(self, step: str) -> None:
        right = self._right
        right.crop_view.close()
        right.roll_sheet.close()
        right.show_tab_by_key(step)
        right.develop_scroll.verticalScrollBar().setValue(0)
        self._step = step
        self._sync()

    def next(self) -> None:
        if self._aside():
            self.go(self._steps[0])
            return
        if self._step != self._steps[-1]:
            self.go(self._steps[self._steps.index(self._step) + 1])
            return
        if self._is_last_frame():
            self._right.show_tab_by_key("export")
            self._right.export_sidebar._set_export_scope("all", persist=False)
            return
        self._session.next_file()
        self.go(self._steps[0])

    def copy_from_previous(self) -> None:
        previous = self._previous_frame()
        if previous is None:
            return
        source = self._session.config_for_asset(previous)
        before = self._session.state.config
        self._session.update_config(replace(before, **{s: getattr(source, s) for s in LOOK_SECTIONS}), persist=True)
        self._session.relock_diverged_cards(before)

    def _previous_frame(self):
        model, state = self._session.asset_model, self._session.state
        row = model.actual_to_display(state.selected_file_idx)
        return state.uploaded_files[model.display_to_actual(row - 1)] if row > 0 else None

    def _is_last_frame(self) -> bool:
        model = self._session.asset_model
        return model.actual_to_display(self._session.state.selected_file_idx) >= model.rowCount() - 1

    def _follow(self, *_args) -> None:
        """A tab opened by hand moves the steps there."""
        key = self._right._tab_keys[self._right._active_index]
        if key in self._steps:
            self._step = key
        self._sync()

    def _sync(self, *_args) -> None:
        aside = self._aside()
        first = self._step == self._steps[0]
        self.back_btn.setVisible(not aside and not first)
        self.copy_btn.setVisible(not aside and first)
        self.copy_btn.setEnabled(self._previous_frame() is not None)
        if aside:
            label = tr("Next: {step}", step=step_names()[self._steps[0]])
        elif self._step != self._steps[-1]:
            label = tr("Next: {step}", step=step_names()[self._steps[self._steps.index(self._step) + 1]])
        elif self._is_last_frame():
            label = tr("Export")
        else:
            label = tr("Next Photo")
        self.next_btn.setText(icon_text(label))
