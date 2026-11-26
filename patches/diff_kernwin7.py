"""Diff: functions the patched pyds import from kernwin7.dll vs what kernwin7.dll exports."""
import struct
from pathlib import Path

runtime = Path(r"D:\HermesPortable\Win7\runtime\python")
patched = [
    runtime / "Lib" / "site-packages" / "nemo_relay" / "_native.pyd",
    runtime / "Lib" / "site-packages" / "pydantic_core" / "_pydantic_core.cp312-win_amd64.pyd",
    runtime / "Lib" / "site-packages" / "watchfiles" / "_rust_notify.cp312-win_amd64.pyd",
]


def parse(data: bytes, want_exports: bool):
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

    def rva_to_off(rva):
        for va, span, rawptr in sections:
            if va <= rva < va + span:
                return rawptr + (rva - va)
        return None

    def read_cstr(off):
        end = data.find(b"\0", off)
        return data[off:end].decode("ascii", "replace")

    if want_exports:
        exp_rva, exp_size = struct.unpack_from("<II", data, dd_off)
        if not exp_rva:
            return []
        off = rva_to_off(exp_rva)
        n_names = struct.unpack_from("<I", data, off + 24)[0]
        names_rva = struct.unpack_from("<I", data, off + 32)[0]
        noff = rva_to_off(names_rva)
        return [read_cstr(noff + 2 * i) for i in range(n_names)]

    import_rva = struct.unpack_from("<I", data, dd_off + 8)[0]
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
        dll = read_cstr(noff) if noff else "?"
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
                            names.append(read_cstr(no + 2))
                    ioff += 8
        out.append((dll, names))
        off += 20
    return out


exports = set(parse((runtime / "kernwin7.dll").read_bytes(), True))
print("kernwin7.dll exports:", len(exports))

missing = {}
for path in patched:
    for dll, names in parse(path.read_bytes(), False):
        if dll.lower() == "kernwin7.dll":
            for n in names:
                if n not in exports:
                    missing.setdefault(n, []).append(path.name)

print("\nMISSING FROM kernwin7.dll:")
for n in sorted(missing):
    print(" ", n, "needed by", sorted(set(missing[n])))
if not missing:
    print("  (none)")