"""Survey every DLL name imported by the Win7 runtime, classify Win7-absent DLLs."""
import struct
from pathlib import Path

root = Path(r"D:\HermesPortable\Win7\runtime")

# DLLs that exist on a patched Windows 7 SP1 x64 (UCRT via KB3063858).
WIN7_OK = {
    "kernel32.dll", "ntdll.dll", "user32.dll", "gdi32.dll", "advapi32.dll",
    "ws2_32.dll", "crypt32.dll", "bcrypt.dll", "ole32.dll", "oleaut32.dll",
    "shell32.dll", "secur32.dll", "shlwapi.dll", "msvcrt.dll", "comctl32.dll",
    "comdlg32.dll", "winmm.dll", "winspool.drv", "imm32.dll", "setupapi.dll",
    "version.dll", "wininet.dll", "urlmon.dll", "rpcrt4.dll", "sechost.dll",
    "mswsock.dll", "iphlpapi.dll", "dnsapi.dll", "userenv.dll", "lpk.dll",
    "usp10.dll", "powrprof.dll", "dbgcore.dll", "dbghelp.dll",
    "vcruntime140.dll", "vcruntime140_1.dll", "concrt140.dll", "msvcp140.dll",
    # API sets resolved on Win7 SP1 + UCRT (KB3063858):
    # api-ms-win-crt-*, api-ms-win-core-path-l1-1-0 (shim ships with adang build)
}
PREFIX_OK = ("api-ms-win-crt-", "ext-ms-win-", "api-ms-win-core-private")


def pe_dll_names(data: bytes):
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
        while True:
            chunk = data[off:off + stride]
            if len(chunk) < stride or set(chunk) == {0}:
                break
            name_rva = chunk[12:16] if not delay else chunk[4:8]
            name_rva = struct.unpack("<I", name_rva)[0]
            if not name_rva:
                break
            noff = rva_to_off(name_rva)
            if noff:
                out.append(read_cstr(noff))
            off += stride
    return out


suspect = {}
for path in list(root.rglob("*.pyd")) + list(root.rglob("*.dll")) + list(root.rglob("*.exe")):
    try:
        names = pe_dll_names(path.read_bytes())
    except OSError:
        continue
    for n in names:
        low = n.lower()
        if low in WIN7_OK or low.startswith(PREFIX_OK):
            continue
        if low == "api-ms-win-core-synch-l1-2-0.dll":
            continue  # our shim
        if low == "kernwin7.dll":
            continue  # our shim
        if low == "api-ms-win-core-path-l1-1-0.dll":
            continue  # adang shim
        suspect.setdefault(low, set()).add(str(path.relative_to(root)))

print("SUSPECT DLL NAMES (absent or uncertain on Win7 SP1):", len(suspect))
for name in sorted(suspect):
    users = suspect[name]
    print(f"\n{name}  used by {len(users)}")
    for u in sorted(users)[:12]:
        print("  ", u)