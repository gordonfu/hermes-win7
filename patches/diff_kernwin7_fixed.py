"""CORRECT export parser: dereference the 4-byte RVA name-pointer array.
Then diff: functions the patched pyds import from kernwin7.dll vs deployed exports."""
import struct
from pathlib import Path

runtime = Path(r"D:\HermesPortable\Win7\runtime\python")
patched = [
    runtime / "Lib" / "site-packages" / "nemo_relay" / "_native.pyd",
    runtime / "Lib" / "site-packages" / "pydantic_core" / "_pydantic_core.cp312-win_amd64.pyd",
    runtime / "Lib" / "site-packages" / "watchfiles" / "_rust_notify.cp312-win_amd64.pyd",
]


def sections_and_dd(data: bytes):
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    coff = e_lfanew + 4
    nsections = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    magic = struct.unpack_from("<H", data, coff + 20)[0]
    opt = coff + 20
    dd_off = opt + (112 if magic == 0x20B else 96)
    sec_off = opt + opt_size
    sections = []
    for i in range(nsections):
        off = sec_off + i * 40
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append((va, max(vsize, rawsize), rawptr))
    return sections, dd_off


def read_cstr(data, off):
    end = data.find(b"\0", off)
    return data[off:end].decode("ascii", "replace")


def exports(data: bytes):
    sections, dd_off = sections_and_dd(data)
    exp_rva, _size = struct.unpack_from("<II", data, dd_off)

    def rva_to_off(rva):
        for va, span, rawptr in sections:
            if va <= rva < va + span:
                return rawptr + (rva - va)
        return None

    off = rva_to_off(exp_rva)
    n_names = struct.unpack_from("<I", data, off + 24)[0]
    ptr_rva = struct.unpack_from("<I", data, off + 32)[0]
    poff = rva_to_off(ptr_rva)
    out = []
    for i in range(n_names):
        name_rva = struct.unpack_from("<I", data, poff + 4 * i)[0]
        noff = rva_to_off(name_rva)
        if noff:
            out.append(read_cstr(data, noff))
    return out


def imports(data: bytes):
    sections, dd_off = sections_and_dd(data)
    import_rva = struct.unpack_from("<I", data, dd_off + 8)[0]

    def rva_to_off(rva):
        for va, span, rawptr in sections:
            if va <= rva < va + span:
                return rawptr + (rva - va)
        return None

    off = rva_to_off(import_rva)
    out = []
    ordinal_bit = 1 << 63
    while True:
        chunk = data[off:off + 20]
        if len(chunk) < 20 or set(chunk) == {0}:
            break
        oft, _tds, _fwd, name_rva, ft = struct.unpack("<5I", chunk)
        if not name_rva:
            break
        noff = rva_to_off(name_rva)
        dll = read_cstr(data, noff) if noff else "?"
        names = []
        intable = oft or ft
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
                            names.append(read_cstr(data, no + 2))
                    ioff += 8
        out.append((dll, names))
        off += 20
    return out


dep = runtime / "kernwin7.dll"
dep_exports = set(exports(dep.read_bytes()))
print("deployed kernwin7.dll export count:", len(dep_exports))

missing = {}
for path in patched:
    for dll, names in imports(path.read_bytes()):
        if dll.lower() == "kernwin7.dll":
            for n in names:
                if n not in dep_exports:
                    missing.setdefault(n, []).append(path.name)

print("MISSING after rebuild:", len(missing))
for n in sorted(missing):
    print(" ", n, "<-", sorted(set(missing[n])))