import struct
from pathlib import Path

WANT = {
    "WaitOnAddress",
    "GetSystemTimePreciseAsFileTime",
    "CreatePseudoConsole",
    "PathCchCanonicalizeEx",
    "PathCchCombineEx",
}


def pe_imports(path):
    data = Path(path).read_bytes()
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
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
                    while True:
                        thunk = struct.unpack_from("<Q", data, ioff)[0]
                        if thunk == 0:
                            break
                        ordinal_bit = 1 << 63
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


targets = [
    r"D:\HermesPortable\Win7\runtime\python\Lib\site-packages\pydantic_core\_pydantic_core.cp312-win_amd64.pyd",
    r"D:\HermesPortable\Win7\runtime\python\Lib\site-packages\cryptography\hazmat\bindings\_rust.pyd",
    r"D:\HermesPortable\Win7\runtime\python\Lib\site-packages\jiter\jiter.cp312-win_amd64.pyd",
    r"D:\HermesPortable\Win7\runtime\python\python312.dll",
    r"D:\HermesPortable\Win7\runtime\python\Lib\site-packages\winpty\winpty.cp312-win_amd64.pyd",
]
for t in targets:
    hard, delay = pe_imports(t)
    print("\n==", Path(t).name)
    for label, mods in (("HARD", hard), ("DELAY", delay)):
        for dll, names in mods:
            hit = [n for n in names if n in WANT or n.startswith("PathCch") or n.startswith("CreatePseudo")]
            if hit:
                print(" ", label, dll, hit)
