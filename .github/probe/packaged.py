"""Temporary: install the released Windows package, start it, and report its windows and log."""
import ctypes, ctypes.wintypes as W, glob, os, subprocess, sys, time
from PIL import ImageGrab

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
u = ctypes.windll.user32
subprocess.run([sys.argv[2], "/S"], check=True)
exe = glob.glob(r"C:\Program Files*\Baryta\Baryta.exe")[0]
print("PROBE exe", exe, flush=True)
proc = subprocess.Popen([exe])

def windows():
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
    def cb(h, _):
        pid = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value == proc.pid and u.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, buf, 256)
            cls = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, cls, 256)
            r = W.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            found.append((h, buf.value, cls.value, (r.left, r.top, r.right, r.bottom), bool(u.IsWindowEnabled(h)), bool(u.IsHungAppWindow(h))))
        return True
    u.EnumWindows(cb, 0)
    return found

def report(tag):
    print("PROBE", tag, "alive", proc.poll() is None, "foreground", u.GetForegroundWindow(), flush=True)
    for w in windows():
        print("PROBE   window", w, flush=True)
    ImageGrab.grab().save(os.path.join(OUT, tag + ".png"))

for t in (10, 20, 40):
    time.sleep(10 if t == 10 else t / 2)
    report(f"t{t}")
main = max(windows(), key=lambda w: (w[3][2] - w[3][0]) * (w[3][3] - w[3][1]), default=None)
if main:
    l, t_, r, b = main[3]
    # Click the ⋯ button area (top right of the client), then the middle of the window.
    for name, (x, y) in (("more", (r - 40, t_ + 60)), ("middle", ((l + r) // 2, (t_ + b) // 2))):
        u.SetCursorPos(x, y); u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(4, 0, 0, 0, 0)
        time.sleep(3); report("click-" + name)
        u.keybd_event(0x1B, 0, 0, 0); u.keybd_event(0x1B, 0, 2, 0); time.sleep(1)
for log in glob.glob(os.path.expandvars(r"%USERPROFILE%\**\negpy.log"), recursive=True) + glob.glob(os.path.expandvars(r"%APPDATA%\**\negpy.log"), recursive=True):
    print("PROBE log", log, flush=True)
    print(open(log, encoding="utf-8", errors="replace").read()[-8000:], flush=True)
    import shutil; shutil.copy(log, os.path.join(OUT, "negpy.log"))
proc.kill()
