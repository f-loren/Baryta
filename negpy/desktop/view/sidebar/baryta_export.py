"""Export as three choices: for screens, for printing, for the archive. Each one writes the File tab's
form; NegPy's whole form stays under More Options, and Custom shows while the form matches none."""

from negpy.desktop.view.styles.templates import hint_label
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.fold import group_fold
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice
from negpy.domain.models import ColorSpace, ExportFormat, ExportResolutionMode
from negpy.kernel.system.i18n import tr

LONG_EDGE_FOR_SCREENS = 2048
_FULL_TIFF = {
    "export_fmt": ExportFormat.TIFF.value,
    "export_bit_depth": 16,
    "export_resolution_mode": ExportResolutionMode.ORIGINAL.value,
    "export_color_space": ColorSpace.ADOBE_RGB.value,
    "icc_output_path": None,
}
CHOICES = {
    "screens": {
        "export_fmt": ExportFormat.JPEG.value,
        "export_resolution_mode": ExportResolutionMode.TARGET_PX.value,
        "export_target_long_edge_px": LONG_EDGE_FOR_SCREENS,
        "export_color_space": ColorSpace.SRGB.value,
        "icc_output_path": None,
    },
    "printing": _FULL_TIFF,
    "archive": _FULL_TIFF,
}
KEYS = (*CHOICES, "custom")


def _notes() -> dict:
    return {
        "screens": tr("A JPEG, {px} px on the long side, in sRGB.", px=LONG_EDGE_FOR_SCREENS),
        "printing": tr("A 16-bit TIFF at full size, in Adobe RGB."),
        "archive": tr("A 16-bit TIFF at full size, in Adobe RGB, with the edit file beside it."),
        "custom": tr("Your own settings, under More Options."),
    }


def matching_choice(values: dict, sidecars: bool) -> str:
    """The choice the form's values match, or custom."""
    for key, wanted in CHOICES.items():
        if all(values.get(k) == v for k, v in wanted.items()) and (key != "printing" or not sidecars) and (key != "archive" or sidecars):
            return key
    return "custom"


def export_choices(right) -> None:
    sidebar = right.export_sidebar
    form, body = sidebar.form, sidebar._body
    choice = SegmentedChoice(
        (
            ("mdi6.monitor", tr("Screen")),
            ("mdi6.printer-outline", tr("Printer")),
            ("mdi6.archive-outline", tr("Archive")),
            ("fa5s.sliders-h", tr("Custom")),
        ),
        tr("What the export is for: screens, printing or the archive"),
        data=KEYS,
        icon_only=(3,),
    )
    note = hint_label()

    items = []
    while body.count():
        item = body.takeAt(0)
        if item.widget() is not None or item.layout() is not None:
            items.append(item.widget() or item.layout())
    header, fold = group_fold("baryta_export_more", tr("More Options"), *items)
    fold.bind(sidebar.controller.session.repo)
    fold.content.layout().setSpacing(THEME.space_lg)
    body.addWidget(choice)
    body.addWidget(note)
    body.addLayout(header)
    body.addWidget(fold)
    body.addStretch()

    def follow() -> None:
        key = matching_choice(form.values(), sidebar.sidecars_enabled_btn.isChecked())
        choice.blockSignals(True)
        choice.setCurrentIndex(KEYS.index(key))
        choice.blockSignals(False)
        note.setText(_notes()[key])

    def choose(index: int) -> None:
        key = KEYS[index]
        if key == "custom":
            # Custom opens the settings; it stays chosen until they change.
            fold.set_open(True)
            note.setText(_notes()[key])
            return
        form.load({**form.values(), **CHOICES[key]})
        sidebar.sidecars_enabled_btn.setChecked(key == "archive")
        form.changed.emit()
        follow()

    choice.currentChanged.connect(choose)
    form.changed.connect(follow)
    sidebar.sidecars_enabled_btn.toggled.connect(lambda _on: follow())
    follow()
