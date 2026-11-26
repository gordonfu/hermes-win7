"""List hard imports of APIs that Windows 7 does not provide."""
import struct
from pathlib import Path

# Names confirmed absent on Windows 7 (present on Windows 8+ or 10+).
MISSING = {
    "WaitOnAddress",
    "WakeByAddressSingle",
    "WakeByAddressAll",
    "GetSystemTimePreciseAsFileTime",
    "CreatePseudoConsole",
    "ResizePseudoConsole",
    "ClosePseudoConsole",
    "InitializeProcThreadAttributeList",
    "UpdateProcThreadAttribute",
    "DeleteProcThreadAttributeList",
    "GetCurrentThreadStackLimits",
    "SetThreadDescription",
    "GetThreadDescription",
    "DiscardVirtualMemory",
    "OfferVirtualMemory",
    "ReclaimVirtualMemory",
    "PrefetchVirtualMemory",
    "QueryInterruptTime",
    "QueryUnbiasedInterruptTime",
    "GetOverlappedResultEx",
    "SetProcessMitigationPolicy",
    "GetProcessMitigationPolicy",
    "CreateFile2",
    "CopyFile2",
    "GetFileInformationByHandleEx",
    "SetFileInformationByHandle",
    "FindFirstFileExW",
    "InitializeSynchronizationBarrier",
    "EnterSynchronizationBarrier",
    "DeleteSynchronizationBarrier",
    "SleepConditionVariableSRW",
    "InitializeConditionVariable",
    "WakeAllConditionVariable",
    "WakeConditionVariable",
    "SleepConditionVariableCS",
    "TryAcquireSRWLockExclusive",
    "InitializeSRWLock",
    "AcquireSRWLockExclusive",
    "ReleaseSRWLockExclusive",
    "AcquireSRWLockShared",
    "ReleaseSRWLockShared",
    "TryAcquireSRWLockShared",
}


def pe_imports(data: bytes):
    if data[:2] != b"MZ":
        return [], []
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        return [], []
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

    def parse_dir(rva, delay=False):
        out = []
        if not rva:
            return out
        off = rva_to_off(rva)
        if off is None:
            return out
        stride = 32 if delay else 20
        while True:
            chunk = data[off:off + stride]
            if len(chunk) < stride or set(chunk) == {0}:
                break
            if delay:
                fields = struct.unpack("<8I", chunk)
                name_rva = fields[1]
                intable = fields[4]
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
                    ordinal_bit = 1 << 63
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
            out.append((dll, names))
            off += stride
        return out

    return parse_dir(import_rva, False), parse_dir(delay_rva, True)


root = Path(r"D:\HermesPortable\Win7\runtime")
bins = []
for pat in ("*.dll", "*.pyd", "*.exe"):
    bins.extend(root.rglob(pat))

print("scanning", len(bins), "binaries")
for path in bins:
    try:
        data = path.read_bytes()
    except OSError:
        continue
    hard, delay = pe_imports(data)
    hits = []
    for label, mods in (("HARD", hard), ("DELAY", delay)):
        for dll, names in mods:
            bad = [n for n in names if n in MISSING or n.startswith("PathCch") or n.startswith("CreatePseudo")]
            # also flag api-ms imports that are not the path shim already shipped
            if dll.lower().startswith("api-ms-win-") and "path-l1-1-0" not in dll.lower():
                bad = names or ["(ordinal/empty)"]
            if bad:
                hits.append((label, dll, bad))
    if hits:
        print("\n==", path.relative_to(root))
        for label, dll, bad in hits:
            shown = ", ".join(bad[:12])
            extra = "" if len(bad) <= 12 else " +" + str(len(bad) - 12)
            print(" ", label, dll, shown + extra)
