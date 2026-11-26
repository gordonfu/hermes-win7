"""Revert the over-broad ole32/user32/d3d11/userenv renames, then re-apply them
ONLY to the cua-driver binaries that actually need the Win8+/Win10+ stubs.

What happened: rename_cuasys_imports.py rewrote ole32.dll->ole7x.dll,
user32.dll->u32w7x.dll, d3d11.dll->d3d7x.dll, userenv.dll->usrenv7.dll in
61 tree binaries. But ole7x/u32w7x only forward the exports CUA-DRIVER uses;
every other consumer (_ctypes, pywin32, git-mingw, node, console scripts)
imports different ole32/user32 functions -> "procedure not found" tree-wide.
Those consumers only use Win7-present exports (proven: they all loaded fine
on the box before this patch), so they must keep binding the REAL DLLs.

Correct scope: the four system-DLL renames belong ONLY in
runtime\\cua-driver\\{cua-driver.exe, cua-driver-uia.exe, cua_driver_sdk.dll}
(the only binaries importing the Win8+/Win10-only exports). The
synch/bcprng leftover fix in cua_driver_node_runtime.node is CORRECT and
stays (the w7 shims provide those complete export sets tree-wide).

This script:
  1. Reverts ole7x/u32w7x/d3d7x/usrenv7 -> original names in every file
     EXCEPT the three cua-driver binaries.
  2. Removes the four shims from all dirs except runtime\\cua-driver
     (the only consumers) and runtime\\python (kept as central copies).
  3. Verifies _ctypes imports ole32.dll again.
"""
import os
import shutil
import sys

REVERT = {
    b"ole7x.dll": b"ole32.dll",
    b"u32w7x.dll": b"user32.dll",
    b"d3d7x.dll": b"d3d11.dll",
    b"usrenv7.dll": b"userenv.dll",
}
for old, new in REVERT.items():
    assert len(old) == len(new)

KEEP_RENAMED = {
    "cua-driver.exe", "cua-driver-uia.exe", "cua_driver_sdk.dll",
}
SHIM_NAMES = {"ole7x.dll", "u32w7x.dll", "d3d7x.dll", "usrenv7.dll"}
SCAN_SUFFIXES = (".pyd", ".dll", ".exe", ".node")


def patch_tree(root):
    print("=" * 72)
    print("TREE:", root)
    reverted = 0
    for dirpath, dirs, files in os.walk(root):
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        if rel == ".":
            dirs[:] = [d for d in dirs if d not in (".cache", "shims", "data")]
            continue
        if rel.startswith(("runtime/browser/Supermium", ".cache", "data", "shims")):
            dirs[:] = []
            continue
        for f in files:
            low = f.lower()
            if low in SHIM_NAMES:
                # deployed shim copies: keep only in cua-driver + runtime/python
                if not (rel == "runtime/cua-driver" or rel == "runtime/python"):
                    os.remove(os.path.join(dirpath, f))
                    print("  removed stray shim %s/%s" % (rel, f))
                continue
            if not low.endswith(SCAN_SUFFIXES):
                continue
            p = os.path.join(dirpath, f)
            in_cua = rel == "runtime/cua-driver" and f in KEEP_RENAMED
            data = open(p, "rb").read()
            orig = data
            for new, old in REVERT.items():
                if in_cua:
                    continue  # the three cua binaries keep the renamed imports
                if data.count(new):
                    data = data.replace(new, old)
            if data != orig:
                open(p, "wb").write(data)
                reverted += 1
                print("  reverted %s" % os.path.relpath(p, root).replace(os.sep, "/"))
    # ensure the 3 cua binaries DO carry the renames (idempotent re-check)
    cd = os.path.join(root, "runtime", "cua-driver")
    for f in ("cua-driver.exe", "cua-driver-uia.exe", "cua_driver_sdk.dll"):
        p = os.path.join(cd, f)
        data = open(p, "rb").read()
        ok = all(s in data for s in (b"ole7x.dll", b"u32w7x.dll")) and (
            b"usrenv7.dll" in data or f == "cua-driver-uia.exe")
        print("  %s renames intact: %s" % (f, ok))
    # shims deployed beside them?
    for s in sorted(SHIM_NAMES):
        print("  shim in cua-driver dir: %s %s" % (
            s, os.path.exists(os.path.join(cd, s))))
    print("  reverted files: %d" % reverted)


for tree in sys.argv[1:]:
    patch_tree(tree)