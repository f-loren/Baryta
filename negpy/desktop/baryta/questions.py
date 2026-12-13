"""The panels of Develop's questions beyond the two strips: Framing, Color, Paper, Cleanup and Dodging.

Each writes through NegPy's controller and arms NegPy's own canvas tools, so the photo keeps NegPy's gestures.
"""

from dataclasses import replace

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QKeyEvent, QLinearGradient, QMouseEvent, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import Pill, Segmented, Slider, Switch, label
from negpy.desktop.session import ToolMode
from negpy.features.exposure.analysis import RING_CC_PER_UNIT
from negpy.features.exposure.papers import effective_paper_profile
from negpy.features.geometry.models import AspectRatio
from negpy.features.process.path import RenderPath, is_mono, render_path
from negpy.kernel.system.i18n import tr

MINUS = "−"
# NegPy's Yellow and Magenta sliders run from -1 to 1; one step of the square is one color-correction unit.
FILTER_RANGE = 1.0
CC_STEP = 1 / RING_CC_PER_UNIT
REGIONS = (
    ("", tr("Whole Photo")),
    ("shadow_", tr("Shadows")),
    ("highlight_", tr("Highlights")),
)
RATIOS = (AspectRatio.FREE, AspectRatio.R_3_2, AspectRatio.R_5_4, AspectRatio.R_1_1)
DODGE_TOOLS = (
    (ToolMode.LOCAL_OVAL, tr("Oval"), "ph.circle-dashed", tr("Drag an oval on the photo around the area to lighten or darken")),
    (ToolMode.LOCAL_DRAW, tr("Draw"), "ph.pen-nib", tr("Click points around the area on the photo, then close the shape")),
    (
        ToolMode.LOCAL_GRADIENT,
        tr("Gradient"),
        "ph.circle-half-tilt",
        tr("Drag on the photo from where the effect is full to where it ends"),
    ),
)


def cc_text(value: float) -> str:
    cc = round(value * RING_CC_PER_UNIT)
    return f"+{cc}" if cc > 0 else f"{MINUS}{-cc}" if cc < 0 else "0"


def filters_text(yellow: float, magenta: float) -> str:
    return f"Y {cc_text(yellow)} · M {cc_text(magenta)}"


def filter_fields(prefix: str) -> tuple[str, str]:
    """The (yellow, magenta) fields of a region: the whole photo, the shadows or the highlights."""
    return (f"{prefix}yellow", f"{prefix}magenta") if prefix else ("wb_yellow", "wb_magenta")


def has_filters(config) -> bool:
    exposure = config.exposure
    return any(getattr(exposure, field) for prefix, _name in REGIONS for field in filter_fields(prefix))


def retouch_count(config) -> int:
    retouch = config.retouch
    return len(retouch.manual_dust_spots) + len(retouch.manual_heal_strokes) + len(retouch.scratch_lines)


def _hint(text: str = "") -> QWidget:
    hint = label(text, size=tk.FONT_CAPTION, color=tk.T.ink3)
    hint.setWordWrap(True)
    return hint


def _column(widget: QWidget) -> QVBoxLayout:
    body = QVBoxLayout(widget)
    body.setContentsMargins(0, 0, 0, 0)
    body.setSpacing(tk.SPACE_M)
    return body


def _tool(text: str, icon: str, tooltip: str) -> Pill:
    button = Pill(text, icon=icon)
    button.setCheckable(True)
    button.setToolTip(tooltip)
    return button


class ColorSquare(QWidget):
    """Yellow across, magenta up, neutral in the middle; the photo follows the point while it moves."""

    moved = pyqtSignal(float, float)
    committed = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.yellow = self.magenta = 0.0
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(tr("Yellow and magenta filters"))
        # A short window shrinks the square before the panel runs out of room; it stays square.
        self.setMinimumSize(tk.COLOR_SQUARE_MIN, tk.COLOR_SQUARE_MIN)
        self.setMaximumSize(tk.COLOR_SQUARE, tk.COLOR_SQUARE)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(tk.COLOR_SQUARE, tk.COLOR_SQUARE)

    def set_value(self, yellow: float, magenta: float) -> None:
        self.yellow, self.magenta = yellow, magenta
        self.setAccessibleDescription(filters_text(yellow, magenta))
        self.update()

    def _square(self) -> QRectF:
        side = min(self.width(), self.height())
        return QRectF((self.width() - side) / 2, 0, side, side)

    def _point(self) -> QPointF:
        rect = self._square()
        f = lambda v: (min(FILTER_RANGE, max(-FILTER_RANGE, v)) / FILTER_RANGE + 1) / 2  # noqa: E731
        return QPointF(rect.left() + rect.width() * f(self.yellow), rect.bottom() - rect.height() * f(self.magenta))

    @staticmethod
    def _snap(value: float) -> float:
        return min(FILTER_RANGE, max(-FILTER_RANGE, round(value / CC_STEP) * CC_STEP))

    def _drag(self, pos: QPointF) -> None:
        rect = self._square()
        yellow = self._snap(((pos.x() - rect.left()) / rect.width() * 2 - 1) * FILTER_RANGE)
        magenta = self._snap(((rect.bottom() - pos.y()) / rect.height() * 2 - 1) * FILTER_RANGE)
        if (yellow, magenta) != (self.yellow, self.magenta):
            self.set_value(yellow, magenta)
            self.moved.emit(yellow, magenta)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag(event.position())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._drag(event.position())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.committed.emit(self.yellow, self.magenta)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.set_value(0.0, 0.0)
        self.committed.emit(0.0, 0.0)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        step = {Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}.get(
            Qt.Key(event.key())
        )
        if step is None:
            super().keyPressEvent(event)
            return
        size = CC_STEP * (5 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)
        self.set_value(self._snap(self.yellow + step[0] * size), self._snap(self.magenta + step[1] * size))
        self.committed.emit(self.yellow, self.magenta)

    def paintEvent(self, event) -> None:  # noqa: N802
        t = tk.T
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self._square()
        clip = QPainterPath()
        clip.addRoundedRect(rect, tk.RADIUS_SQUARE, tk.RADIUS_SQUARE)
        p.save()
        p.setClipPath(clip)
        p.fillRect(rect, tk.SQUARE_GROUND)
        for start, end, low, high in (
            (rect.topLeft(), rect.topRight(), tk.SQUARE_BLUE, tk.SQUARE_YELLOW),
            (rect.bottomLeft(), rect.topLeft(), tk.SQUARE_GREEN, tk.SQUARE_MAGENTA),
        ):
            sweep = QLinearGradient(start, end)
            sweep.setColorAt(0, low)
            sweep.setColorAt(0.5, Qt.GlobalColor.transparent)
            sweep.setColorAt(1, high)
            p.fillRect(rect, sweep)
        dots = QColor(t.ring)
        dots.setAlphaF(0.55)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dots)
        cell = rect.width() / 13
        for i in range(13):
            for j in range(13):
                p.drawEllipse(QPointF(rect.left() + (i + 0.5) * cell, rect.top() + (j + 0.5) * cell), 1.3, 1.3)
        p.restore()
        p.setPen(QPen(t.ring, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect.center(), 5, 5)
        p.setFont(tk.font(tk.FONT_CAPTION, True))
        pad = tk.SPACE_M
        for text, align, box in (
            (tr("Blue"), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, rect.adjusted(pad, 0, 0, 0)),
            (tr("Yellow"), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, rect.adjusted(0, 0, -pad, 0)),
            (tr("Magenta"), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, rect.adjusted(0, pad, 0, 0)),
            (tr("Green"), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, rect.adjusted(0, 0, 0, -pad)),
        ):
            p.setPen(t.well)
            p.drawText(box.translated(0, 1), align, text)
            p.setPen(t.ring)
            p.drawText(box, align, text)
        knob = self._point()
        r = tk.COLOR_KNOB / 2
        p.setPen(QPen(t.well, 2))
        p.setBrush(t.ring)
        p.drawEllipse(knob, r, r)
        if self.hasFocus():
            p.setPen(QPen(t.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(knob, r + 4, r + 4)
        p.end()


class ColorBody(QWidget):
    """The square over the filters of one region; black-and-white film has none."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        body = _column(self)
        self.square = ColorSquare()
        self.square.setToolTip(tr("Drag the point toward the color the photo needs more of."))
        self.region = Segmented([(prefix, name, "") for prefix, name in REGIONS], small=True)
        self.region.setToolTip(tr("Choose where the filters act: the whole photo, only its shadows or only its highlights."))
        self.hint = _hint()
        for widget in (self.square, self.region, self.hint):
            body.addWidget(widget)
        self.square.moved.connect(lambda y, m: self._write(y, m, persist=False))
        self.square.committed.connect(lambda y, m: self._write(y, m, persist=True))
        self.region.changed.connect(lambda _prefix: self.sync())

    def _write(self, yellow: float, magenta: float, persist: bool) -> None:
        config = self.controller.state.config
        fy, fm = filter_fields(self.region.value())
        self.controller.apply_config(replace(config, exposure=replace(config.exposure, **{fy: yellow, fm: magenta})), persist=persist)

    def sync(self) -> None:
        config = self.controller.state.config
        mono = is_mono(config.process)
        for widget in (self.square, self.region):
            widget.setVisible(not mono)
        if mono:
            self.hint.setText(tr("Black-and-white film prints without color filters. Its lens filter is in the Laboratory."))
            return
        fy, fm = filter_fields(self.region.value())
        yellow, magenta = getattr(config.exposure, fy), getattr(config.exposure, fm)
        self.square.set_value(yellow, magenta)
        self.hint.setText(tr("{value}, added to the neutral measured for this photo in the middle.", value=filters_text(yellow, magenta)))


class PaperBody(QWidget):
    """The paper of the band chosen on the strip, by its full name."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        body = _column(self)
        self.paper = label(bold=True)
        self.hint = _hint()
        body.addWidget(self.paper)
        body.addWidget(self.hint)

    def sync(self) -> None:
        config = self.controller.state.config
        paper = effective_paper_profile(config.exposure.paper_profile, config.process.process_mode)
        self.paper.setText(tr(paper.label))
        if render_path(config.process) is not RenderPath.PRINT:
            self.hint.setText(tr("A slide or a positive prints without a paper."))
        else:
            self.hint.setText(tr("Toning and lith are in the Laboratory."))


class FramingBody(QWidget):
    """The print's shape, the crop drawn on the photo and NegPy's Auto Crop."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        body = _column(self)
        self.ratio = Segmented([(ratio, tr(ratio.value) if ratio is AspectRatio.FREE else ratio.value, "") for ratio in RATIOS], small=True)
        self.ratio.setToolTip(tr("Choose the shape of the print. Free keeps the crop you draw."))
        row = QHBoxLayout()
        row.setSpacing(tk.SPACE_S)
        self.crop = _tool(tr("Crop"), "ph.crop", tr("Drag on the photo to draw the crop, then drag its corners to change it"))
        self.auto = Pill(tr("Auto Crop"), icon="ph.magic-wand")
        self.auto.setToolTip(tr("Find the edge of the photo inside the scan and crop to it"))
        row.addWidget(self.crop)
        row.addWidget(self.auto)
        row.addStretch(1)
        body.addWidget(self.ratio)
        body.addLayout(row)
        body.addWidget(_hint(tr("Drag on the photo to draw the crop. Double-click inside it to keep it.")))
        self.ratio.changed.connect(lambda ratio: controller.set_crop_ratio(ratio))
        self.crop.clicked.connect(lambda on: controller.set_active_tool(ToolMode.CROP_MANUAL if on else ToolMode.NONE))
        self.auto.clicked.connect(controller.apply_auto_crop)

    def sync(self) -> None:
        self.ratio.set_value(self.controller.state.config.geometry.autocrop_ratio)
        self.crop.setChecked(self.controller.state.active_tool == ToolMode.CROP_MANUAL)


class CleanupBody(QWidget):
    """Dust found by itself, and specks removed one click at a time on the photo."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        body = _column(self)
        self.auto = Switch(tr("Auto Dust"))
        self.auto.setToolTip(tr("Find and remove the dust of the scan by itself."))
        row = QHBoxLayout()
        row.setSpacing(tk.SPACE_S)
        self.pick = _tool(tr("Remove Specks"), "ph.eraser", tr("Click a speck of dust on the photo to remove it"))
        self.clear = Pill(tr("Clear All…"))
        self.clear.setToolTip(tr("Put back every speck you removed by hand on this photo"))
        row.addWidget(self.pick)
        row.addWidget(self.clear)
        row.addStretch(1)
        self.count = _hint()
        body.addWidget(self.auto)
        body.addLayout(row)
        body.addWidget(self.count)
        self.auto.clicked.connect(self._auto)
        self.pick.clicked.connect(lambda on: controller.set_active_tool(ToolMode.DUST_PICK if on else ToolMode.NONE))
        self.clear.clicked.connect(controller.clear_retouch)

    def _auto(self, on: bool) -> None:
        config = self.controller.state.config
        self.controller.apply_config(replace(config, retouch=replace(config.retouch, dust_remove=on)), persist=True)

    def sync(self) -> None:
        config = self.controller.state.config
        self.auto.setChecked(config.retouch.dust_remove)
        self.pick.setChecked(self.controller.state.active_tool == ToolMode.DUST_PICK)
        count = retouch_count(config)
        self.clear.setEnabled(count > 0)
        self.count.setText(tr("{n} removed by hand.", n=count) if count else tr("A click on a speck removes it."))


class DodgingBody(QWidget):
    """Areas drawn on the photo, each printed lighter or darker, as under the enlarger with a card."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        body = _column(self)
        row = QHBoxLayout()
        row.setSpacing(tk.SPACE_S)
        self.tools: dict[ToolMode, Pill] = {}
        for mode, name, icon, tooltip in DODGE_TOOLS:
            button = _tool(name, icon, tooltip)
            button.clicked.connect(lambda on, m=mode: controller.set_active_tool(m if on else ToolMode.NONE))
            self.tools[mode] = button
            row.addWidget(button)
        row.addStretch(1)
        body.addLayout(row)
        # Darkroom-signed like NegPy's Burn: positive is darker, so the inverted track grows lighter to the right.
        self.burn = Slider(tr("Burn"), "ph.sun-dim", -2.0, 2.0, step=0.05, text=lambda v: f"{v:+.2f} st".replace("-", MINUS), inverted=True)
        self.burn.setToolTip(tr("Move it right to lighten the chosen area, left to darken it."))
        body.addWidget(self.burn)
        actions = QHBoxLayout()
        actions.setSpacing(tk.SPACE_S)
        self.delete = Pill(tr("Delete Area…"))
        self.delete.setToolTip(tr("Delete the chosen area"))
        self.clear = Pill(tr("Clear All"))
        self.clear.setToolTip(tr("Delete every area of this photo"))
        actions.addWidget(self.delete)
        actions.addWidget(self.clear)
        actions.addStretch(1)
        body.addLayout(actions)
        self.hint = _hint()
        body.addWidget(self.hint)
        self.burn.moved.connect(lambda v: controller.update_selected_local_mask(persist=False, readback_metrics=False, stops=v))
        self.burn.committed.connect(lambda v: controller.update_selected_local_mask(persist=True, stops=v))
        self.delete.clicked.connect(lambda: controller.delete_local_mask(controller.state.local_selected_mask))
        self.clear.clicked.connect(self._clear)

    def _clear(self) -> None:
        self.controller.session.reset_section("local")
        self.controller.request_render()

    def sync(self) -> None:
        state = self.controller.state
        for mode, button in self.tools.items():
            button.setChecked(state.active_tool == mode)
        masks = state.config.local.masks
        chosen = state.local_selected_mask if 0 <= state.local_selected_mask < len(masks) else -1
        self.burn.setEnabled(chosen >= 0)
        self.burn.set_value(masks[chosen].stops if chosen >= 0 else 0.0, 0.0)
        self.delete.setEnabled(chosen >= 0)
        self.clear.setEnabled(bool(masks))
        # With no area the panel's own help line already says what to do.
        self.hint.setVisible(bool(masks))
        if not masks:
            self.hint.setText("")
        elif chosen < 0:
            self.hint.setText(tr("Click an area on the photo to choose it."))
        else:
            self.hint.setText(tr("Area {n} of {total}.", n=chosen + 1, total=len(masks)))
