"""Every color and size of Baryta's interface, for the Night and Day appearances.

A view reads ``T`` (the active appearance) and the size constants; it never writes a color or a size itself.
"""

from dataclasses import dataclass

from PyQt6.QtGui import QColor, QFont


@dataclass(frozen=True)
class Tokens:
    ink: QColor
    ink2: QColor
    ink3: QColor
    glass: QColor
    sheet: QColor
    stage: QColor
    ctl: QColor
    ctlh: QColor
    line: QColor
    sel: QColor
    ring: QColor
    accent: QColor
    accenth: QColor
    on_accent: QColor
    track: QColor
    well: QColor
    veil: QColor
    rail: QColor
    label: QColor
    field: QColor
    # The ground is the open frame in gray: brightness after a contrast of GROUND_CONTRAST.
    ground_brightness: float


def _rgba(r: int, g: int, b: int, a: float = 1.0) -> QColor:
    color = QColor(r, g, b)
    color.setAlphaF(a)
    return color


def _white(a: float) -> QColor:
    return _rgba(255, 255, 255, a)


def _hex(value: str) -> QColor:
    return QColor(value)


NIGHT = Tokens(
    ink=_hex("#ECEDEE"),
    ink2=_hex("#B4B7BB"),
    ink3=_hex("#989CA1"),
    glass=_rgba(22, 24, 26, 0.68),
    sheet=_rgba(30, 32, 34, 0.94),
    stage=_hex("#2A2B2C"),
    ctl=_white(0.08),
    ctlh=_white(0.14),
    line=_white(0.08),
    sel=_hex("#4A4D51"),
    ring=_hex("#F2F3F4"),
    accent=_hex("#E8A33C"),
    accenth=_hex("#F0B252"),
    on_accent=_hex("#1B1203"),
    track=_hex("#3B3E42"),
    well=_hex("#0E0F10"),
    veil=_rgba(0, 0, 0, 0.5),
    rail=_rgba(0, 0, 0, 0.25),
    label=_rgba(10, 10, 10, 0.7),
    field=_rgba(0, 0, 0, 0.3),
    ground_brightness=0.40,
)

DAY = Tokens(
    ink=_hex("#F3F4F5"),
    ink2=_hex("#C6C9CC"),
    ink3=_hex("#B0B3B7"),
    glass=_rgba(44, 46, 48, 0.62),
    sheet=_rgba(48, 50, 52, 0.95),
    stage=_hex("#47484A"),
    ctl=_white(0.11),
    ctlh=_white(0.18),
    line=_white(0.12),
    sel=_hex("#5E6165"),
    ring=NIGHT.ring,
    accent=NIGHT.accent,
    accenth=NIGHT.accenth,
    on_accent=NIGHT.on_accent,
    track=_hex("#5A5D61"),
    well=_hex("#1F2022"),
    veil=NIGHT.veil,
    rail=NIGHT.rail,
    label=NIGHT.label,
    field=NIGHT.field,
    ground_brightness=0.56,
)

T = NIGHT

GROUND_CONTRAST = 0.7
# The brightest ground gray: ink3 captions over the glass keep 4.5:1 over a white frame (tests/test_baryta_ui.py).
GROUND_CAP = 100
GROUND_BLUR_WIDTH = 24

# Type: a sheet or question title, a group, text and controls, captions.
FONT_TITLE = 26
FONT_GROUP = 18
FONT_BASE = 15
FONT_CAPTION = 13

SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL = 4, 8, 12, 16, 24
WINDOW_MARGIN = SPACE_M

RADIUS_PANEL = 16
RADIUS_FIELD = 10
RADIUS_CELL = 6

CONTROL_HEIGHT = 36
SEGMENT_HEIGHT = 32
SEGMENT_SMALL_HEIGHT = 28
TOP_BAR_HEIGHT = 56
ICON_SIZE = 20
FOLD_HEIGHT = 44
FOLD_ICON_SIZE = 16
SWITCH_WIDTH = 44
SWITCH_HEIGHT = 26
SWITCH_INSET = 3

TOP_BAR_THUMB = (48, 32)
RADIUS_THUMB = 4
QUESTION_BAR_HEIGHT = 72
QUESTION_CELL = (104, 60)
RADIUS_QUESTION = 12
QUESTION_ICON_SIZE = 18
PANEL_WIDTH = 380
HISTOGRAM_HEIGHT = 96
RADIUS_WELL = 8
SLIDER_ICON_SIZE = 16
SLIDER_TRACK = 6
SLIDER_KNOB = 20
SLIDER_NOTCH = (2, 14)
EDITED_DOT = 6
# The kit's square is 348; the panel's content width is 340, so the square takes that at most.
COLOR_SQUARE = 340
COLOR_SQUARE_MIN = 200
RADIUS_SQUARE = 14
COLOR_KNOB = 26

SHEET_WIDTH = 720
SHEET_TOP = 120
SHEET_PAD = SPACE_XL
FIELD_LABEL_WIDTH = 110
PROGRESS_HEIGHT = 6
TOAST_MS = 2600
TOAST_FADE_MS = 200


# The histogram keeps NegPy's channel colors (theme.channel_*_text), the tier that reads on a dark well.
CHANNEL_COLORS = (_hex("#FF6868"), _hex("#5ADC78"), _hex("#6398FF"))
# The color square's four corners of filtration: blue and yellow across, green and magenta up.
SQUARE_BLUE, SQUARE_YELLOW = _rgba(60, 110, 255, 0.75), _rgba(255, 205, 40, 0.75)
SQUARE_GREEN, SQUARE_MAGENTA = _rgba(40, 200, 100, 0.75), _rgba(225, 60, 200, 0.75)
SQUARE_GROUND = _hex("#5A5A5A")
# The line between two bands of a test strip, on the photo in either appearance.
BAND_EDGE = _rgba(0, 0, 0, 0.6)


def use(appearance: str) -> None:
    """Pick the appearance before the window builds: ``"day"`` or Night for anything else."""
    global T
    T = DAY if appearance == "day" else NIGHT


def font(size: int = FONT_BASE, bold: bool = False) -> QFont:
    f = QFont()
    f.setPixelSize(size)
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


def css(color: QColor) -> str:
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})"
