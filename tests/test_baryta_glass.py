import pytest
from PyQt6.QtGui import QColor, QImage

from negpy.desktop.view import baryta_glass
from negpy.desktop.view.styles import theme


def _luminance(color: QColor) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(color.redF()) + 0.7152 * channel(color.greenF()) + 0.0722 * channel(color.blueF())


def _contrast(a: QColor, b: QColor) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("appearance", ["night", "day"])
def test_text_reads_on_the_glass_over_the_worst_frame(qapp, appearance) -> None:
    colors = {**theme.NIGHT_COLORS, **(theme.DAY_COLORS if appearance == "day" else {})}
    for key in ("bg_dark", "text_primary", "text_secondary", "text_hint"):
        object.__setattr__(theme.THEME, key, colors[key])
    try:
        frame = QImage(8, 8, QImage.Format.Format_RGB32)
        frame.fill(QColor(theme.THEME.mark_photo))
        ground = baryta_glass.ambient_pixmap(frame, 64, 64).toImage().pixelColor(32, 32)
        for key in ("text_primary", "text_secondary", "text_hint"):
            assert _contrast(QColor(getattr(theme.THEME, key)), ground) >= 4.5, key
    finally:
        for key in ("bg_dark", "text_primary", "text_secondary", "text_hint"):
            object.__setattr__(theme.THEME, key, theme.NIGHT_COLORS[key])


def test_the_glass_follows_the_photo_light_but_stays_neutral(qapp) -> None:
    def glass(color: str) -> QColor:
        frame = QImage(8, 8, QImage.Format.Format_RGB32)
        frame.fill(QColor(color))
        return baryta_glass.ambient_pixmap(frame, 64, 64).toImage().pixelColor(32, 32)

    warm, dark = glass("#C04020"), glass("#101010")
    ground = QColor(baryta_glass.THEME.bg_dark)
    # The ground's own tint stays; the frame adds lightness only.
    assert abs((warm.red() - warm.blue()) - (ground.red() - ground.blue())) <= 2
    assert warm.lightness() > dark.lightness()


def test_the_glass_clears_containers_only() -> None:
    qss = baryta_glass.glass_stylesheet()
    assert "QPushButton" not in qss and "QSlider" not in qss
    assert "QDockWidget#controls_dock .QWidget" in qss
