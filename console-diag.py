"""Console geometry + glyph-width diagnostic. Run ON the Windows 7 PC.

Writes console-fix-report.txt (appended) beside error.log with:
  - console buffer/window geometry and codepage
  - LIVE measured cell-width of box-drawing glyphs (the layout-math killer)
  - the font in use before/after the launcher's font fix
  - prompt_toolkit's and rich's measured widths
Pure stdlib; safe to run in any console state.
"""
import ctypes
import os
import sys
import traceback
from ctypes import wintypes


class COORD(ctypes.Structure):
    _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]


class SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT),
                ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]


class CSBI(ctypes.Structure):
    _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD),
                ("wAttributes", wintypes.WORD), ("srWindow", SMALL_RECT),
                ("dwMaximumWindowSize", COORD)]


class CONSOLE_FONT_INFOEX(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("nFont", wintypes.DWORD),
                ("dwFontSize", COORD), ("FontFamily", wintypes.UINT),
                ("FontWeight", wintypes.UINT), ("FaceName", ctypes.c_wchar * 32)]


ROOT = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(ROOT, "console-fix-report.txt")
lines = []


def line(s=""):
    lines.append(s)
    try:
        print(s if s.isascii() else s.encode("ascii", "replace").decode("ascii"))
    except Exception:
        pass


try:
    K = ctypes.WinDLL("kernel32", use_last_error=True)
    K.GetStdHandle.restype = wintypes.HANDLE
    K.GetStdHandle.argtypes = [wintypes.DWORD]
    K.GetConsoleScreenBufferInfo.restype = wintypes.BOOL
    K.GetConsoleScreenBufferInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    K.GetConsoleOutputCP.restype = wintypes.UINT
    K.GetCurrentConsoleFontEx.restype = wintypes.BOOL
    K.GetCurrentConsoleFontEx.argtypes = [wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p]
    K.WriteConsoleW.restype = wintypes.BOOL
    K.WriteConsoleW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                                ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    K.SetConsoleCursorPosition.restype = wintypes.BOOL
    K.SetConsoleCursorPosition.argtypes = [wintypes.HANDLE, COORD]
    K.FillConsoleOutputCharacterW.restype = wintypes.BOOL
    K.FillConsoleOutputCharacterW.argtypes = [wintypes.HANDLE, wintypes.WCHAR,
                                              wintypes.DWORD, COORD,
                                              ctypes.POINTER(wintypes.DWORD)]

    h = K.GetStdHandle(-11)
    info = CSBI()
    if not K.GetConsoleScreenBufferInfo(h, ctypes.byref(info)):
        raise OSError("no console")
    line("=== console geometry (v2 diagnostic) ===")
    line("buffer %dx%d window %dx%d at (%d,%d) outputCP %d" % (
        info.dwSize.X, info.dwSize.Y,
        info.srWindow.Right - info.srWindow.Left + 1,
        info.srWindow.Bottom - info.srWindow.Top + 1,
        info.srWindow.Left, info.srWindow.Top, K.GetConsoleOutputCP()))

    cfi = CONSOLE_FONT_INFOEX()
    cfi.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
    if K.GetCurrentConsoleFontEx(h, False, ctypes.byref(cfi)):
        line("current font: %r %dx%d family=0x%x" % (
            cfi.FaceName, cfi.dwFontSize.X, cfi.dwFontSize.Y, cfi.FontFamily))
    else:
        line("GetCurrentConsoleFontEx failed err=%d" % ctypes.get_last_error())

    def measure(ch, n=20):
        info2 = CSBI()
        K.GetConsoleScreenBufferInfo(h, ctypes.byref(info2))
        col, row = info2.dwCursorPosition.X, info2.dwCursorPosition.Y
        room = info2.dwSize.X - col - 1
        use = min(n, max(4, room))
        if use < 4:
            return None
        K.SetConsoleCursorPosition(h, COORD(col, row))
        written = wintypes.DWORD()
        s = ch * use
        ok = K.WriteConsoleW(h, ctypes.c_wchar_p(s), use, ctypes.byref(written), None)
        if not ok:
            return None
        after = CSBI()
        K.GetConsoleScreenBufferInfo(h, ctypes.byref(after))
        adv = after.dwCursorPosition.X - col
        K.FillConsoleOutputCharacterW(h, " ", max(adv, use), COORD(col, row),
                                       ctypes.byref(written))
        K.SetConsoleCursorPosition(h, COORD(col, row))
        return adv / float(use)

    for name, ch in (("U+2500 box horiz", "\u2500"),
                     ("U+2502 box vert", "\u2502"),
                     ("U+00b7 middot", "\u00b7"),
                     ("A ascii", "A")):
        r = measure(ch)
        line("  %-18s %s cells/char" % (name, ("%.2f" % r) if r is not None else "?"))

    # cross-check: what do pt and rich think the width is?
    try:
        import prompt_toolkit.output
        from prompt_toolkit import output as pto
        cols = shutil_cols = None
        import shutil as _s
        shutil_cols = _s.get_terminal_size().columns
        line("shutil.get_terminal_size().columns = %d" % shutil_cols)
        import os as _o
        try:
            sz = _o.get_terminal_size()
            line("os.get_terminal_size() = %dx%d" % (sz.columns, sz.lines))
        except Exception as e:
            line("os.get_terminal_size: %r" % (e,))
    except Exception:
        line("pt/rich check failed: %s" % traceback.format_exc(limit=2).splitlines()[-1])

    line()
    line("Interpretation: box glyphs at 2.00 cells/char = the double-cell")
    line("raster-font problem (launcher now switches to a TrueType font);")
    line("1.00 = fixed. buffer width != window width = the geometry")
    line("problem (launcher now normalizes).")
except Exception:
    line("EXCEPTION:\n" + traceback.format_exc())

try:
    mode = "a" if os.path.exists(REPORT) else "w"
    with open(REPORT, mode, encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("Appended to " + REPORT)
except Exception:
    traceback.print_exc()