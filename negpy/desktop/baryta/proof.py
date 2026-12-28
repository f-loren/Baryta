"""The one-row test strips of Develop: the photo printed in bands, at five densities, five paper grades or each paper.

NegPy prints its strips as a density × grade grid. These ask one question each, so they render one row
through NegPy's own strip worker and draw it here: NegPy's canvas and its proof state stay untouched.
"""

from dataclasses import replace
from typing import Optional

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from negpy.desktop.baryta import tokens as tk
from negpy.desktop.baryta.kit import text_width
from negpy.desktop.converters import ImageConverter
from negpy.features.exposure.analysis import STRIP_DENSITIES, STRIP_GRADES
from negpy.features.exposure.papers import DEFAULT_PROFILE_KEY, PaperProfile, resolve_paper
from negpy.infrastructure.gpu.resources import GPUTexture
from negpy.kernel.system.config import APP_CONFIG
from negpy.kernel.system.i18n import tr

DENSITY, GRADE, PAPER = "density", "grade", "paper_profile"
# Left to right, the print grows lighter (a lower density) or harder (a lower ISO R), as every Baryta slider does.
LADDERS = {DENSITY: tuple(sorted(STRIP_DENSITIES, reverse=True)), GRADE: tuple(sorted(STRIP_GRADES, reverse=True))}
# The ISO R of grade 0 and the R span of one grade: the strip's ladder steps one grade per band.
GRADE_ZERO_R = 155.0
R_PER_GRADE = 20.0


def ladder(controller, field: str) -> tuple:
    """The values a strip prints, left to right: the papers are the ones NegPy's own paper strip prints for the film."""
    return tuple(controller.paper_strip_keys()) if field == PAPER else LADDERS[field]


def grade_number(iso_r: float) -> float:
    """The paper grade a darkroom printer would name for an ISO R, in half grades."""
    return round((GRADE_ZERO_R - iso_r) / R_PER_GRADE * 2) / 2


def _number(value: float, decimals: int) -> str:
    text = f"{value:.{decimals}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def density_text(density: float) -> str:
    return f"D {density:.2f}"


def grade_text(iso_r: float) -> str:
    return f"Gr {_number(grade_number(iso_r), 1)}"


def paper_name(paper: PaperProfile) -> str:
    """A paper's short name; the default paper's full name, which Baryta renames (Neutral)."""
    return tr(paper.label if paper is resolve_paper(DEFAULT_PROFILE_KEY) else paper.short)


def band_text(field: str, shown) -> str:
    if field == PAPER:
        return paper_name(resolve_paper(shown))
    if field == DENSITY:
        return f"D {shown:.1f}" if abs(shown * 10 - round(shown * 10)) < 1e-6 else density_text(shown)
    return f"{grade_text(shown)} · R{round(shown)}"


def nearest_band(values: tuple, stored) -> int:
    if isinstance(stored, str):
        return values.index(stored) if stored in values else -1
    return min(range(len(values)), key=lambda i: abs(values[i] - stored))


class ProofPrinter(QObject):
    """Prints the strip of one field for the open photo, once per edit that changes it.

    The ladder is absolute, so the strip of a field ignores that field's own value: dragging Brightness
    over the density strip prints nothing new.
    """

    ready = pyqtSignal()

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.field: Optional[str] = None
        self._key = ""
        self._pending: Optional[str] = None
        # Strips sent and not yet back: an error of any render on the worker cannot say which job failed.
        self._in_flight = 0
        # A strip took the photo's texture, and the photo has not come back since.
        self._overwrote = False
        # The count of texture writes at the last ``reprint``: one ask is enough for each.
        self._asked = -1
        self._image: Optional[QImage] = None
        self._image_key = ""
        worker = controller.render_worker
        worker.strip_finished.connect(self._finished)
        worker.error.connect(self._failed)

    def want(self, field: Optional[str]) -> None:
        self.field = field
        self.refresh()

    def image(self) -> Optional[QImage]:
        """The strip of the photo as it stands, or None while it prints."""
        return self._image if self.field and self._image_key == self._key else None

    def photo_overwritten(self) -> bool:
        """True while the photo on the canvas holds the last band of a strip, until its new print lands."""
        shown = self.controller.state.canvas_value("base_positive")
        if self._overwrote:
            self._overwrote = isinstance(shown, GPUTexture) and shown.pooled and self.controller._pool_overwritten()
        return self._overwrote

    def reprint(self) -> None:
        """Print the photo again, once the strips on their way are done."""
        if not self._in_flight and self._asked != self.controller._pool_overwrites:
            self._asked = self.controller._pool_overwrites
            self.controller.request_render(keep_overlays=True)

    def _pinned_key(self) -> str:
        state = self.controller.state
        exposure = replace(state.config.exposure, **{self.field: ladder(self.controller, self.field)[0]})
        # shortcut: reads AppController's render key; give it a public name when NegPy accepts one.
        return f"{state.current_file_hash}|{self.field}|{self.controller._render_memo_key(replace(state.config, exposure=exposure))}"

    def refresh(self) -> None:
        state = self.controller.state
        if not self.field or state.preview_raw is None or not state.current_file_hash:
            return
        self._key = self._pinned_key()
        # NegPy's own proof shares the worker's result signal: never print over one.
        if self._image_key == self._key or self._pending is not None or state.test_strip_pending:
            return
        from negpy.desktop.workers.render import TestStripTask

        values = ladder(self.controller, self.field)
        self._pending = self._key
        self._in_flight += 1
        cam_xyz, camera_wb = self.controller._effective_cam_xyz()
        # As NegPy's own strip does: the bands render into the texture that holds the photo on screen.
        self.controller._pool_overwrites += 1
        self.controller._shared_texture_taken()
        self._overwrote = True
        self.controller.strip_requested.emit(
            TestStripTask(
                buffer=state.preview_raw,
                config=state.config,
                source_hash=state.current_file_hash,
                preview_size=float(APP_CONFIG.preview_render_size),
                overrides=tuple({self.field: value} for value in values),
                grid=(1, len(values)),
                gpu_enabled=state.gpu_enabled,
                ir_buffer=state.preview_ir,
                detect_buffer=state.preview_detect,
                cam_xyz=cam_xyz,
                camera_wb=camera_wb,
                source_orientation=state.preview_orientation,
            )
        )
        self.ready.emit()

    def _finished(self, mosaics, _content_rect=None, _tiles=None) -> None:
        if self._in_flight == 0:
            return
        self._in_flight -= 1
        if self._pending is None or self._in_flight:
            # A strip sent before an error cleared it: its key is no longer known.
            return
        key, self._pending = self._pending, None
        cs, icc, proof = self.controller.display_transform_params()
        self._image = ImageConverter.to_qimage(mosaics[0], cs, icc, proof).copy()
        self._image_key = key
        self.ready.emit()
        # An edit that landed mid-print asks for the next strip.
        self.refresh()

    def _failed(self, _message: str) -> None:
        # A photo that cannot print again shows as it is, or it would be asked for without end.
        if self._asked == self.controller._pool_overwrites:
            self._overwrote = False
        # A failed strip never reports back, so nothing stays counted; the next refresh prints again.
        self._pending = None
        self._in_flight = 0
        self.ready.emit()


class StripView(QWidget):
    """The photo as five bands, each named at its foot; a click on a band keeps its value."""

    picked = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.field = DENSITY
        self.image: Optional[QImage] = None
        self.labels: list[str] = []
        self.chosen = -1
        self._hover = -1
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(tr("Test strip"))

    def show_strip(self, image: Optional[QImage], labels: list[str], chosen: int) -> None:
        self.image, self.labels, self.chosen = image, labels, chosen
        self.setAccessibleDescription(labels[chosen] if 0 <= chosen < len(labels) else "")
        self.update()

    def picture_rect(self) -> QRectF:
        if self.image is None or self.image.isNull():
            return QRectF()
        area = QRectF(self.rect()).adjusted(tk.SPACE_XL, tk.SPACE_XL, -tk.SPACE_XL, -tk.SPACE_XL)
        scale = min(area.width() / self.image.width(), area.height() / self.image.height())
        w, h = self.image.width() * scale, self.image.height() * scale
        return QRectF(area.center().x() - w / 2, area.center().y() - h / 2, w, h)

    def band_at(self, point: QPointF) -> int:
        rect = self.picture_rect()
        if not self.labels or not rect.contains(point):
            return -1
        return min(len(self.labels) - 1, int((point.x() - rect.left()) / rect.width() * len(self.labels)))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        band = self.band_at(event.position())
        if band != self._hover:
            self._hover = band
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = -1
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        band = self.band_at(event.position())
        if event.button() == Qt.MouseButton.LeftButton and band >= 0:
            self.picked.emit(band)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), tk.T.stage)
        rect = self.picture_rect()
        if rect.isEmpty():
            p.setFont(tk.font(tk.FONT_CAPTION))
            p.setPen(tk.T.ink3)
            p.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, tr("Printing the test strip…"))
            p.end()
            return
        p.drawImage(rect, self.image)
        n = len(self.labels)
        bands = [QRectF(rect.left() + rect.width() * i / n, rect.top(), rect.width() / n, rect.height()) for i in range(n)]
        p.setPen(QPen(tk.BAND_EDGE, 1))
        for band in bands[1:]:
            p.drawLine(QPointF(band.left(), band.top()), QPointF(band.left(), band.bottom()))
        hover = QColor(tk.T.ring)
        hover.setAlphaF(0.5)
        for i, band in enumerate(bands):
            p.setBrush(Qt.BrushStyle.NoBrush)
            if i == self.chosen:
                p.setPen(QPen(tk.T.ring, 3))
                p.drawRect(band.adjusted(1.5, 1.5, -1.5, -1.5))
            elif i == self._hover:
                p.setPen(QPen(hover, 2))
                p.drawRect(band.adjusted(1, 1, -1, -1))
            # A strip of many papers has bands narrower than a name: only the chosen and the hovered band say theirs.
            if i in (self.chosen, self._hover) or self._tags_fit(p, bands[0].width()):
                self._tag(p, band, self.labels[i], i == self.chosen)
        p.end()

    def _tags_fit(self, p: QPainter, width: float) -> bool:
        p.setFont(tk.font(tk.FONT_CAPTION, True))
        return max(p.fontMetrics().horizontalAdvance(text) for text in self.labels) + 2 * tk.SPACE_M <= width - tk.SPACE_XS

    @staticmethod
    def _tag(p: QPainter, band: QRectF, text: str, chosen: bool) -> None:
        p.setFont(tk.font(tk.FONT_CAPTION, True))
        fm = p.fontMetrics()
        w, h = text_width(text, tk.FONT_CAPTION, True) + 2 * tk.SPACE_M, fm.height() + tk.SPACE_S
        tag = QRectF(band.center().x() - w / 2, band.bottom() - tk.SPACE_L - h, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tk.T.ring if chosen else tk.T.label)
        p.drawRoundedRect(tag, h / 2, h / 2)
        p.setPen(tk.T.well if chosen else tk.T.ink)
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)
