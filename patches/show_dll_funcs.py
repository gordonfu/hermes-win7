"""Show exactly which functions each Rust wheel imports from each DLL."""
import struct
import sys
from pathlib import Path

WANT_DLL = sys.argv[1].lower() if len(sys.argv) > 1 else "bcryptprimitives.dll"
root = Path(r"D:\HermesPortable\Win7\runtime")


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
            name_rva = struct.unpack("<I", chunk[12:16])[0]
            if not name_rva:
                break
            noff = rva_to_off(name_rva)
            dll = read_cstr(noff) if noff else "?"
            intable = struct.unpack("<I", chunk[0:4])[0] or struct.unpack("<I", chunk[16:20])[0]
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


for path in list(root.rglob("*.pyd")) + list(root.rglob("*.exe")):
    try:
        mods = pe_imports(path.read_bytes())
    except OSError:
        continue
    for dll, names, delay in mods:
        if dll.lower() == WANT_DLL:
            print(path.relative_to(root), "DELAY" if delay else "HARD")
            print("   ", ", ".join(names))