import ctypes, json, os, subprocess, sys, time
from ctypes import wintypes
from PIL import ImageGrab

user = os.path.join(os.environ["RUNNER_TEMP"], "baryta-user")
os.makedirs(user, exist_ok=True)
env = {**os.environ, "NEGPY_USER_DIR": user}
state = os.path.join(user, "startup.json")
u32 = ctypes.windll.user32

def find():
    found = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        n = u32.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1); u32.GetWindowTextW(h, b, n + 1)
        if u32.IsWindowVisible(h) and b.value.startswith("Baryta"):
            found.append(h)
        return True
    u32.EnumWindows(cb, 0)
    return found

def run(tag, preset):
    if preset is not None:
        open(state, "w").write(json.dumps(preset))
    p = subprocess.Popen([sys.executable, "desktop.py"], env=env)
    time.sleep(60)
    print(tag, "before click", open(state).read())
    hs = find(); print(tag, "windows", hs)
    h = hs[0]
    r = wintypes.RECT(); u32.GetWindowRect(h, ctypes.byref(r))
    print(tag, "rect", r.left, r.top, r.right, r.bottom, "enabled", u32.IsWindowEnabled(h), "hung", u32.IsHungAppWindow(h))
    u32.SetForegroundWindow(h)
    x, y = (r.left + r.right) // 2, r.top + 120
    u32.SetCursorPos(x, y); time.sleep(0.5)
    u32.mouse_event(2, 0, 0, 0, 0); u32.mouse_event(4, 0, 0, 0, 0)
    time.sleep(3)
    ImageGrab.grab().save(os.path.join(os.environ["RUNNER_TEMP"], f"{tag}.png"))
    print(tag, "after click", open(state).read())
    p.kill(); p.wait()

run("failed-before", {"pending": True, "safe": False})
run("safe-sticky", None)
log = open(os.path.join(user, "negpy.log"), encoding="utf-8", errors="replace").read()
for line in log.splitlines():
    if any(k in line for k in ("startup_guard", "graphics card", "First input", "Windows after", "  ", "WebGPU", "busy")):
        print("LOG", line[:300])
