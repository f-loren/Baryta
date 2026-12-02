"""The steps of Develop under the column: Roll, then Tone, Color, Finish, Dust and Crop for each frame.
Next walks them and then opens the next frame in the strip; the strip shows only the frames Pick kept."""

from dataclasses import replace

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import hint_label, icon_button, icon_text, labeled_action
from negpy.desktop.view.styles.theme import THEME
from negpy.kernel.system.i18n import tr

CROP_TAB = "geometry"
STEPS = ("roll", "tone", "color", "finish", "retouch", CROP_TAB)
# The sections Copy from Previous takes: the Tone, Color and Finish tabs. Crop and dust stay per frame.
LOOK_SECTIONS = ("exposure", "lab", "toning", "altproc", "finish")


def step_names() -> dict:
    return {
        "roll": tr("Roll"),
        "tone": tr("Tone"),
        "color": tr("Color"),
        "finish": tr("Finish"),
        "retouch": tr("Retouch"),
        CROP_TAB: tr("Crop"),
    }


class DevelopSteps(QWidget):
    def __init__(self, right) -> None:
        super().__init__()
        self._right = right
        self._session = right.controller.session
        self._step = STEPS[1]
        self.back_btn = icon_button("fa5s.chevron-left", tr("Go back one step"))
        self.back_btn.clicked.connect(lambda: self.go(STEPS[max(0, STEPS.index(self._step) - 1)]))
        self.copy_btn = labeled_action(
            "fa5s.clone", tr("Copy from Previous"), tr("Give this frame the Tone, Color and Finish of the frame before it")
        )
        self.copy_btn.clicked.connect(self.copy_from_previous)
        self.position = hint_label()
        self.position.setWordWrap(False)
        self.next_btn = labeled_action(
            "fa5s.chevron-right", tr("Next"), tr("Go to the next step, and after Crop to the next frame"), primary=True
        )
        self.next_btn.clicked.connect(self.next)

        # Two rows: the column is too narrow for Copy from Previous beside the step and Next.
        rows = QVBoxLayout(self)
        rows.setContentsMargins(THEME.space_xl, THEME.space_md, THEME.space_xl, THEME.space_md)
        rows.setSpacing(THEME.space_sm)
        row = QHBoxLayout()
        row.setSpacing(THEME.space_sm)
        row.addWidget(self.back_btn)
        row.addWidget(self.position)
        row.addStretch(1)
        row.addWidget(self.next_btn)
        rows.addLayout(row)
        rows.addWidget(self.copy_btn)

        right.stack.currentChanged.connect(self._follow)
        right.crop_view.changed.connect(self._follow)
        self._session.files_changed.connect(self._sync)
        self._session.state_changed.connect(self._sync)
        self._sync()

    def go(self, step: str) -> None:
        right = self._right
        if step == CROP_TAB:
            right.crop_view.open()
        else:
            right.crop_view.close()
            right.show_tab_by_key(step)
            if step != "roll":
                right.develop_scroll.verticalScrollBar().setValue(0)
        self._step = step
        self._sync()

    def next(self) -> None:
        if self._step != CROP_TAB:
            self.go(STEPS[STEPS.index(self._step) + 1])
            return
        if self._is_last_frame():
            self._right.crop_view.close()
            self._right.show_tab_by_key("export")
            self._right.export_sidebar._set_export_scope("all", persist=False)
            return
        self._session.next_file()
        self.go(STEPS[1])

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
        """A tab or Crop opened by hand moves the steps there."""
        right = self._right
        key = CROP_TAB if right.crop_view.is_open else right._tab_keys[right._active_index]
        if key in STEPS:
            self._step = key
        self._sync()

    def _sync(self, *_args) -> None:
        names = step_names()
        i = STEPS.index(self._step)
        self.position.setText(tr("Step {n} of {count}", n=i + 1, count=len(STEPS)))
        self.back_btn.setEnabled(i > 0)
        self.copy_btn.setEnabled(self._step != "roll" and self._previous_frame() is not None)
        if self._step != CROP_TAB:
            label = tr("Next: {step}", step=names[STEPS[i + 1]])
        elif self._is_last_frame():
            label = tr("Export")
        else:
            label = tr("Next Frame")
        self.next_btn.setText(icon_text(label))
