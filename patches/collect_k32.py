"""Collect KERNEL32 imports from binaries that need a Win7 fallback."""
import struct
from pathlib import Path

root = Path(r"D:\HermesPortable\Win7\runtime")
NEED = {
    "GetSystemTimePreciseAsFileTime",
    "CreatePseudoConsole",
    "WaitOnAddress",
}


def pe_imports(data: bytes):
    if data[:2] != b"MZ":
        return []
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    coff = e_lfanew + 4
    nsections = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    magic = struct.unpack_from("<H", data, coff + 20)[0]
    opt = coff + 20
    dd_off = opt + (112 if magic == 0x20B else 96)
    import_rva = struct.unpack_from("<I", data, dd_off + 8)[0]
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
    off = rva_to_off(import_rva) if import_rva else None
    if off is None:
        return out
    ordinal_bit = 1 << 63
    while True:
        chunk = data[off:off + 20]
        if len(chunk) < 20 or set(chunk) == {0}:
            break
        oft, _tds, _fwd, name_rva, ft = struct.unpack("<5I", chunk)
        intable = oft or ft
        noff = rva_to_off(name_rva) if name_rva else None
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
        out.append((dll, names))
        off += 20
    return out


k32_needed = set()
synch_files = []
precise_files = []
for path in list(root.rglob("*.pyd")) + list(root.rglob("*.dll")) + list(root.rglob("*.exe")):
    try:
        mods = pe_imports(path.read_bytes())
    except OSError:
        continue
    for dll, names in mods:
        low = dll.lower()
        if low in ("kernel32.dll",) and "GetSystemTimePreciseAsFileTime" in names:
            precise_files.append(str(path.relative_to(root)))
            k32_needed.update(n for n in names if not n.startswith("ord:"))
        if "synch-l1-2-0" in low:
            synch_files.append(str(path.relative_to(root)))
print("PRECISE", len(precise_files))
for p in precise_files:
    print(" ", p)
print("SYNCH", len(synch_files))
for p in synch_files:
    print(" ", p)
print("K32_EXPORTS", len(k32_needed))
for n in sorted(k32_needed):
    print(" ", n)
