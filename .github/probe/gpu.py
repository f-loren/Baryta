"""Temporary: run the app on a Windows runner with a D3D12 (WARP) GPU and check that it takes input."""
import ctypes, faulthandler, os, sys, time
faulthandler.dump_traceback_later(30, repeat=True)
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
import negpy.desktop.main as M

OUT, ROLL = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
beats = []
def log(*a): print("PROBE", f"{time.monotonic():.1f}", *a, flush=True)

def click(widget):
    c = widget.mapToGlobal(widget.rect().center()); r = widget.devicePixelRatioF()
    u = ctypes.windll.user32
    u.SetCursorPos(int(c.x() * r), int(c.y() * r)); u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(4, 0, 0, 0, 0)
    log("clicked", type(widget).__name__)

def script():
    from negpy.desktop.baryta.window import BarytaWindow
    w = next(x for x in QApplication.topLevelWidgets() if isinstance(x, BarytaWindow))
    c = w.controller
    def state(tag):
        gap = max((b - a for a, b in zip(beats, beats[1:])), default=0)
        log(tag, "beats", len(beats), "max gap", f"{gap:.2f}", "gpu", getattr(c, "gpu_active", None), "enabled", w.isEnabled(),
            "modal", QApplication.activeModalWidget(), "popup", QApplication.activePopupWidget(),
            "files", len(c.state.uploaded_files), "place", type(w.places.currentWidget()).__name__,
            "tops", [type(t).__name__ for t in QApplication.topLevelWidgets() if t.isVisible()])
        QApplication.primaryScreen().grabWindow(0).save(os.path.join(OUT, tag + ".png"))
    steps = []
    def at(t, f): steps.append((t, f))
    at(6, lambda: state("1-start"))
    at(7, lambda: (w.import_sheet.open_sheet() if not w.import_sheet.isVisible() else None, w.import_sheet.folder_page.set_folder(ROLL), w.import_sheet.start_import()))
    at(40, lambda: state("2-imported"))
    at(41, lambda: click(w.top.more_button))
    at(44, lambda: state("3-menu"))
    at(45, lambda: QApplication.activePopupWidget() and QApplication.activePopupWidget().close())
    at(46, lambda: (w.contact_sheet.sheet.selectAll(), w.contact_sheet.develop_requested.emit()))
    at(70, lambda: state("4-develop"))
    at(71, lambda: click(w.develop.top_bar))
    at(74, lambda: state("5-after-click"))
    at(76, lambda: QApplication.instance().exit(0))
    for t, f in steps:
        QTimer.singleShot(int(t * 1000), f)

orig = QApplication.exec
def patched(self=None):
    app = QApplication.instance()
    t = QTimer(app); t.timeout.connect(lambda: beats.append(time.monotonic())); t.start(100)
    QTimer.singleShot(0, script)
    return orig()
QApplication.exec = patched
M.main()
