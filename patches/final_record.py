"""Append utilities record to Win7 VERSION.txt + sweep stray processes."""
import ctypes
import subprocess
from pathlib import Path
from ctypes import wintypes

p = Path(r"D:\HermesPortable\Win7\VERSION.txt")
block = (
    "\r\n"
    "Utilities (2026-10-02, clean-room verified on PATH=System32):\r\n"
    "  MinGit 2.46.2 x64 (runtime" + "\\" * 2 + "git; last Git for Windows supporting Win7)\r\n"
    "    zip sha256 0dca60869825ceb8b6108be69f0c536174fbca45e11300f2c14c34632d8238ed\r\n"
    "    all 87 exes surveyed: zero Win8+ imports (no shims needed)\r\n"
    "  ripgrep 15.2.0 (runtime" + "\\" * 2 + "rg; shims beside rg.exe: bcryptprimitives,\r\n"
    "    api-ms-win-core-synch-l1-2-0; no kernel32 rename needed)\r\n"
    "  Launchers prepend git" + "\\" * 2 + "cmd + git" + "\\" * 2 + "mingw64" + "\\" * 2 +
    "bin + git" + "\\" * 2 + "usr" + "\\" * 2 + "bin\r\n"
    "  doctor clean-room: git, rg, Node.js, agent-browser, browser, browser-cdp,\r\n"
    "    computer_use all pass\r\n"
)
with open(p, "a", encoding="utf-8", newline="") as f:
    f.write(block)
print("Win7 VERSION.txt updated")

# ---- stray portable-tree process sweep ----
k32 = ctypes.windll.kernel32


class PE32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


def full_path(pid):
    h = k32.OpenProcess(0x1000, False, pid)
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(2048)
        size = wintypes.DWORD(2048)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
    finally:
        k32.CloseHandle(h)
    return None


snap = k32.CreateToolhelp32Snapshot(2, 0)
e = PE32W()
e.dwSize = ctypes.sizeof(PE32W)
strays = []
have = k32.Process32FirstW(snap, ctypes.byref(e))
while have:
    n = e.szExeFile.lower()
    if n in ("chrome.exe", "agent-browser-win32-x64.exe", "cua-driver.exe"):
        img = full_path(e.th32ProcessID) or ""
        if "hermesportable" in img.lower():
            strays.append((e.th32ProcessID, img))
    have = k32.Process32NextW(snap, ctypes.byref(e))
k32.CloseHandle(snap)
print("stray portable-tree processes:", strays if strays else "none")
for pid, img in strays:
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    print("killed", pid)