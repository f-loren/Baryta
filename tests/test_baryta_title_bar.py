from negpy.desktop.view.baryta_title_bar import colorref


def test_a_caption_color_is_a_windows_colorref() -> None:
    assert colorref("#1C1E20") == 0x00201E1C
