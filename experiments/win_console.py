"""Windows 控制台按键注入与截屏：用 WriteConsoleInput 驱动 TUI"""
import ctypes, os, subprocess, time, sys
from ctypes import wintypes
from PIL import Image

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

VK = {"ENTER": 0x0D, "ESC": 0x1B, "DOWN": 0x28, "UP": 0x26, "TAB": 0x09,
      "BTAB": 0x09, "SPACE": 0x20}
SHIFT_PRESSED = 0x0010


class KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [("bKeyDown", wintypes.BOOL), ("wRepeatCount", wintypes.WORD),
                ("wVirtualKeyCode", wintypes.WORD), ("wVirtualScanCode", wintypes.WORD),
                ("uChar", ctypes.c_wchar), ("dwControlKeyState", wintypes.DWORD)]


class INPUT_RECORD(ctypes.Structure):
    _fields_ = [("EventType", wintypes.WORD), ("Event", KEY_EVENT_RECORD)]


def attach(pid):
    k32.FreeConsole()
    for _ in range(20):
        if k32.AttachConsole(pid):
            return True
        time.sleep(0.3)
    return False


def conin():
    k32.SetConsoleMode(k32.GetStdHandle(-10), 0x0080 | 0x0008)
    return k32.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)


def _write(h, recs):
    n = wintypes.DWORD()
    arr = (INPUT_RECORD * len(recs))(*recs)
    k32.WriteConsoleInputW(h, arr, len(recs), ctypes.byref(n))
    return n.value


def send_text(pid, text):
    if not attach(pid):
        return False
    h = conin()
    if h == -1:
        k32.FreeConsole(); return False
    recs = []
    for ch in text:
        for down in (True, False):
            r = INPUT_RECORD()
            r.EventType = 1
            r.Event.bKeyDown = down
            r.Event.wRepeatCount = 1
            r.Event.wVirtualKeyCode = 0
            r.Event.uChar = ch
            recs.append(r)
    _write(h, recs)
    k32.CloseHandle(h)
    k32.FreeConsole()
    return True


def send_key(pid, name):
    if not attach(pid):
        return False
    h = conin()
    if h == -1:
        k32.FreeConsole(); return False
    vk = VK[name]
    ctrl = SHIFT_PRESSED if name == "BTAB" else 0
    ch = "\r" if name == "ENTER" else ("\x1b" if name == "ESC" else "\x00")
    recs = []
    for down in (True, False):
        r = INPUT_RECORD()
        r.EventType = 1
        r.Event.bKeyDown = down
        r.Event.wRepeatCount = 1
        r.Event.wVirtualKeyCode = vk
        r.Event.uChar = ch
        r.Event.dwControlKeyState = ctrl
        recs.append(r)
    _write(h, recs)
    k32.CloseHandle(h)
    k32.FreeConsole()
    return True


def spawn(cmd, cwd, cols=180, rows=44):
    k32.FreeConsole()
    p = subprocess.Popen(cmd, cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE)
    time.sleep(1.5)
    return p


def window_of(pid):
    res = []

    def cb(hwnd, _):
        q = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(q))
        if q.value == pid and user32.IsWindowVisible(hwnd):
            res.append(hwnd)
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
    return res[0] if res else None


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


def capture(hwnd, path):
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w <= 0 or h <= 0:
        return False, 0, 0
    hdc = user32.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    user32.PrintWindow(hwnd, mdc, 2)
    bi = BIH(); bi.biSize = ctypes.sizeof(BIH)
    bi.biWidth, bi.biHeight = w, -h
    bi.biPlanes, bi.biBitCount = 1, 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB").save(path)
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mdc); user32.ReleaseDC(hwnd, hdc)
    return True, w, h


class CSBI(ctypes.Structure):
    _fields_ = [("dwSize", wintypes._COORD), ("dwCursorPosition", wintypes._COORD),
                ("wAttributes", wintypes.WORD), ("srWindow", wintypes.SMALL_RECT),
                ("dwMaximumWindowSize", wintypes._COORD)]


def read_screen(pid, max_rows=60):
    """读取目标控制台的文字缓冲区，等价于 tmux capture-pane"""
    if not attach(pid):
        return ""
    h = k32.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
    if h == -1:
        k32.FreeConsole(); return ""
    info = CSBI()
    k32.GetConsoleScreenBufferInfo(h, ctypes.byref(info))
    cols = info.dwSize.X
    rows = min(info.dwSize.Y, max_rows)
    buf = ctypes.create_unicode_buffer(cols + 1)
    n = wintypes.DWORD()
    lines = []
    for y in range(rows):
        k32.ReadConsoleOutputCharacterW(h, buf, cols, wintypes._COORD(0, y), ctypes.byref(n))
        lines.append(buf.value[:n.value].rstrip())
    k32.CloseHandle(h)
    k32.FreeConsole()
    return "\n".join(lines)


def resize(pid, cols=190, rows=46):
    """把目标控制台缓冲区与窗口调到指定尺寸"""
    if not attach(pid):
        return False
    h = k32.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
    if h == -1:
        k32.FreeConsole(); return False
    k32.SetConsoleScreenBufferSize(h, wintypes._COORD(cols, rows))
    r = wintypes.SMALL_RECT(0, 0, cols - 1, rows - 1)
    k32.SetConsoleWindowInfo(h, True, ctypes.byref(r))
    k32.CloseHandle(h)
    k32.FreeConsole()
    time.sleep(0.8)
    return True
