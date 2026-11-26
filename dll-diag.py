"""DLL load diagnostic v3 for the Hermes Win7 portable tree.

Run ON the Windows 7 PC via Win7-DLL-Check.bat. Pure stdlib+ctypes.

What we know from the box so far (v1 report, corrected):
  - LoadLibraryExW with LOAD_LIBRARY_SEARCH_* flags returns NULL on the
    box -> the 6.1 loader there lacks the KB2533623 update -> CPython
    falls back to LOAD_WITH_ALTERED_SEARCH_PATH for extension modules.
    That route searches the PYD'S OWN DIRECTORY (not runtime\\python)
    for dependencies - which physical file each import binds to is
    different from the dev host.
  - ALL six Rust wheels fail with "procedure could not be found"
    (the v1 "cryptography OK" was vacuous - plain `import cryptography`
    never loads _rust.pyd).
  - cua-driver.exe: 0xC0000139 STATUS_ENTRYPOINT_NOT_FOUND - it imports
    CoIncrementMTAUsage (ole32), a Windows 8+ API: expected to fail on 6.1.
  - winpty.pyd imports the ConPTY trio (Windows 10 only): expected to
    fail on 6.1; Hermes uses its pipe fallback instead. Not the blocker.
  - rg.exe: 0xC0000005 access violation - separate issue, parked.

v3 therefore:
  - probes KB2533623 (AddDllDirectory) explicitly
  - tries each wheel via THREE routes: flagged, ALTERED_SEARCH_PATH (the
    real CPython route on this box), plain - and reports each result
  - for whichever route loads: per-name GetProcAddress against every
    dependency -> NAMES the exact missing export
  - verifies every shim file exists in every consumer dir on THIS tree
  - imports cryptography.hazmat.bindings._rust explicitly (not vacuous)
  - snapshots in-process modules (System32 shadowing visible)
"""
import ctypes
import os
import struct
import subprocess
import sys
import traceback
from ctypes import wintypes

ROOT = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(ROOT, "DLL-FIX-REPORT.txt")
SP = os.path.join(ROOT, "runtime", "python", "Lib", "site-packages")

K = ctypes.WinDLL("kernel32", use_last_error=True)
K.LoadLibraryW.restype = ctypes.c_void_p
K.LoadLibraryW.argtypes = [ctypes.c_wchar_p]
K.LoadLibraryExW.restype = ctypes.c_void_p
K.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
K.GetModuleHandleW.restype = ctypes.c_void_p
K.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
K.GetProcAddress.restype = ctypes.c_void_p
K.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
K.GetModuleFileNameW.restype = wintypes.DWORD
K.GetModuleFileNameW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD]
K.FreeLibrary.argtypes = [ctypes.c_void_p]

LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR = 0x00000100
LOAD_LIBRARY_SEARCH_DEFAULT_DIRS = 0x00001000
PYD_FLAGS = LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS
ALTERED = 0x00000008  # LOAD_WITH_ALTERED_SEARCH_PATH - CPython's fallback route

R = []
MISSING = []


def line(s=""):
    R.append(s)
    try:
        print(s if s.isascii() else s.encode("ascii", "replace").decode("ascii"))
    except Exception:
        pass


def note_missing(dll, name, needed_by):
    MISSING.append((dll, name, needed_by))
    line("      *** MISSING: %s!%s  (needed by %s) ***" % (dll, name, needed_by))


def modpath(h):
    if not h:
        return "(not loaded)"
    buf = ctypes.create_unicode_buffer(1024)
    if K.GetModuleFileNameW(h, buf, 1024):
        return buf.value
    return "(loaded; path query failed)"


def errname(code):
    names = {126: "ERROR_MOD_NOT_FOUND", 127: "ERROR_PROC_NOT_FOUND",
             87: "ERROR_INVALID_PARAMETER (flags unsupported)",
             193: "ERROR_BAD_EXE_FORMAT", 14001: "SxS config error"}
    return "%d %s" % (code, names.get(code, ""))


def pe_imports(path):
    try:
        d = open(path, "rb").read()
    except OSError as e:
        return {}
    if d[:2] != b"MZ":
        return {}
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    coff = pe + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    optsz = struct.unpack_from("<H", d, coff + 16)[0]
    magic = struct.unpack_from("<H", d, coff + 20)[0]
    opt = coff + 20
    dd = opt + (112 if magic == 0x20B else 96)
    imp_rva = struct.unpack_from("<I", d, dd + 8)[0]
    delay_rva = struct.unpack_from("<I", d, dd + 13 * 8)[0]
    sec = opt + optsz
    sections = []
    for i in range(nsec):
        o = sec + i * 40
        vsz, va, rsz, raw = struct.unpack_from("<IIII", d, o + 8)
        sections.append((va, max(vsz, rsz), raw))

    def r2o(rva):
        for va, span, raw in sections:
            if va <= rva < va + span:
                return raw + (rva - va)
        return None

    def cstr(off):
        e = d.find(b"\0", off)
        return d[off:e].decode("ascii", "replace")

    out = {}
    for rva, stride, isdelay in ((imp_rva, 20, False), (delay_rva, 32, True)):
        if not rva:
            continue
        off = r2o(rva)
        if off is None:
            continue
        while True:
            chunk = d[off:off + stride]
            if len(chunk) < stride or chunk == b"\0" * stride:
                break
            if isdelay:
                name_rva = struct.unpack_from("<I", chunk, 4)[0]
                int_rva = struct.unpack_from("<I", chunk, 12)[0]
            else:
                name_rva = struct.unpack_from("<I", chunk, 12)[0]
                int_rva = struct.unpack_from("<I", chunk, 0)[0] or struct.unpack_from("<I", chunk, 16)[0]
            if not name_rva:
                break
            no = r2o(name_rva)
            if no:
                dll = cstr(no)
                names = set()
                io = r2o(int_rva) if int_rva else None
                if io:
                    while True:
                        t = struct.unpack_from("<Q", d, io)[0]
                        if t == 0:
                            break
                        if t >> 63:
                            names.add("ord#%d" % (t & 0xFFFF))
                        else:
                            ho = r2o(t)
                            if ho:
                                names.add(cstr(ho + 2))
                        io += 8
                out.setdefault(dll, set()).update(names)
            off += stride
    return out


WHEELS = [
    ("pydantic_core", os.path.join(SP, "pydantic_core", "_pydantic_core.cp312-win_amd64.pyd")),
    ("cryptography._rust", None),  # special: explicit pyd import, path resolved later
    ("jiter", os.path.join(SP, "jiter", "jiter.cp312-win_amd64.pyd")),
    ("watchfiles", os.path.join(SP, "watchfiles", "_rust_notify.cp312-win_amd64.pyd")),
    ("anydoc", os.path.join(SP, "anydoc", "_anydoc.pyd")),
    ("nemo_relay", os.path.join(SP, "nemo_relay", "_native.pyd")),
    ("winpty", os.path.join(SP, "winpty", "winpty.cp312-win_amd64.pyd")),
]
for i, (tag, p) in enumerate(WHEELS):
    if p is None:
        WHEELS[i] = (tag, os.path.join(SP, "cryptography", "hazmat", "bindings", "_rust.pyd"))

SHIM_CHECK = [
    ("bcprngshim_w7x64.dll", ["pydantic_core", "cryptography/hazmat/bindings", "jiter",
                              "watchfiles", "anydoc", "nemo_relay", "winpty"]),
    ("kernwin7.dll", ["pydantic_core", "watchfiles", "nemo_relay"]),
    ("api-ms-win-core-synch-l1-2-0.dll", ["pydantic_core", "cryptography/hazmat/bindings",
                                          "jiter", "watchfiles", "anydoc", "nemo_relay", "winpty"]),
]

line("Hermes Win7 portable - DLL load diagnostic v3")
try:
    mv = sys.getwindowsversion()
    line("os: %d.%d.%d platform=%d sp=%r  python: %s" % (
        mv.major, mv.minor, mv.build, mv.platform, mv.service_pack, sys.version.split()[0]))
except Exception:
    pass
line("tree: %s" % ROOT)
line()

# ---- 0. loader capabilities
line("=== 0. LOADER CAPABILITIES ===")
h = K.GetModuleHandleW("kernel32.dll")
has_adddll = bool(K.GetProcAddress(h, b"AddDllDirectory"))
line("kernel32!AddDllDirectory: %s  (KB2533623 loader update: %s)" % (
    "present" if has_adddll else "MISSING",
    "installed" if has_adddll else "NOT installed -> CPython uses LOAD_WITH_ALTERED_SEARCH_PATH for pyds"))
h2 = K.LoadLibraryExW("ntdll.dll", None, PYD_FLAGS)
line("LoadLibraryExW(flags): %s" % ("OK" if h2 else "FAIL " + errname(ctypes.get_last_error())))
if h2:
    K.FreeLibrary(h2)
line()

# ---- 1. shim presence on THIS tree
line("=== 1. SHIM FILES PRESENT IN WHEEL DIRS (this tree) ===")
for shim, dirs in SHIM_CHECK:
    for d in dirs:
        p = os.path.join(SP, d.replace("/", os.sep), shim)
        line("  %-6s %s" % ("OK" if os.path.exists(p) else "MISS", os.path.relpath(p, ROOT)))
line()

# ---- 2. in-process modules
line("=== 2. IN-PROCESS MODULES (snapshot) ===")
try:
    TH32CS_SNAPMODULE = 0x00000008

    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("th32ModuleID", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("GlblcntUsage", wintypes.DWORD),
                    ("ProccntUsage", wintypes.DWORD), ("modBaseAddr", ctypes.c_void_p),
                    ("modBaseSize", wintypes.DWORD), ("hModule", ctypes.c_void_p),
                    ("szModule", ctypes.c_wchar * 256), ("szExePath", ctypes.c_wchar * 260)]

    K.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    K.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    K.Module32FirstW.restype = wintypes.BOOL
    K.Module32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MODULEENTRY32W)]
    K.Module32NextW.restype = wintypes.BOOL
    K.Module32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MODULEENTRY32W)]
    snap = K.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, 0)
    me = MODULEENTRY32W()
    me.dwSize = ctypes.sizeof(MODULEENTRY32W)
    n = 0
    if K.Module32FirstW(snap, ctypes.byref(me)):
        while True:
            line("  %-44s %s" % (me.szModule, me.szExePath))
            n += 1
            if not K.Module32NextW(snap, ctypes.byref(me)):
                break
    line("  (%d modules)" % n)
    K.CloseHandle(ctypes.c_void_p(snap))
except Exception:
    line("  snapshot failed: %r" % (traceback.format_exc(),))
line()

# ---- 3. per-wheel: three routes + per-name resolution
line("=== 3. WHEELS: THREE LOAD ROUTES + PER-NAME RESOLUTION ===")
for tag, path in WHEELS:
    line()
    line("--- %s" % tag)
    if not os.path.exists(path):
        line("  FILE MISSING: %s" % path)
        continue
    results = {}
    for rname, flags in (("flagged", PYD_FLAGS), ("altered(CPython route)", ALTERED), ("plain", 0)):
        ctypes.set_last_error(0)
        if flags:
            h = K.LoadLibraryExW(path, None, flags)
        else:
            h = K.LoadLibraryW(path)
        e = ctypes.get_last_error()
        results[rname] = h
        line("  route %-26s %s" % (rname, "OK" if h else "FAIL " + errname(e)))
    h = results.get("altered(CPython route)") or results.get("plain") or results.get("flagged")
    if not h:
        line("  (no route loaded the pyd; per-name walk still attempted below)")
    imports = pe_imports(path)
    for dll in sorted(imports):
        ctypes.set_last_error(0)
        hd = K.LoadLibraryW(dll)
        ed = ctypes.get_last_error()
        if not hd:
            line("  dep %-42s LOAD FAIL %s" % (dll, errname(ed)))
            note_missing(dll, "<whole DLL>", tag)
            continue
        miss = [f for f in sorted(imports[dll]) if not f.startswith("ord#")
                and not K.GetProcAddress(hd, f.encode("ascii", "replace"))]
        if miss:
            line("  dep %-42s binds %s" % (dll, modpath(hd)))
            for m in miss:
                note_missing(dll, m, tag)
        else:
            line("  dep %-42s OK (%d names; binds %s)" % (dll, len(imports[dll]), modpath(hd)))
    if h:
        K.FreeLibrary(h)

# ---- 4. real CPython imports (explicit, not vacuous)
line()
line("=== 4. REAL IMPORTS (explicit pyd imports) ===")
line("--- importing cryptography.hazmat.bindings._rust explicitly")
try:
    import cryptography.hazmat.bindings._rust  # noqa: F401
    line("  OK")
except Exception as ex:
    line("  FAIL: %s" % ex)
for tag, _ in WHEELS:
    if tag.startswith("cryptography"):
        continue
    try:
        __import__(tag)
        line("import %-14s OK" % tag)
    except Exception as ex:
        line("import %-14s FAIL: %s" % (tag, ex))
try:
    import openai
    openai.OpenAI(api_key="sk-diag", base_url="http://127.0.0.1:9")
    line("OpenAI client init: OK")
except Exception as ex:
    line("OpenAI client init FAIL: %s" % ex)
line()
line("EXPECTED failures on 6.1 (NOT the model-connection blocker):")
line("  winpty - ConPTY trio (CreatePseudoConsole etc., Win10-only);")
line("  Hermes uses its pipe fallback on Windows 7.")
line("  cua-driver.exe - CoIncrementMTAUsage (ole32, Win8-only) among others;")
line("  computer_use on 6.1 is a known separate limitation.")
line()

# ---- 5. exe walk for cua-driver (confirm CoIncrementMTAUsage is the killer)
line("=== 5. CUA-DRIVER DEPENDENCY CHECK (0xC0000139 explanation) ===")
cdp = os.path.join(ROOT, "runtime", "cua-driver", "cua-driver.exe")
if os.path.exists(cdp):
    for dll in sorted(pe_imports(cdp)):
        ctypes.set_last_error(0)
        hd = K.LoadLibraryW(dll)
        ed = ctypes.get_last_error()
        if not hd:
            line("  dep %-42s LOAD FAIL %s" % (dll, errname(ed)))
            note_missing(dll, "<whole DLL>", "cua-driver.exe")
            continue
        miss = [f for f in sorted(pe_imports(cdp)[dll]) if not f.startswith("ord#")
                and not K.GetProcAddress(hd, f.encode("ascii", "replace"))]
        if miss:
            line("  dep %-42s binds %s" % (dll, modpath(hd)))
            for m in miss:
                note_missing(dll, m, "cua-driver.exe")
        else:
            line("  dep %-42s OK" % dll)
else:
    line("  cua-driver.exe missing")

# ---- summary
line()
line("=" * 68)
line("SUMMARY - missing exports/DLLs found on this host (deduped):")
seen = set()
for dll, name, needed_by in MISSING:
    if (dll, name) in seen:
        continue
    seen.add((dll, name))
    line("  %s!%s" % (dll, name))
line("=" * 68)

try:
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(R) + "\n")
    print("Report written to " + REPORT)
except Exception:
    traceback.print_exc()