"""Drive Baryta headless through every place, there and back, and save a screenshot of each state.

    uv run python scripts/baryta_shots.py OUT [--lang it] [--appearance night] [--sizes 1440x900,1100x720] [--before DIR]

Each step also checks the layout rules of tests/test_baryta_layout.py on the real window: an open sheet
inside the window and as tall as its content, and no kit control narrower than its text. ``--before``
names the PNGs that changed against an earlier run. The exit code is 1 when a rule fails.
"""

import argparse
import dataclasses
import faulthandler
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
faulthandler.enable()

import numpy as np  # noqa: E402
import tifffile  # noqa: E402
from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtGui import QImage  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def synthetic_roll(folder: str, count: int = 6) -> str:
    """Orange-masked gradients that NegPy reads as color negatives."""
    os.makedirs(folder, exist_ok=True)
    y, x = np.mgrid[0:600, 0:900].astype(np.float32)
    for i in range(count):
        scene = (np.sin(x / (60 + 9 * i)) * np.cos(y / (45 + 7 * i)) + 1) / 2
        neg = np.stack([0.85 - 0.6 * scene, 0.6 - 0.45 * scene, 0.4 - 0.32 * scene], axis=-1)
        tifffile.imwrite(os.path.join(folder, f"scan_{i + 1:02d}.tif"), (neg * 65535).astype(np.uint16))
    return folder


def pump(seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.02)


def layout_faults(window) -> list[str]:
    from negpy.desktop.baryta.kit import Sheet
    from tests.test_baryta_layout import clipped

    faults = clipped(window)
    for sheet in window.findChildren(Sheet):
        if not sheet.isVisible():
            continue
        panel = sheet.panel
        if panel.geometry().bottom() > sheet.height():
            faults.append(f"{type(sheet).__name__} leaves the window: bottom {panel.geometry().bottom()} > {sheet.height()}")
        asked = min(sheet.sheet_height(), sheet.height() - 2 * 24)
        if panel.height() > asked + 1:
            faults.append(f"{type(sheet).__name__} is taller than its content: {panel.height()} > {asked}")
    return faults


def changed(before: str, after: str) -> bool:
    if not os.path.exists(before):
        return True
    a, b = QImage(before), QImage(after)
    return a.size() != b.size() or a != b


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--lang", default="it")
    parser.add_argument("--appearance", default="night")
    parser.add_argument("--sizes", default="1440x900,1100x720")
    parser.add_argument("--roll", default="")
    parser.add_argument("--before", default="")
    args = parser.parse_args()
    sys.argv = sys.argv[:1]  # the app parses its own arguments
    os.makedirs(args.out, exist_ok=True)
    sizes = [tuple(int(v) for v in size.split("x")) for size in args.sizes.split(",")]
    roll = args.roll or synthetic_roll(os.path.join(tempfile.mkdtemp(), "roll"))

    import negpy.desktop.main as app_main
    from negpy.infrastructure.storage.repository import StorageRepository

    if sys.platform == "darwin" and os.environ["QT_QPA_PLATFORM"] == "offscreen":
        from negpy.desktop.view import mac_window

        # It sends messages to the native window, which the offscreen platform does not create.
        mac_window.paint_window_background = lambda _widget: None
    # CPU rendering: the same pixels on every runner, and no GPU device under the offscreen platform.
    load_override = app_main.load_override
    app_main.load_override = lambda path: dataclasses.replace(load_override(path), backend="cpu")
    initialize = StorageRepository.initialize

    def seeded(self):
        initialize(self)
        self.save_global_setting("ui_language", args.lang)
        self.save_global_setting("ui_appearance", args.appearance)

    StorageRepository.initialize = seeded
    report: list[str] = []
    failures = 0
    ran = False

    def window():
        from negpy.desktop.baryta.window import BarytaWindow

        return next(w for w in QApplication.topLevelWidgets() if isinstance(w, BarytaWindow))

    def shot(tag: str, name: str) -> None:
        nonlocal failures
        pump(0.4)
        path = os.path.join(args.out, f"{tag}-{name}.png")
        window().grab().save(path)
        faults = layout_faults(window())
        failures += bool(faults)
        note = "" if not args.before or changed(os.path.join(args.before, os.path.basename(path)), path) else "  (unchanged)"
        report.append(f"{os.path.basename(path)}{note}" + "".join(f"\n    FAULT {f}" for f in faults))

    def script() -> None:
        nonlocal ran
        ran = True
        try:
            w = window()
            for width, height in sizes:
                tag = f"{args.appearance}-{args.lang}-{width}"
                w.resize(width, height)
                pump(1)
                sheet = w.import_sheet
                sheet.open_sheet()
                shot(tag, "01-import-folder")
                for step, source in (("02", "scanner"), ("03", "camera"), ("04", "folder"), ("05", "camera"), ("06", "folder")):
                    sheet.source.set_value(source)
                    pump(1)
                    shot(tag, f"{step}-import-{source}")
                sheet.source.set_value("scanner")
                pump(0.5)
                for fold in sheet.pages.currentWidget().folds:
                    fold.setChecked(True)
                shot(tag, "07-import-scanner-folds-open")
                for fold in sheet.pages.currentWidget().folds:
                    fold.setChecked(False)
                sheet.source.set_value("folder")
                shot(tag, "08-import-back-to-folder")
                if not w.controller.state.uploaded_files:
                    sheet.folder_page.set_folder(roll)
                    sheet.start_import()
                    for _ in range(300):
                        pump(0.2)
                        if w.controller.state.uploaded_files and not sheet.isVisible():
                            break
                    pump(3)
                else:
                    sheet.close_sheet()
                shot(tag, "10-contact-sheet")
                w.contact_sheet.sheet.selectAll()
                w.contact_sheet.develop_requested.emit()
                pump(4)
                keys = ["framing", "density", "contrast", "color", "paper", "cleanup", "dodging"]
                for i, key in enumerate(keys + keys[-2::-1]):
                    w.develop.open_question(key)
                    pump(2)
                    shot(tag, f"2{i:02d}-develop-{key}")
                w.show_place(w.contact_sheet)
                w.open_export()
                shot(tag, "30-export")
                w.export_sheet.close_sheet()
                w.palette.open_sheet()
                shot(tag, "31-find")
                w.palette.close_sheet()
                w.guide_sheet.open_sheet()
                shot(tag, "32-guide")
                w.guide_sheet.close_sheet()
                w.laboratory.open_drawer()
                pump(1.5)
                shot(tag, "33-laboratory")
                w.laboratory.hide()
        except Exception:
            import traceback

            traceback.print_exc()
            report.append("FAULT the drive stopped early")
        finally:
            QApplication.instance().quit()

    exec_ = QApplication.exec
    QApplication.exec = lambda self=None: (QTimer.singleShot(500, script), exec_())[1]
    try:
        app_main.main()
    except SystemExit:
        pass
    print("\n".join(report) if ran else "FAULT the app did not start")
    return 1 if not ran or failures or any(line.startswith("FAULT") for line in report) else 0


if __name__ == "__main__":
    sys.exit(main())
