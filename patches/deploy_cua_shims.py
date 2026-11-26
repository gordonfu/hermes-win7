"""Deploy Win7 shims into the cua-driver folder.

The cua-driver exes/dll/node hard-import, from their own directory:
  - bcryptprimitives.dll        (ProcessPrng)         -> shim copy (real one wins on Win8+)
  - api-ms-win-core-synch-*     (WaitOnAddress)       -> shim copy
  - api-ms-win-core-winrt-error (RoOriginateErrorW)   -> shim copy
  - api-ms-win-core-winrt-*     (RoGetActivationFactory) -> shim copy
  - KERNEL32.dll                (GetSystemTimePrecise + ProcThreadAttribute*) -> rename to kernwin7.dll

The rename is safe for the loader: kernwin7.dll is not a KnownDLL, so a copy
in the exe's directory is found via the standard search order; all other
kernel32 imports in the descriptor are forwarded to the real KERNEL32.
"""
import shutil
import struct
from pathlib import Path

root = Path(r"D:\HermesPortable\Win7")
shims = root / "shims"
driver_dir = root / "runtime" / "cua-driver"

# binaries whose kernel32 import descriptor must be renamed:
RENAME = [
    driver_dir / "cua-driver.exe",
    driver_dir / "cua-driver-uia.exe",
    driver_dir / "cua_driver_sdk.dll",
]
# everything below hard-imports the API-set DLLs from its own dir:
COPY_SHIMS = {
    "bcryptprimitives.dll": [
        driver_dir / "cua-driver.exe",
        driver_dir / "cua-driver-uia.exe",
        driver_dir / "cua-cursor-theme.exe",
        driver_dir / "cua_driver_sdk.dll",
        driver_dir / "cua_driver_node_runtime.node",
    ],
    "api-ms-win-core-synch-l1-2-0.dll": [
        driver_dir / "cua-driver.exe",
        driver_dir / "cua-driver-uia.exe",
        driver_dir / "cua-cursor-theme.exe",
        driver_dir / "cua_driver_sdk.dll",
        driver_dir / "cua_driver_node_runtime.node",
    ],
    "api-ms-win-core-winrt-error-l1-1-0.dll": [
        driver_dir / "cua-driver.exe",
        driver_dir / "cua-driver-uia.exe",
        driver_dir / "cua_driver_sdk.dll",
    ],
    "api-ms-win-core-winrt-l1-1-0.dll": [
        driver_dir / "cua-driver.exe",
        driver_dir / "cua-driver-uia.exe",
        driver_dir / "cua_driver_sdk.dll",
    ],
    "kernwin7.dll": [
        driver_dir / "cua-driver.exe",
        driver_dir / "cua-driver-uia.exe",
        driver_dir / "cua_driver_sdk.dll",
    ],
}

old_names = (b"KERNEL32.dll\0", b"kernel32.dll\0")
new_name = b"kernwin7.dll\0"
assert len(new_name) == len(old_names[0])

for path in RENAME:
    data = path.read_bytes()
    replaced = 0
    for old in old_names:
        count = data.count(old)
        if count:
            data = data.replace(old, new_name)
            replaced += count
    if not replaced:
        raise SystemExit("no KERNEL32 import string in %s" % path)
    path.write_bytes(data)
    print("renamed kernel32->kernwin7 in", path.name, "descriptors:", replaced)

for shim_name, targets in COPY_SHIMS.items():
    src = shims / shim_name
    for target in targets:
        dest = target.parent / shim_name
        shutil.copy2(src, dest)
    print("copied", shim_name, "to", len(targets), "locations")