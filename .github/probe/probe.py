"""Temporary: start the real app on a desktop runner and check that it takes input."""
import faulthandler, os, sys, time, ctypes
faulthandler.dump_traceback_later(40, repeat=True)
from PyQt6.QtCore import QTimer, QPoint
from PyQt6.QtWidgets import QApplication
import negpy.desktop.main as M

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
beats = []

def log(*a):
    print("PROBE", *a, flush=True)

def click(widget):
    c = widget.mapToGlobal(widget.rect().center())
    log("click at", c.x(), c.y(), "on", type(widget).__name__, "widgetAt:", type(QApplication.widgetAt(c)).__name__)
    if sys.platform == "win32":
        u = ctypes.windll.user32
        ratio = widget.devicePixelRatioF()
        u.SetCursorPos(int(c.x() * ratio), int(c.y() * ratio))
        u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(4, 0, 0, 0, 0)
    else:
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import Qt
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)

def script():
    from negpy.desktop.baryta.window import BarytaWindow
    w = next(x for x in QApplication.topLevelWidgets() if isinstance(x, BarytaWindow))
    steps = []
    def shot(name):
        s = QApplication.primaryScreen().grabWindow(0)
        s.save(os.path.join(OUT, name + ".png"))
        w.grab().save(os.path.join(OUT, name + "-window.png"))
    def state(tag):
        log(tag, "enabled", w.isEnabled(), "active", QApplication.activeWindow(), "modal", QApplication.activeModalWidget(),
            "popup", QApplication.activePopupWidget(), "focus", QApplication.focusWidget(), "beats", len(beats),
            "import visible", w.import_sheet.isVisible(), "tops", [type(t).__name__ for t in QApplication.topLevelWidgets() if t.isVisible()])
    def s1():
        state("start"); shot("1-start")
        if w.import_sheet.isVisible():
            click(w.import_sheet.folder_page.choose)
        else:
            click(w.top.more_button)
    def s2():
        state("after click"); shot("2-after-click")
        m = QApplication.activeModalWidget() or QApplication.activePopupWidget()
        log("RESULT", "INPUT WORKS" if m is not None else "NO REACTION")
        if m is not None:
            m.close()
    def s3():
        click(w.top.more_button) if not w.import_sheet.isVisible() else None
    def s4():
        state("end"); shot("3-end"); QApplication.instance().exit(0)
    for i, f in enumerate((s1, s2, s3, s4)):
        QTimer.singleShot(8000 + i * 4000, f)

orig = QApplication.exec
def patched(self):
    t = QTimer(self); t.timeout.connect(lambda: beats.append(time.time())); t.start(100)
    QTimer.singleShot(0, script)
    return orig(self)
QApplication.exec = patched
M.main()
