"""Launch the portable Hermes Agent without a drive-letter-locked venv.

The batch files set HERMES_HOME and PYTHONPATH before starting this file.
Do not run the upstream install.ps1 from this folder — it writes to the
Windows user profile and is not portable.
"""
import sys


def _disarm_win7_utf8_console() -> None:
    """Pre-Win8 conhost + console code page 65001 is a crash trap.

    Windows 7's console host fails every non-ASCII console write with
    ERROR_GEN_FAILURE (WinError 31, "A device attached to the system is not
    functioning") while the console sits at CP_UTF8 — even through
    WriteConsoleW, which is otherwise codepage-independent. ASCII writes
    succeed. On the real Win7 test box this killed the startup banner at its
    first box-drawing character and Hermes exited with code 120 (CPython's
    "stdout flush failed" status). Windows 8 (6.2) rewrote conhost, so the
    problem only exists at 6.0/6.1.

    Hermes no longer flips the console to 65001 on those systems (see
    hermes_cli/stdio.py), but the console may ALREADY be at 65001 — a
    registry default, a cmd AutoRun, a manual chcp. Restore the OEM page
    before any output. No-op without a real console on stdout.
    """
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        mv = sys.getwindowsversion()
        if (mv.major, mv.minor) > (6, 1):
            return  # Win8+ conhost: CP_UTF8 writes are safe
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return  # stdout is not a real console (redirected/service)
        if kernel32.GetConsoleOutputCP() != 65001:
            return  # not the poisoned configuration
        oem = kernel32.GetOEMCP()
        kernel32.SetConsoleCP(oem)
        kernel32.SetConsoleOutputCP(oem)
    except Exception:
        pass  # best-effort guard; never block startup


def _force_truetype_console_font() -> None:
    """Win7 bitmap (raster) consoles render box-drawing glyphs DOUBLE-CELL.

    With the default raster font ("Terminal") on a DBCP system (e.g. CP950),
    U+2500..U+257F occupy TWO console cells each. Every width computation in
    the TUI (prompt_toolkit layout, rich panels, shutil sizes) counts them as
    one cell, so on such consoles every drawn row overflows the real width,
    wraps, and desynchronises the renderer: duplicated status-bar rows per
    repaint, frames that do not close, rules split across lines (observed on
    the real Win7 box, 2026-10-08: rule rows of 41 cells for an 80-cell
    console, first-part + box-char-count = console width in every mis-split).

    TrueType console fonts render the box-drawing range single-cell. So on
    Windows <= 6.1, if the current font renders '─' double-cell, switch to
    the first installed candidate that renders it single-cell. CJK-capable
    fonts come first on CJK systems so the user's language keeps rendering.
    A live write-and-measure probe (write N glyphs, read the cursor advance)
    verifies each candidate before accepting it.
    """
    import ctypes
    from ctypes import wintypes

    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    except Exception:
        return
    try:
        mv = sys.getwindowsversion()
        if (mv.major, mv.minor) > (6, 1):
            return  # Win8+ conhost renders box glyphs single-cell already
        handle = kernel32.GetStdHandle(-11)
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return  # no real console

        class COORD(ctypes.Structure):
            _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]

        class CONSOLE_FONT_INFOEX(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("nFont", wintypes.DWORD),
                        ("dwFontSize", COORD), ("FontFamily", wintypes.UINT),
                        ("FontWeight", wintypes.UINT),
                        ("FaceName", ctypes.c_wchar * 32)]

        kernel32.GetCurrentConsoleFontEx.restype = wintypes.BOOL
        kernel32.GetCurrentConsoleFontEx.argtypes = [
            wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p]
        kernel32.SetCurrentConsoleFontEx.restype = wintypes.BOOL
        kernel32.SetCurrentConsoleFontEx.argtypes = [
            wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p]

        def glyph_cells_per_char(ch="\u2500", count=20):
            """How many console cells one box glyph occupies, measured live."""
            try:
                class CSBI(ctypes.Structure):
                    _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD),
                                ("wAttributes", wintypes.WORD),
                                ("srWindow", wintypes.SMALL_RECT),
                                ("dwMaximumWindowSize", COORD)]

                info = CSBI()
                if not kernel32.GetConsoleScreenBufferInfo(
                        handle, ctypes.byref(info)):
                    return None
                col, row = info.dwCursorPosition.X, info.dwCursorPosition.Y
                room = info.dwSize.X - col - 1
                n = min(count, max(4, room))
                if n < 4:
                    return None
                kernel32.SetConsoleCursorPosition.restype = wintypes.BOOL
                kernel32.SetConsoleCursorPosition.argtypes = [
                    wintypes.HANDLE, COORD]
                kernel32.SetConsoleCursorPosition(handle, COORD(col, row))
                s = ch * n
                written = wintypes.DWORD()
                ok = kernel32.WriteConsoleW(
                    handle, ctypes.c_wchar_p(s), n, ctypes.byref(written), None)
                if not ok or written.value != n:
                    # restore cursor and bail
                    kernel32.SetConsoleCursorPosition(handle, COORD(col, row))
                    return None
                after = CSBI()
                kernel32.GetConsoleScreenBufferInfo(handle, ctypes.byref(after))
                advanced = after.dwCursorPosition.X - col
                # erase the probe and restore the cursor
                kernel32.FillConsoleOutputCharacterW.restype = wintypes.BOOL
                kernel32.FillConsoleOutputCharacterW.argtypes = [
                    wintypes.HANDLE, wintypes.WCHAR, wintypes.DWORD, COORD,
                    ctypes.POINTER(wintypes.DWORD)]
                kernel32.FillConsoleOutputCharacterW(
                    handle, " ", max(advanced, n), COORD(col, row),
                    ctypes.byref(written))
                kernel32.SetConsoleCursorPosition(handle, COORD(col, row))
                return advanced / float(n)
            except Exception:
                return None

        cells = glyph_cells_per_char()
        if cells is None or cells <= 1.01:
            return  # already single-cell (TrueType) or unmeasurable

        oem = kernel32.GetOEMCP()
        if oem in (950, 936, 932, 949):
            candidates = ["MingLiU", "NSimSun", "Consolas", "Lucida Console"]
        else:
            candidates = ["Consolas", "Lucida Console", "MingLiU"]

        for face in candidates:
            for size_x, size_y in ((0, 16), (8, 16), (0, 0)):
                cfi = CONSOLE_FONT_INFOEX()
                cfi.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
                cfi.nFont = 0
                cfi.dwFontSize.X = size_x
                cfi.dwFontSize.Y = size_y
                cfi.FontFamily = 54  # FF_MODERN | TMPF_TRUETYPE
                cfi.FontWeight = 400  # FW_NORMAL
                cfi.FaceName = face
                if not kernel32.SetCurrentConsoleFontEx(
                        ctypes.c_void_p(handle), False, ctypes.byref(cfi)):
                    break  # font rejected -> next candidate
                cells = glyph_cells_per_char()
                if cells is not None and cells <= 1.01:
                    return  # box glyphs now single-cell; layout math is sound
                # font accepted but still double-cell -> next size/candidate
    except Exception:
        pass  # best-effort cosmetic fix; never block startup


def _normalize_console_geometry() -> None:
    """On Win7, make the console buffer width equal the window width.

    A Win7 cmd console can have a screen buffer WIDER than the visible window
    (horizontal scroll). Width consumers then disagree: prompt_toolkit's
    Win32Output sizes from the visible window (srWindow), rich / shutil from
    os.get_terminal_size (also srWindow) — but any layout cached before a
    resize or measured through GetConsoleScreenBufferInfo.dwSize sees the
    buffer width. Two different widths in one console make every drawn row
    wrap at the wrong point (observed on the box: rules split 41+41 on an
    80-cell window). Removing the horizontal scroll makes every measurement
    agree by construction. No-op when they already match or without a console.
    """
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        mv = sys.getwindowsversion()
        if (mv.major, mv.minor) > (6, 1):
            return
        handle = kernel32.GetStdHandle(-11)
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return

        class COORD(ctypes.Structure):
            _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]

        class SMALL_RECT(ctypes.Structure):
            _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT),
                        ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]

        class CSBI(ctypes.Structure):
            _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD),
                        ("wAttributes", wintypes.WORD), ("srWindow", SMALL_RECT),
                        ("dwMaximumWindowSize", COORD)]

        info = CSBI()
        kernel32.GetConsoleScreenBufferInfo.restype = wintypes.BOOL
        kernel32.GetConsoleScreenBufferInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        if not kernel32.GetConsoleScreenBufferInfo(handle, ctypes.byref(info)):
            return
        win_w = info.srWindow.Right - info.srWindow.Left + 1
        buf_w, buf_h = info.dwSize.X, info.dwSize.Y
        if buf_w == win_w:
            return  # already consistent
        # Shrink the buffer to the window width (never below 80 columns).
        new_w = max(win_w, 80)
        if new_w >= buf_w:
            return
        kernel32.SetConsoleScreenBufferSize.restype = wintypes.BOOL
        kernel32.SetConsoleScreenBufferSize.argtypes = [wintypes.HANDLE, COORD]
        kernel32.SetConsoleScreenBufferSize(handle, COORD(new_w, buf_h))
        # Re-clamp the window to the (possibly new) buffer width.
        kernel32.SetConsoleWindowInfo.restype = wintypes.BOOL
        kernel32.SetConsoleWindowInfo.argtypes = [wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p]
        rect = SMALL_RECT(0, 0, new_w - 1, info.srWindow.Bottom - info.srWindow.Top)
        kernel32.SetConsoleWindowInfo(handle, True, ctypes.byref(rect))
    except Exception:
        pass  # best-effort; never block startup


def main_entry() -> int:
    sys.argv[0] = "hermes"
    _disarm_win7_utf8_console()
    _normalize_console_geometry()
    _force_truetype_console_font()
    from hermes_cli.main import main
    return main()


if __name__ == "__main__":
    raise SystemExit(main_entry())