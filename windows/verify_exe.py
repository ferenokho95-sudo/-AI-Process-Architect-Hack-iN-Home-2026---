"""Launch the packaged executable, verify its own native window, then close it."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import subprocess
import time

from app import create_app

root = Path(__file__).parent.resolve()
exe = root / "dist" / "Cards" / "AI Process Architect.exe"
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def windows():
    found = []
    @callback_type
    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = kernel32.OpenProcess(0x1000, False, pid.value)
        if handle:
            path = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(path))
            ok = kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size))
            kernel32.CloseHandle(handle)
            if ok and Path(path.value) == exe:
                title = ctypes.create_unicode_buffer(2048)
                user32.GetWindowTextW(hwnd, title, len(title))
                found.append((hwnd, pid.value, title.value))
        return True
    user32.EnumWindows(callback, 0)
    return found


app = create_app()
prior_pids = {pid for _, pid, _ in windows()}
process = subprocess.Popen([str(exe), str(root / "examples" / "P001-control-scenario.json")])
matched = None
try:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        matched = next((w for w in windows() if w[1] not in prior_pids and "AI Process Architect" in w[2]), None)
        if matched:
            break
        if process.poll() is not None:
            raise RuntimeError(f"Executable exited early: {process.returncode}")
        time.sleep(0.25)
    assert matched, "Packaged application window not found within 40 seconds"
    time.sleep(1)
    app.processEvents()
    image = app.primaryScreen().grabWindow(matched[0])
    assert not image.isNull(), "Could not capture packaged application window"
    (root / "verification").mkdir(exist_ok=True)
    image.save(str(root / "verification" / "packaged.png"))
    user32.PostMessageW(matched[0], 0x0010, 0, 0)
    process.wait(timeout=15)
    assert process.returncode == 0
    report = {"status": "passed", "window_title": matched[2], "exit_code": process.returncode,
              "exe_bytes": exe.stat().st_size, "scenario": "P001-control-scenario.json"}
    (root / "verification" / "exe-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True))
finally:
    if process.poll() is None:
        if matched:
            user32.PostMessageW(matched[0], 0x0010, 0, 0)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
