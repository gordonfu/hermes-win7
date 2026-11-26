"""Survey cua-driver binaries for imports Windows 7 cannot resolve."""
import struct
import sys
from pathlib import Path

root = Path(r"D:\HermesPortable\Win7\runtime\cua-driver")

WIN7_OK = {
    "kernel32.dll", "ntdll.dll", "user32.dll", "gdi32.dll", "advapi32.dll",
    "ws2_32.dll", "crypt32.dll", "bcrypt.dll", "ole32.dll", "oleaut32.dll",
    "shell32.dll", "secur32.dll", "shlwapi.dll", "msvcrt.dll", "comctl32.dll",
    "comdlg32.dll", "winmm.dll", "setupapi.dll", "version.dll", "wininet.dll",
    "urlmon.dll", "rpcrt4.dll", "sechost.dll", "mswsock.dll", "iphlpapi.dll",
    "dnsapi.dll", "userenv.dll", "usp10.dll", "powrprof.dll", "dbghelp.dll",
    "dbgcore.dll", "vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll",
    "dwmapi.dll", "uxtheme.dll", "oleacc.dll", "propsys.dll", "wevtapi.dll",
    "wtsapi32.dll", "psapi.dll", "pdh.dll", "odbc32.dll", "msi.dll",
    "cabinet.dll", "sfc.dll", "dxgi.dll", "d3d11.dll", "d3d10.dll",
    # UIA client stack (Win7 has UI Automation):
    "uiautomationcore.dll", "atl.dll", "activeds.dll", "aclui.dll",
    "apphelp.dll", "kernelbase.dll", "winbrand.dll", "esent.dll",
}
PREFIX_OK = ("api-ms-win-crt-", "ext-ms-")
# functions Windows 7 lacks (Win8+/Win10+)
BAD_FUNCS = {
    "WaitOnAddress", "WakeByAddressSingle", "WakeByAddressAll",
    "GetSystemTimePreciseAsFileTime",
    "CreatePseudoConsole", "ResizePseudoConsole", "ClosePseudoConsole",
    "InitializeProcThreadAttributeList", "UpdateProcThreadAttribute",
    "DeleteProcThreadAttributeList",
    "SetThreadDescription", "GetThreadDescription",
    "PrefetchVirtualMemory", "DiscardVirtualMemory", "OfferVirtualMemory",
    "ReclaimVirtualMemory", "QueryInterruptTime", "QueryUnbiasedInterruptTime",
    "GetOverlappedResultEx", "SetProcessMitigationPolicy",
    "GetProcessMitigationPolicy", "CreateFile2", "CopyFile2",
    "SetThreadErrorMode",  # actually Win7 OK (6.1+) — kept out of BAD below
    "FindFirstFileExW",  # Win7 HAS it (FindExInfoBasic is Win7+)
    "GetCurrentThreadStackLimits",
    "SetProcessDefaultCpuSets", "GetSystemCpuSetInformation",
    "TryAcquireSRWLockExclusive", "TryAcquireSRWLockShared",
    "SleepConditionVariableSRW",  # Win7 HAS these (6.0+)
}
REALLY_BAD = {
    "WaitOnAddress", "WakeByAddressSingle", "WakeByAddressAll",
    "GetSystemTimePreciseAsFileTime",
    "CreatePseudoConsole", "ResizePseudoConsole", "ClosePseudoConsole",
    "InitializeProcThreadAttributeList", "UpdateProcThreadAttribute",
    "DeleteProcThreadAttributeList",
    "SetThreadDescription", "GetThreadDescription",
    "PrefetchVirtualMemory", "DiscardVirtualMemory", "OfferVirtualMemory",
    "ReclaimVirtualMemory", "QueryInterruptTime", "QueryUnbiasedInterruptTime",
    "GetOverlappedResultEx", "GetCurrentThreadStackLimits",
}
BAD_DLLS = {
    "bcryptprimitives.dll",  # Win8+
    "api-ms-win-core-synch-l1-2-0.dll",  # Win8+
    "api-ms-win-core-path-l1-1-0.dll",  # Win8+ (shim exists for python)
    "kernelbase.dll",  # NOT a real import target on Win7 loader for most funcs
}


def pe_imports(data: bytes):
    if data[:2] != b"MZ":
        return []
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        return []
    coff = e_lfanew + 4
    nsections = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    magic = struct.unpack_from("<H", data, coff + 20)[0]
    opt = coff + 20
    dd_off = opt + (112 if magic == 0x20B else 96)
    import_rva = struct.unpack_from("<I", data, dd_off + 8)[0]
    delay_rva = struct.unpack_from("<I", data, dd_off + 13 * 8)[0]
    sec_off = opt + opt_size
    sections = []
    for i in range(nsections):
        off = sec_off + i * 40
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append((va, max(vsize, rawsize), rawptr))

    def rva_to_off(rva):
        for va, span, rawptr in sections:
            if va <= rva < va + span:
                return rawptr + (rva - va)
        return None

    def read_cstr(off):
        end = data.find(b"\0", off)
        return data[off:end].decode("ascii", "replace")

    out = []
    for rva, delay in ((import_rva, False), (delay_rva, True)):
        if not rva:
            continue
        off = rva_to_off(rva)
        if off is None:
            continue
        stride = 32 if delay else 20
        ordinal_bit = 1 << 63
        while True:
            chunk = data[off:off + stride]
            if len(chunk) < stride or set(chunk) == {0}:
                break
            if delay:
                name_rva = struct.unpack("<I", chunk[4:8])[0]
                intable = struct.unpack("<I", chunk[16:20])[0]
            else:
                oft, _tds, _fwd, name_rva, ft = struct.unpack("<5I", chunk)
                intable = oft or ft
            if not name_rva:
                break
            noff = rva_to_off(name_rva)
            dll = read_cstr(noff) if noff else "?"
            names = []
            if intable:
                ioff = rva_to_off(intable)
                if ioff:
                    while True:
                        thunk = struct.unpack_from("<Q", data, ioff)[0]
                        if thunk == 0:
                            break
                        if thunk >= ordinal_bit:
                            names.append("ord:%d" % (thunk % 65536))
                        else:
                            no = rva_to_off(thunk)
                            if no:
                                names.append(read_cstr(no + 2))
                        ioff += 8
            out.append((dll, names, delay))
            off += stride
    return out


problems = {}
for path in sorted(root.rglob("*")):
    if path.suffix.lower() not in {".exe", ".dll", ".node"}:
        continue
    try:
        mods = pe_imports(path.read_bytes())
    except OSError:
        continue
    for dll, names, delay in mods:
        low = dll.lower()
        label = path.name + (" DELAY" if delay else " HARD")
        if low in BAD_DLLS:
            problems.setdefault(low, []).append((label, names))
        elif low not in WIN7_OK and not low.startswith(PREFIX_OK):
            problems.setdefault("?" + dll, []).append((label, names))
        else:
            badf = [n for n in names if n in REALLY_BAD]
            if badf and low == "kernel32.dll":
                problems.setdefault("kernel32-missing-funcs", []).append((label, badf))

print("PROBLEM DLLS/FUNCS:")
for k, v in problems.items():
    print("\n==", k)
    for label, names in v:
        print("  ", label, "->", names[:12], "..." if len(names) > 12 else "")
if not problems:
    print("  (none — all imports resolvable on Win7 SP1+UCRT)")