"""Develop: the selection one photo at a time, each answered question by question on the photo itself."""

from dataclasses import dataclass, replace
from types import MethodType
from typing import Callable, Optional

import numpy as np
from PyQt6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QMouseEvent, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractSlider, QApplication, QHBoxLayout, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from negpy.desktop.auto_sliders import shown_values, stored_value
from negpy.desktop.baryta import keys, tokens as tk
from negpy.desktop.baryta.kit import Glass, Pill, PillRow, Segmented, Slider, icon_pixmap, label, text_width
from negpy.desktop.baryta.motion import blend
from negpy.desktop.baryta.proof import (
    DENSITY,
    GRADE,
    PAPER,
    ProofPrinter,
    StripView,
    band_text,
    density_text,
    grade_text,
    ladder,
    nearest_band,
    paper_name,
)
from negpy.desktop.baryta.questions import (
    CleanupBody,
    ColorBody,
    ColorSquare,
    DodgingBody,
    FramingBody,
    PaperBody,
    filters_text,
    has_filters,
    retouch_count,
)
from negpy.desktop.session import RETOUCH_TOOLS, ToolMode
from negpy.desktop.settings_catalog import all_rows
from negpy.features.exposure.analysis import output_histogram
from negpy.features.exposure.auto_sliders import NEUTRAL
from negpy.features.exposure.models import EXPOSURE_CONSTANTS
from negpy.features.exposure.papers import DEFAULT_PROFILE_KEY, effective_paper_profile
from negpy.features.geometry.logic import has_manual_crop
from negpy.features.geometry.models import AspectRatio
from negpy.features.process.path import RenderPath, render_path
from negpy.kernel.system.config import DEFAULT_WORKSPACE_CONFIG
from negpy.kernel.system.i18n import tr
from negpy.services.assets.thumbnails import asset_thumbnail_key

DENSITY_RANGE = (0.0, 2.0)
GRADE_RANGE = (float(EXPOSURE_CONSTANTS["iso_r_min"]), float(EXPOSURE_CONSTANTS["iso_r_max"]))
# Paste carries the look of a print and leaves what belongs to one frame: its crop, its areas and its specks.
PASTE_SECTIONS = ("exposure", "lab", "toning", "altproc", "finish", "retouch")


def paste_rows() -> list:
    """NegPy's copyable rows that Paste and Like Previous write: the bounds stay each photo's own, so values land on its neutral."""
    return [row for row in all_rows() if row.section in PASTE_SECTIONS]


@dataclass(frozen=True)
class Question:
    """One cell of the question bar and its panel. ``field`` names the strip the photo becomes; ``walk`` puts it on Next's way."""

    key: str
    icon: str
    name: str
    help: str
    answer: Callable[[object, dict], str]
    changed: Callable[[object], bool]
    field: Optional[str] = None
    walk: bool = True


def _ratio_text(config, _shown) -> str:
    ratio = config.geometry.autocrop_ratio
    return tr(ratio.value) if ratio in (AspectRatio.FREE, AspectRatio.ORIGINAL) else str(ratio.value)


def _count_text(count: int, auto: bool = False) -> str:
    if auto:
        return tr("Auto") + (f" · {count}" if count else "")
    return str(count) if count else tr("None")


def _shown(config, shown: dict, field: str) -> float:
    return shown.get(field, getattr(config.exposure, field))


CHOOSE_BAND = tr("Which band is right? Click it on the print.")

QUESTIONS = (
    Question(
        "framing",
        "ph.crop",
        tr("Framing"),
        tr("What shape is the print? Choose it, or crop on the photo."),
        _ratio_text,
        lambda c: has_manual_crop(c.geometry) or c.geometry.autocrop_ratio != DEFAULT_WORKSPACE_CONFIG.geometry.autocrop_ratio,
        walk=False,
    ),
    Question(
        "density",
        "ph.sun",
        tr("Density"),
        CHOOSE_BAND,
        lambda c, s: density_text(_shown(c, s, DENSITY)),
        lambda c: abs(c.exposure.density - NEUTRAL[DENSITY]) > 1e-6,
        DENSITY,
    ),
    Question(
        "contrast",
        "ph.circle-half",
        tr("Contrast"),
        CHOOSE_BAND,
        lambda c, s: grade_text(_shown(c, s, GRADE)),
        lambda c: abs(c.exposure.grade - NEUTRAL[GRADE]) > 1e-6,
        GRADE,
    ),
    Question(
        "color",
        "ph.drop",
        tr("Color"),
        tr("Drag the point: the photo changes while it moves."),
        lambda c, _s: filters_text(c.exposure.wb_yellow, c.exposure.wb_magenta),
        has_filters,
    ),
    Question(
        "paper",
        "ph.file",
        tr("Paper"),
        tr("Which paper is right? Click its band on the print."),
        lambda c, _s: paper_name(effective_paper_profile(c.exposure.paper_profile, c.process.process_mode)),
        lambda c: c.exposure.paper_profile != DEFAULT_PROFILE_KEY,
        PAPER,
    ),
    Question(
        "cleanup",
        "ph.eraser",
        tr("Cleanup"),
        tr("Remove the dust of the scan."),
        lambda c, _s: _count_text(retouch_count(c), c.retouch.dust_remove),
        lambda c: c.retouch.dust_remove or retouch_count(c) > 0,
    ),
    Question(
        "dodging",
        "ph.hand-palm",
        tr("Dodging"),
        tr("Draw an area on the photo, then print it lighter or darker."),
        lambda c, _s: _count_text(len(c.local.masks)),
        lambda c: bool(c.local.masks),
    ),
)


FIRST_QUESTION = next(q for q in QUESTIONS if q.walk)


def next_step(questions, open_key: str, photo: int, photos: int) -> Optional[tuple[str, int]]:
    """Next answers the next question on the way, then the first one on the next photo; None after the last."""
    ready = [q.key for q in questions if q.walk]
    later = ready[ready.index(open_key) + 1 :] if open_key in ready else ready
    if later:
        return later[0], photo
    return (ready[0], photo + 1) if photo + 1 < photos else None


class QuestionCell(Pill):
    """Icon, name and the written answer; the open question takes the selection gray, an edited one the amber dot."""

    def __init__(self, question: Question, parent=None):
        super().__init__(question.name, kind="segment", parent=parent)
        self.question = question
        self.answer = ""
        self.edited = False
        self.setFixedSize(*tk.QUESTION_CELL)

    def set_answer(self, answer: str, edited: bool) -> None:
        self.answer, self.edited = answer, edited
        self.setAccessibleDescription(answer)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(*tk.QUESTION_CELL)

    def paintEvent(self, event) -> None:  # noqa: N802
        t = tk.T
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        rect = QRectF(self.rect())
        fill = t.sel if self.isChecked() else blend(None, t.ctl, self._hover.value if self.isEnabled() else 0.0)
        if fill is not None:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(rect, tk.RADIUS_QUESTION, tk.RADIUS_QUESTION)
        if self.hasFocus():
            p.setPen(QPen(t.ring, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), tk.RADIUS_QUESTION - 1, tk.RADIUS_QUESTION - 1)
        size = tk.QUESTION_ICON_SIZE
        top = tk.SPACE_S - 2
        p.drawPixmap(int((rect.width() - size) / 2), top, icon_pixmap(self.question.icon, t.ink if self.isChecked() else t.ink2, size))
        line = (rect.height() - top - size) / 2
        name_font = tk.font(tk.FONT_CAPTION, True)
        p.setFont(name_font)
        p.setPen(t.ink)
        name_rect = QRectF(0, top + size, rect.width(), line)
        p.drawText(name_rect, Qt.AlignmentFlag.AlignCenter, self.question.name)
        if self.edited:
            name_w = text_width(self.question.name, tk.FONT_CAPTION, True)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t.accent)
            dot = tk.EDITED_DOT
            p.drawEllipse(QRectF((rect.width() + name_w) / 2 + 3, name_rect.center().y() - dot / 2, dot, dot))
        p.setFont(tk.font(tk.FONT_CAPTION))
        p.setPen(t.ink2)
        answer = p.fontMetrics().elidedText(self.answer or "—", Qt.TextElideMode.ElideRight, int(rect.width()) - tk.SPACE_S)
        p.drawText(QRectF(0, top + size + line, rect.width(), line), Qt.AlignmentFlag.AlignCenter, answer)
        p.end()


class QuestionBar(Glass):
    """The questions of a photo under it, each with its answer, and Next."""

    opened = pyqtSignal(str)

    def __init__(self, questions=QUESTIONS, parent=None):
        super().__init__(parent)
        self.setFixedHeight(tk.QUESTION_BAR_HEIGHT)
        row = QHBoxLayout(self)
        row.setContentsMargins(tk.SPACE_S - 2, tk.SPACE_S - 2, tk.SPACE_M, tk.SPACE_S - 2)
        row.setSpacing(tk.SPACE_XS)
        self.cells: dict[str, QuestionCell] = {}
        for question in questions:
            cell = QuestionCell(question)
            cell.clicked.connect(lambda _on=False, key=question.key: self.opened.emit(key))
            self.cells[question.key] = cell
            row.addWidget(cell)
        row.addSpacing(tk.SPACE_S)
        rule = QWidget()
        rule.setFixedSize(1, tk.CONTROL_HEIGHT)
        rule.setStyleSheet(f"background: {tk.css(tk.T.line)};")
        row.addWidget(rule)
        row.addSpacing(tk.SPACE_S)
        self.next = Pill(tr("Next"), kind="primary")
        self.next.setToolTip(tr("Go to the next question, then to the next photo"))
        # As wide as its longest label, so the bar does not shift sideways from one question to the next.
        labels = [tr("Next"), tr("Next: photo {n}", n=888)] + [tr("Next: {step}", step=q.name) for q in questions]
        widths = []
        for text in labels:
            self.next.setText(text)
            widths.append(self.next.sizeHint().width())
        self.next.setText(tr("Next"))
        self.next.setFixedWidth(max(widths))
        row.addWidget(self.next)

    def open(self, key: str) -> None:
        for cell_key, cell in self.cells.items():
            cell.setChecked(cell_key == key)

    def show_next(self, step: Optional[tuple[str, int]], photo: int) -> None:
        """Next names where it goes: the next question, or the next photo."""
        if step is None:
            text = tr("Next")
        elif step[1] != photo:
            text = tr("Next: photo {n}", n=step[1] + 1)
        else:
            text = tr("Next: {step}", step=self.cells[step[0]].question.name)
        self.next.setText(text)
        self.next.setAccessibleName(text)
        self.next.updateGeometry()

    def show_answers(self, config, shown: dict) -> None:
        for cell in self.cells.values():
            cell.set_answer(cell.question.answer(config, shown), cell.question.changed(config))


class QuestionPanel(Glass):
    """The open question: its title, a line of help, its controls, then Copy, Paste and Like Previous."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        body = QVBoxLayout(self)
        body.setContentsMargins(tk.SPACE_L + 4, tk.SPACE_L + 2, tk.SPACE_L + 4, tk.SPACE_L + 4)
        body.setSpacing(tk.SPACE_S)
        self.title = label(size=tk.FONT_TITLE, bold=True)
        self.help = label(color=tk.T.ink2)
        self.help.setWordWrap(True)
        self.view = Segmented([(True, tr("Strip"), ""), (False, tr("Whole Photo"), "")], small=True)
        self.view.setToolTip(tr("Show the test strip or the whole photo"))
        body.addWidget(self.title)
        body.addWidget(self.help)
        body.addWidget(self.view)
        body.addSpacing(tk.SPACE_XS)
        self.sliders = {
            DENSITY: Slider(tr("Print Density"), "ph.sun", *DENSITY_RANGE, step=0.01, text=density_text, inverted=True),
            GRADE: Slider(tr("Paper grade"), "ph.circle-half", *GRADE_RANGE, step=1.0, text=grade_text, inverted=True),
        }
        self.sliders[DENSITY].setToolTip(tr("How light or dark the print is: move it right for a lighter print."))
        self.sliders[GRADE].setToolTip(tr("How hard the paper prints: move it right for more contrast."))
        self.bodies: dict[str, QWidget] = {
            "framing": FramingBody(controller),
            "density": self.sliders[DENSITY],
            "contrast": self.sliders[GRADE],
            "color": ColorBody(controller),
            "paper": PaperBody(controller),
            "cleanup": CleanupBody(controller),
            "dodging": DodgingBody(controller),
        }
        for widget in self.bodies.values():
            body.addWidget(widget)
        self.hint = label(size=tk.FONT_CAPTION, color=tk.T.ink2)
        self.hint.setWordWrap(True)
        body.addWidget(self.hint)
        body.addSpacing(tk.SPACE_S)
        rule = QWidget()
        rule.setFixedHeight(1)
        rule.setStyleSheet(f"background: {tk.css(tk.T.line)};")
        body.addWidget(rule)
        body.addSpacing(tk.SPACE_XS)
        self.copy = Pill(tr("Copy"))
        self.copy.setToolTip(tr("Copy the settings of this photo"))
        self.paste = Pill(tr("Paste"))
        self.paste.setToolTip(tr("Paste the copied settings on this photo, added to its own neutral"))
        self.previous = Pill(tr("Like Previous"), kind="flat")
        self.previous.setToolTip(tr("Give this photo the settings of the photo before it in the selection"))
        body.addLayout(PillRow(self.copy, self.paste, self.previous))
        self.setFixedWidth(tk.PANEL_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)

    def show_question(self, question: Question) -> None:
        self.title.setText(question.name)
        self.help.setText(question.help)
        # Hide before showing: two bodies at once ask for more height than the window has, and the window grows.
        for key, widget in self.bodies.items():
            if key != question.key:
                widget.hide()
        self.bodies[question.key].show()
        self.hint.setVisible(question.field in (DENSITY, GRADE))
        self.view.setVisible(question.field is not None)

    def sync(self) -> None:
        for widget in self.bodies.values():
            if not widget.isHidden() and hasattr(widget, "sync"):
                widget.sync()


class Easel(QWidget):
    """The opaque stage gray the photo lies on; the question panel and the histogram float over it."""

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tk.T.stage)
        p.drawRoundedRect(QRectF(self.rect()), tk.RADIUS_PANEL, tk.RADIUS_PANEL)
        p.end()


def draw_tag(p: QPainter, area: QRectF, text: str) -> None:
    """A view's name on the photo's top left corner, as the Negative and Before views show it."""
    p.save()
    p.setFont(tk.font(tk.FONT_CAPTION, True))
    fm = p.fontMetrics()
    w, h = text_width(text, tk.FONT_CAPTION, True) + 2 * tk.SPACE_M, fm.height() + tk.SPACE_S
    tag = QRectF(area.left() + tk.SPACE_M, area.top() + tk.SPACE_M, w, h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(tk.T.label)
    p.drawRoundedRect(tag, h / 2, h / 2)
    p.setPen(tk.T.ink)
    p.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)
    p.restore()


class Histogram(Glass):
    """The print's histogram: RGB filled, luminance as a line, on a dark well with no grid."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.bins: Optional[np.ndarray] = None
        self.setFixedSize(tk.PANEL_WIDTH, tk.HISTOGRAM_HEIGHT)
        self.setAccessibleName(tr("Histogram"))

    def set_bins(self, bins: Optional[np.ndarray]) -> None:
        self.bins = bins
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        well = QRectF(self.rect()).adjusted(tk.SPACE_S, tk.SPACE_S, -tk.SPACE_S, -tk.SPACE_S)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tk.T.well)
        p.drawRoundedRect(well, tk.RADIUS_WELL, tk.RADIUS_WELL)
        if self.bins is not None:
            plot = well.adjusted(tk.SPACE_XS, tk.SPACE_S, -tk.SPACE_XS, -tk.SPACE_XS)
            # The extreme bins hold the clipped pixels; scaling to them would flatten the rest.
            peak = float(self.bins[:, 1:-1].max()) or 1.0
            for channel, color in enumerate(tk.CHANNEL_COLORS):
                fill = QColor(color)
                fill.setAlphaF(0.45)
                p.setBrush(fill)
                p.drawPath(self._curve(plot, self.bins[channel] / peak, closed=True))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(tk.T.ink2, 1.2))
            p.drawPath(self._curve(plot, self.bins[3] / peak, closed=False))
        p.end()

    @staticmethod
    def _curve(rect: QRectF, values: np.ndarray, closed: bool) -> QPainterPath:
        n = len(values)
        path = QPainterPath(QPointF(rect.left(), rect.bottom()))
        for i, v in enumerate(values):
            path.lineTo(rect.left() + rect.width() * i / (n - 1), rect.bottom() - rect.height() * min(1.0, float(v)))
        if closed:
            path.lineTo(rect.right(), rect.bottom())
            path.closeSubpath()
        return path


class SelectionStrip(QWidget):
    """The selection as small prints in the top bar: the open one outlined, the others dimmed. A click opens one."""

    picked = pyqtSignal(int)

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.frames: list[int] = []
        self.current = 0
        self.setFixedHeight(tk.TOP_BAR_THUMB[1] + 4)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(tk.TOP_BAR_THUMB[0] + 4)
        self.setAccessibleName(tr("Selection"))

    def sizeHint(self) -> QSize:  # noqa: N802
        n = max(1, len(self.frames))
        return QSize(n * (tk.TOP_BAR_THUMB[0] + tk.SPACE_XS) - tk.SPACE_XS + 4, self.height())

    def show_frames(self, frames: list[int], current: int) -> None:
        if len(frames) != len(self.frames):
            self.updateGeometry()
        self.frames, self.current = frames, current
        self.update()

    def _window(self) -> range:
        """The prints that fit, centered on the open one."""
        w = tk.TOP_BAR_THUMB[0] + tk.SPACE_XS
        fit = max(1, (self.width() + tk.SPACE_XS) // w)
        start = min(max(0, self.current - fit // 2), max(0, len(self.frames) - fit))
        return range(start, min(len(self.frames), start + fit))

    def _rect(self, slot: int) -> QRectF:
        w, h = tk.TOP_BAR_THUMB
        return QRectF(2 + slot * (w + tk.SPACE_XS), 2, w, h)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        for slot, i in enumerate(self._window()):
            if self._rect(slot).contains(event.position()):
                self.picked.emit(i)
                return

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        files = self.controller.state.uploaded_files
        thumbnails = self.controller.state.thumbnails
        for slot, i in enumerate(self._window()):
            rect = self._rect(slot)
            frame = self.frames[i]
            icon = thumbnails.get(asset_thumbnail_key(files[frame])) if 0 <= frame < len(files) else None
            clip = QPainterPath()
            clip.addRoundedRect(rect, tk.RADIUS_THUMB, tk.RADIUS_THUMB)
            p.save()
            p.setClipPath(clip)
            p.setOpacity(1.0 if i == self.current else 0.6)
            p.fillRect(rect, tk.T.well)
            if isinstance(icon, QIcon) and icon.availableSizes():
                image = icon.pixmap(icon.availableSizes()[-1]).toImage()
                scale = max(rect.width() / image.width(), rect.height() / image.height())
                w, h = image.width() * scale, image.height() * scale
                p.drawImage(QRectF(rect.center().x() - w / 2, rect.center().y() - h / 2, w, h), image)
            p.restore()
            if i == self.current:
                p.setPen(QPen(tk.T.ring, 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), tk.RADIUS_THUMB + 1, tk.RADIUS_THUMB + 1)
        p.end()


class DevelopBar(QWidget):
    """Develop's top bar: back to the contact sheet, the selection, Undo, Redo and Before / After."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.setFixedHeight(tk.TOP_BAR_HEIGHT)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(tk.SPACE_M)
        self.back = Pill(tr("Contact Sheet"), kind="flat", icon="ph.caret-left")
        self.back.setToolTip(tr("Go back to the contact sheet"))
        row.addWidget(self.back)
        row.addStretch(1)
        self.strip = SelectionStrip(controller)
        row.addWidget(self.strip)
        self.count = label(size=tk.FONT_CAPTION, color=tk.T.ink3)
        row.addWidget(self.count)
        row.addStretch(1)
        self.undo = Pill(icon="ph.arrow-counter-clockwise")
        self.undo.setAccessibleName(tr("Undo"))
        self.undo.setToolTip(tr("Undo the last change to this photo"))
        self.redo = Pill(icon="ph.arrow-clockwise")
        self.redo.setAccessibleName(tr("Redo"))
        self.redo.setToolTip(tr("Redo the change you undid"))
        self.compare = Pill(tr("Before / After"), icon="ph.columns")
        self.compare.setCheckable(True)
        self.compare.setToolTip(tr("Show the photo as it was before your changes"))
        for button in (self.undo, self.redo, self.compare):
            row.addWidget(button)


# shortcut: NegPy lays out the whole film under a turn or a crop in private MainWindow methods, borrowed as they are;
# tests/test_baryta_ui.py fails when NegPy renames them.
FILM_METHODS = ("_zoomed_in", "_film_view", "_film_now", "_on_rotation_live", "_refit_film", "_place_film", "_shown_rotation")


class DevelopPage(QWidget):
    """The open photo on the table, its question panel and histogram beside it, the question bar under it."""

    back_requested = pyqtSignal()

    def __init__(self, controller, toast, parent=None):
        super().__init__(parent)
        from negpy.desktop.view.canvas.widget import ImageCanvas
        from negpy.desktop.view.main_window import MainWindow

        for name in FILM_METHODS:
            setattr(self, name, MethodType(getattr(MainWindow, name), self))
        self.controller = controller
        self.state = controller.state
        self._print_layout: Optional[tuple] = None
        self._film_layout: Optional[tuple] = None
        self._toast = toast
        self.frames: list[int] = []
        self._dragging = False
        self.question = FIRST_QUESTION
        self.top_bar = DevelopBar(controller)

        self.canvas = ImageCanvas(controller.state)
        # NegPy makes the canvas native on Windows, which makes every ancestor native too: those
        # windows then take the clicks aimed at the sheets and the Laboratory drawn over them.
        self.canvas.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, False)
        controller.register_canvas(self.canvas)
        self.canvas.set_controller(controller)
        stage = tk.T.stage
        self.canvas.set_background_color(stage.redF(), stage.greenF(), stage.blueF())
        self.strip_view = StripView()
        self.printer = ProofPrinter(controller, self)
        self.photo = QStackedWidget()
        self.photo.setStyleSheet("QStackedWidget { background: transparent; }")
        self.photo.addWidget(self.canvas)
        self.photo.addWidget(self.strip_view)

        self._view_strip = True
        self._dress_canvas()
        self.table = Easel()
        inside = QHBoxLayout(self.table)
        inside.setContentsMargins(tk.SPACE_L, tk.SPACE_L, tk.SPACE_L, tk.SPACE_L)
        inside.setSpacing(tk.SPACE_L)
        inside.addWidget(self.photo, 1)
        side = QVBoxLayout()
        side.setSpacing(tk.SPACE_L)
        self.panel = QuestionPanel(controller)
        self.histogram = Histogram()
        side.addWidget(self.panel)
        side.addStretch(1)
        side.addWidget(self.histogram)
        inside.addLayout(side)

        self.bar = QuestionBar()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(tk.SPACE_M)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.bar, 0, Qt.AlignmentFlag.AlignHCenter)

        bar = self.top_bar
        bar.back.clicked.connect(self.back_requested)
        bar.strip.picked.connect(self.go)
        bar.undo.clicked.connect(controller.session.undo)
        bar.redo.clicked.connect(controller.session.redo)
        bar.compare.clicked.connect(self._toggle_compare)
        self.bar.opened.connect(self.open_question)
        self.bar.next.clicked.connect(self.advance)
        self.strip_view.picked.connect(self._pick_band)
        self.panel.view.changed.connect(self._set_view)
        for field, slider in self.panel.sliders.items():
            slider.moved.connect(lambda value, f=field: self._set_shown(f, value, persist=False, dragging=True))
            slider.committed.connect(lambda value, f=field: self._set_shown(f, value, persist=True))
        self.printer.ready.connect(self._show_strip)
        self.panel.copy.clicked.connect(self.copy_settings)
        self.panel.paste.clicked.connect(self.paste_settings)
        self.panel.previous.clicked.connect(self.like_previous)
        self._wire_canvas()

        session = controller.session
        controller.image_updated.connect(self._image_updated)
        controller.config_updated.connect(self._sync)
        controller.metrics_available.connect(self._metrics)
        # Only a real render of the open photo: a remembered frame lands before its preview buffers do.
        controller.metrics_available.connect(lambda _metrics: self._print_strip())
        controller.display_transform_changed.connect(self._display_changed)
        controller.rotation_live.connect(self._on_rotation_live)
        controller.rotation_live_ended.connect(self.canvas.gpu_widget.end_turn)
        controller.film_moved.connect(self._place_film)
        controller.zoom_changed.connect(self._refit_film)
        controller.gpu_textures_released.connect(self.canvas.release_gpu_texture)
        controller.compare_render_starting.connect(self.canvas.preserve_gpu_edit)
        controller.compare_before_staged.connect(self.canvas.stage_compare_before)
        controller.compare_frame_ready.connect(self.canvas.refresh_compare)
        controller.compare_hold_changed.connect(self._before_changed)
        controller.negative_peek_changed.connect(self._peek_changed)
        session.history_changed.connect(self._sync)
        session.file_selected.connect(self._photo_changed)
        QApplication.instance().installEventFilter(self)
        # The page holds the keyboard, so a cell or a slider takes focus only when the user moves it there.
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.open_question(self.question.key)

    def _wire_canvas(self) -> None:
        """NegPy's canvas gestures for the tools the questions arm: crop, specks and areas."""
        c, canvas = self.controller, self.canvas
        canvas.clicked.connect(c.handle_canvas_clicked)
        canvas.crop_rect_changed.connect(c.handle_crop_rect_changed)
        canvas.crop_rotation_changed.connect(c.handle_crop_rotation_changed)
        canvas.crop_confirmed.connect(c.confirm_manual_crop)
        canvas.scratch_completed.connect(c.handle_heal_stroke_completed)
        canvas.local_mask_created.connect(c.handle_local_mask_created)
        canvas.local_mask_selected.connect(c.select_local_mask)
        canvas.local_mask_edited.connect(c.handle_local_mask_edited)
        canvas.local_vertex_deleted.connect(c.delete_local_vertex)
        c.config_updated.connect(canvas.overlay.on_config_updated)
        c.preview_load_requested.connect(lambda _path: canvas.overlay.sync_retouch_hover())
        c.session.file_selected.connect(lambda _path: canvas.overlay.on_file_changed())
        c.rotation_guide_requested.connect(canvas.overlay.show_rotation_grid)
        c.rotation_guide_requested.connect(canvas.overlay.show_crop_preview)
        c.rotation_guide_dropped.connect(canvas.overlay.hide_rotation_guides)
        c.tool_sync_requested.connect(self._tool_changed)

    def _tool_changed(self) -> None:
        self.canvas.set_tool_mode(self.state.active_tool)
        if self.state.active_tool == ToolMode.CROP_MANUAL:
            self._place_film()
        self._sync_photo()
        self.panel.sync()

    def _drop_tool(self) -> None:
        if self.controller.state.active_tool != ToolMode.NONE:
            self.controller.set_active_tool(ToolMode.NONE)

    def copy_settings(self) -> None:
        if not self.frames:
            return
        self.controller.session.copy_settings()
        self._toast(tr("Copied the settings of photo {n}.", n=self.photo_index() + 1))
        self._sync()

    def paste_settings(self) -> None:
        clip = self.controller.state.clipboard
        if clip is not None and self._apply_look(clip, tr("Pasted")):
            self._toast(tr("Pasted: density, contrast and color on this photo's neutral, the paper the same."))

    def like_previous(self) -> None:
        index = self.photo_index()
        if index <= 0:
            return
        files = self.controller.state.uploaded_files
        source = self.controller.session.config_for_asset(files[self.frames[index - 1]])
        if self._apply_look(source, tr("Like Previous")):
            self._toast(tr("This photo now prints like photo {n}, on its own neutral.", n=index))

    def _apply_look(self, source, name: str) -> bool:
        if not self.controller.session.apply_preset_fields(source, paste_rows(), "current", label=name):
            return False
        self.controller.request_render()
        self._sync()
        return True

    def open(self, frames: list[int]) -> None:
        """Develop *frames* one at a time, from the first."""
        self.frames = frames
        self.open_question(FIRST_QUESTION.key)
        self.go(0)
        self.setFocus()

    def photo_index(self) -> int:
        selected = self.controller.state.selected_file_idx
        return self.frames.index(selected) if selected in self.frames else 0

    def go(self, index: int) -> None:
        if 0 <= index < len(self.frames):
            self.controller.session.select_file(self.frames[index], selection_override=self.frames)
            self._sync()

    def open_question(self, key: str) -> None:
        self._drop_tool()
        self.question = next(q for q in QUESTIONS if q.key == key)
        self.bar.open(key)
        self.panel.show_question(self.question)
        self._print_strip()
        self._sync()
        if self.isVisible():
            self.setFocus()

    def advance(self) -> None:
        step = next_step(QUESTIONS, self.question.key, self.photo_index(), len(self.frames))
        if step is None:
            self._toast(tr("This is the last photo of the selection."))
            return
        key, photo = step
        if photo != self.photo_index():
            self.go(photo)
        self.open_question(key)

    def _meters(self) -> dict:
        state = self.controller.state
        return state.auto_meters.get(state.current_file_hash or "", {})

    def strip_field(self) -> Optional[str]:
        """The field whose strip stands in for the photo: none while a canvas tool is armed, no paper for a slide."""
        state = self.controller.state
        field = self.question.field
        if state.active_tool != ToolMode.NONE or (field == PAPER and render_path(state.config.process) is not RenderPath.PRINT):
            return None
        return field

    def _print_strip(self) -> None:
        # A hidden page prints nothing: the photo may have opened from the contact sheet only.
        self.printer.want(self.strip_field() if self.isVisible() and self._view_strip else None)

    def _dress_canvas(self) -> None:
        overlay = self.canvas.overlay

        def before(p: QPainter) -> None:
            target = overlay._compare_hold_target_rect()
            if target.isEmpty():
                return
            # On the GPU the canvas itself shows the frame before the edits; only the tag is drawn here.
            if not overlay._gpu_compare_active():
                image = overlay._compare_before_qimage()
                if image is None:
                    return
                p.drawImage(target, image, overlay._compare_before_src(image))
            draw_tag(p, target, tr("Before"))

        # shortcut: NegPy's view badges are private overlay methods, replaced on this canvas only;
        # tests/test_baryta_ui.py fails when NegPy renames them.
        overlay._draw_peek_badge = lambda p: draw_tag(p, overlay._content_view_rect(), tr("Negative"))
        overlay._draw_compare_hold = before

    def _set_view(self, strip: object) -> None:
        self._view_strip = bool(strip)
        self._print_strip()
        self._show_strip()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._print_strip()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self.controller.toggle_negative_peek(False)
        self._drop_tool()
        self.controller.end_compare_hold()

    def _toggle_compare(self) -> None:
        """Before shows the whole photo as it was, until a second click, the next photo or N."""
        controller = self.controller
        if controller.state.compare_hold:
            controller.end_compare_hold()
        else:
            controller.begin_compare_hold()
        # A photo still loading refuses it and says nothing.
        self.top_bar.compare.setChecked(controller.state.compare_hold)

    def _photo_changed(self, _path=None) -> None:
        self.controller.end_compare_hold()
        self._sync()

    def _set_shown(self, field: str, shown: float, persist: bool, dragging: bool = False) -> None:
        # While the knob travels the photo shows instead of the strip, which ignores its own field.
        if dragging != self._dragging:
            self._dragging = dragging
            self._sync_photo()
        config = self.controller.state.config
        stored = stored_value(config, self._meters(), field, shown)
        self.controller.apply_config(replace(config, exposure=replace(config.exposure, **{field: stored})), persist=persist)

    def _pick_band(self, band: int) -> None:
        field = self.strip_field()
        if field is None:
            return
        config = self.controller.state.config
        exposure = replace(config.exposure, **{field: ladder(self.controller, field)[band]})
        self.controller.apply_config(replace(config, exposure=exposure), persist=True)

    def _sync(self, *_args) -> None:
        state = self.controller.state
        config, meters = state.config, self._meters()
        shown = shown_values(config, meters)
        self.bar.show_answers(config, shown)
        defaults = {}
        for field, slider in self.panel.sliders.items():
            neutral = replace(config, exposure=replace(config.exposure, **{field: NEUTRAL[field]}))
            defaults[field] = _shown(neutral, shown_values(neutral, meters), field)
            slider.set_value(_shown(config, shown, field), defaults[field])
        if self.question.field == DENSITY:
            hint = tr("Meter neutral: {value}. Lighter to the right, like the strip.", value=density_text(defaults[DENSITY]))
        else:
            hint = tr("Harder to the right. Density stays {value}.", value=density_text(_shown(config, shown, DENSITY)))
        self.panel.hint.setText(hint)
        index = self.photo_index()
        self.bar.show_next(next_step(QUESTIONS, self.question.key, index, len(self.frames)), index)
        self.top_bar.strip.show_frames(self.frames, index)
        self.top_bar.count.setText(tr("Photo {n} of {total} selected", n=index + 1, total=len(self.frames)) if self.frames else "")
        self.top_bar.undo.setEnabled(state.undo_index > 0)
        self.top_bar.redo.setEnabled(state.undo_index < state.max_history_index)
        self.panel.paste.setEnabled(state.clipboard is not None)
        self.panel.previous.setEnabled(index > 0)
        self.panel.sync()
        self._show_strip()

    def _strip_labels(self, field: str) -> list[str]:
        config, meters = self.controller.state.config, self._meters()
        if field == PAPER:
            return [band_text(field, key) for key in ladder(self.controller, field)]
        labels = []
        for value in ladder(self.controller, field):
            band = replace(config, exposure=replace(config.exposure, **{field: value}))
            labels.append(band_text(field, _shown(band, shown_values(band, meters), field)))
        return labels

    def _show_strip(self) -> None:
        field = self.strip_field()
        # The strip that covers the photo until its new print lands stays as it is.
        if field is not None and self._view_strip:
            stored = getattr(self.controller.state.config.exposure, field)
            self.strip_view.show_strip(
                self.printer.image(), self._strip_labels(field), nearest_band(ladder(self.controller, field), stored)
            )
        self._sync_photo()

    def _sync_photo(self) -> None:
        """The strip stands in for the photo, unless Whole Photo, N, Before or a moving knob asks for the photo."""
        state = self.controller.state
        busy = state.negative_peek or state.compare_hold or self._dragging
        strip = self.strip_field() is not None and self._view_strip and not busy
        if not strip and not busy and self.printer.photo_overwritten():
            # The strip stays up until the photo is printed again: the canvas would flash its last band.
            self.printer.reprint()
            return
        gpu = self.canvas.gpu_widget
        if not strip and self.photo.currentWidget() is self.strip_view and gpu is not None and gpu._has_drawable_texture():
            # A canvas that comes back paints its last bitmap first: draw the photo it holds now.
            gpu._draw_now()
        self.photo.setCurrentWidget(self.strip_view if strip else self.canvas)

    def _peek_changed(self, on: bool) -> None:
        if on:
            self.controller.end_compare_hold()
        # The negative has no print histogram, and its render brings no new one.
        self.histogram.setVisible(not on)
        self._sync_photo()

    def _before_changed(self, on: bool) -> None:
        self.top_bar.compare.setChecked(on)
        self.canvas.overlay.on_compare_hold_changed()
        self.canvas.refresh_compare()
        self._sync_photo()

    def _image_updated(self) -> None:
        shown = self.state.canvas_value
        buffer = shown("base_positive")
        if shown("rotation_view") and self.state.preview_raw is None:
            return  # the source loads again, and a render follows
        if buffer is not None:
            content_rect, film = shown("content_rect"), None
            if shown("rotation_view") and hasattr(buffer, "width"):
                film = self._film_now()
            elif not shown("crop_preview_full"):
                size = (buffer.width, buffer.height) if hasattr(buffer, "width") else buffer.shape[1::-1]
                self._print_layout, self._film_layout = (size, content_rect or (0, 0, *size)), None
            self.canvas.gpu_widget.set_shown_rotation(*self._shown_rotation(buffer, content_rect))
            # shortcut: the print border is laid out on CPU renders by NegPy's MainWindow only; draw it here when Finish asks.
            cs, icc, proof = self.controller.display_transform_params(splash=bool(shown("splash")), proofed=bool(shown("proof", True)))
            self.canvas.update_buffer(buffer, cs, content_rect=content_rect, monitor_icc_bytes=icc, proof=proof, film=film)
        self._sync()

    def _display_changed(self) -> None:
        # A cleared canvas stays clear, although the state keeps the old frame.
        if self.canvas.display_size() is not None:
            self._image_updated()

    def _metrics(self, metrics: dict) -> None:
        if self.controller.state.negative_peek:
            return
        source = metrics.get("histogram_raw")
        if source is None:
            candidate = metrics.get("base_positive")
            source = candidate if isinstance(candidate, np.ndarray) else None
        if source is not None:
            self.histogram.set_bins(output_histogram(source))

    def _repair_key(self, event) -> bool:
        """Delete and Backspace act on the repair under the pointer, also while the Laboratory that armed the tool has focus."""
        from negpy.desktop.view.styles.templates import is_text_input_focused

        if (
            self.state.active_tool not in RETOUCH_TOOLS
            or event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
            or is_text_input_focused()
            or QApplication.activePopupWidget() is not None
        ):
            return False
        if event.key() == Qt.Key.Key_Backspace:
            self.canvas.overlay.handle_retouch_backspace()
        elif event.key() == Qt.Key.Key_Delete:
            self.canvas.overlay.delete_hovered_heal()
        else:
            return False
        return True

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.ApplicationDeactivate:
            self.controller.toggle_negative_peek(False)
            return False
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease) or not self.isVisible() or event.isAutoRepeat():
            return False
        key = event.key()
        if keys.pressed(event, "toggle_negative_peek") and kind == QEvent.Type.KeyRelease:
            self.controller.toggle_negative_peek(False)
            return False
        if QApplication.activeWindow() is not self.window():
            return False
        if kind == QEvent.Type.KeyPress and self._repair_key(event):
            return True
        # Keys go to Develop only while focus is on it: a sheet or the Laboratory keeps its own.
        focus = QApplication.focusWidget()
        if (
            focus is not None
            and focus is not self.window()
            and not (focus is self or self.isAncestorOf(focus) or self.top_bar.isAncestorOf(focus))
        ):
            return False
        if kind == QEvent.Type.KeyPress and keys.pressed(event, "copy"):
            self.copy_settings()
            return True
        if kind == QEvent.Type.KeyPress and keys.pressed(event, "paste"):
            self.paste_settings()
            return True
        if keys.pressed(event, "toggle_negative_peek"):
            self.controller.toggle_negative_peek(True)
            return True
        if kind != QEvent.Type.KeyPress or isinstance(QApplication.focusWidget(), (Slider, ColorSquare, QAbstractSlider)):
            return False
        for action, step in (("prev_file", -1), ("next_file", 1)):
            if keys.pressed(event, action):
                self.go(self.photo_index() + step)
                return True
        # The keypad's Enter carries the keypad flag everywhere.
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            self.advance()
            return True
        return False
