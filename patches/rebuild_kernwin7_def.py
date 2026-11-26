"""Harvest every function imported from kernwin7.dll by ANY binary in the
Win7 runtime, emit a .def that forwards all of them to KERNEL32 except
GetSystemTimePreciseAsFileTime (real implementation in k32compat.c)."""
import struct
from pathlib import Path

runtime = Path(r"D:\HermesPortable\Win7\runtime")
SHIM = "kernwin7.dll"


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
            out.append((dll, names))
            off += stride
    return out


needed = set()
for path in list(runtime.rglob("*.pyd")) + list(runtime.rglob("*.dll")) + list(runtime.rglob("*.exe")):
    try:
        mods = pe_imports(path.read_bytes())
    except OSError:
        continue
    for dll, names in mods:
        if dll.lower() == SHIM:
            needed.update(n for n in names if not n.startswith("ord:"))

needed.discard("GetSystemTimePreciseAsFileTime")
forwarded = sorted(needed)
print("unique forwarded names:", len(forwarded))
print("ordinal-only descriptors skipped" if any(n.startswith("ord:") for n in []) else "")

lines = ["LIBRARY kernwin7", "EXPORTS", "    GetSystemTimePreciseAsFileTime"]
for n in forwarded:
    lines.append(f"    {n}=KERNEL32.{n}")
def_path = Path(r"D:\HermesPortable\Win7\shims\kernwin7.def")
def_path.write_text("\n".join(lines) + "\n", encoding="ascii")
print("wrote", def_path)