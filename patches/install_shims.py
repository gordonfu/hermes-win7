"""Point Win8-only KERNEL32 imports at kernwin7.dll. Not a kernel32.dll hijack."""
import shutil
from pathlib import Path

root = Path(r"D:\HermesPortable\Win7")
runtime = root / "runtime"
shim_dir = root / "shims"
precise = [
    runtime / "python" / "Lib" / "site-packages" / "nemo_relay" / "_native.pyd",
    runtime / "python" / "Lib" / "site-packages" / "pydantic_core" / "_pydantic_core.cp312-win_amd64.pyd",
    runtime / "python" / "Lib" / "site-packages" / "watchfiles" / "_rust_notify.cp312-win_amd64.pyd",
]
old_names = (b"KERNEL32.dll\0", b"kernel32.dll\0")
new_name = b"kernwin7.dll\0"
if len(new_name) != len(old_names[0]):
    raise SystemExit("replacement length mismatch %s vs %s" % (len(new_name), len(old_names[0])))

for path in precise:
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
    print("patched", path.relative_to(root), "replacements", replaced)

synch = shim_dir / "api-ms-win-core-synch-l1-2-0.dll"
compat = shim_dir / "kernwin7.dll"
precise_dirs = {path.parent for path in precise}
destinations = {runtime / "python"}
destinations.update(precise_dirs)
for extra in (runtime / "python").rglob("*"):
    if extra.is_file() and extra.suffix.lower() in {".pyd", ".exe", ".dll"}:
        blob = extra.read_bytes()
        if b"api-ms-win-core-synch-l1-2-0" in blob:
            destinations.add(extra.parent)

for dest in sorted(destinations):
    shutil.copy2(synch, dest / synch.name)
    if dest in precise_dirs or dest == runtime / "python":
        shutil.copy2(compat, dest / compat.name)
    print("copied synch ->", dest)
print("done")
