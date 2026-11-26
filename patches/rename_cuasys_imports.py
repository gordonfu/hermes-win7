"""Rename cua-driver's Win8+/Win10+ system-DLL imports to Win7 shim names.

Fifth application of the tree's byte-length-matched import-rename technique.
The v3 box report showed cua-driver.exe dies with STATUS_ENTRYPOINT_NOT_FOUND
because it hard-imports Win8+/Win10-only exports:

  ole32.dll   CoIncrementMTAUsage                      (Win8)   -> ole7x.dll
  user32.dll  Create/Destroy/InjectSyntheticPointer*   (10)    -> u32w7x.dll
              GetDpiForSystem/GetDpiForWindow          (10)
              UpdateLayeredWindowIndirect              (Win8)
  d3d11.dll   CreateDirect3D11DeviceFromDXGIDevice      (Win8)  -> d3d7x.dll
  userenv.dll Create/DeleteAppContainerProfile          (Win8)  -> usrenv7.dll

Each shim stubs the missing exports (with runtime capability checks so they
behave identically on Win10/11) and forwards all other imports to the real
DLL. Stub semantics chosen to match driver-rs's documented degradation paths:
  - synthetic pointer device -> NULL/FALSE  => driver falls back to SendInput
  - DPI -> 96                                => classic (unscaled) coordinates
  - UpdateLayeredWindowIndirect -> FALSE     => no cursor overlay
  - AppContainer profile -> E_NOTIMPL        => unsandboxed launch
  - CoIncrementMTAUsage -> CoInitializeEx(MTA) (per-call)
  - CreateDirect3D11DeviceFromDXGIDevice -> real D3D11CreateDevice device

ALSO fixes leftovers the earlier scans missed (they only globbed
.pyd/.dll/.exe): cua_driver_node_runtime.node still imports the OLD
api-ms-win-core-synch-l1-2-0.dll and bcryptprimitives.dll names - renamed
to the already-deployed w7-waitonaddress-shim-l1-2-0.dll /
bcprngshim_w7x64.dll (both present beside it after this script runs).

EXCLUDED: runtime\\browser\\Supermium\\** (own shim set).
"""
import os
import shutil
import sys

RENAMES = {
    b"ole32.dll":     b"ole7x.dll",     # 9  -> 9
    b"user32.dll":    b"u32w7x.dll",    # 10 -> 10
    b"d3d11.dll":     b"d3d7x.dll",     # 9  -> 9
    b"userenv.dll":   b"usrenv7.dll",   # 11 -> 11
    # leftovers in the .node runtime (shims already deployed tree-wide):
    b"api-ms-win-core-synch-l1-2-0.dll": b"w7-waitonaddress-shim-l1-2-0.dll",  # 32 -> 32
    b"bcryptprimitives.dll":             b"bcprngshim_w7x64.dll",              # 20 -> 20
}
for old, new in RENAMES.items():
    assert len(old) == len(new), (old, new)

SHIM_SOURCES = {  # deployed name -> shims\\ source
    b"ole7x.dll": "ole32w7.dll",
    b"u32w7x.dll": "u32w7x.dll",
    b"d3d7x.dll": "d3d11w7x.dll",
    b"usrenv7.dll": "usrenvw7x.dll",
}
SCAN_SUFFIXES = (".pyd", ".dll", ".exe", ".node")


def patch_tree(root):
    print("=" * 72)
    print("TREE:", root)
    if not os.path.isdir(root):
        print("  MISSING TREE - skipped")
        return
    shims_deployed = set()
    patched = 0
    for dirpath, dirs, files in os.walk(root):
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        if rel == ".":
            dirs[:] = [d for d in dirs if d not in (".cache", "shims", "data")]
            continue
        if rel.startswith(("runtime/browser/Supermium", ".cache", "data", "shims")):
            dirs[:] = []
            continue
        for f in files:
            if not f.lower().endswith(SCAN_SUFFIXES):
                continue
            p = os.path.join(dirpath, f)
            data = open(p, "rb").read()
            orig = data
            for old, new in RENAMES.items():
                if data.count(old):
                    data = data.replace(old, new)
            if data != orig:
                open(p, "wb").write(data)
                patched += 1
                hits = [old.decode() for old in RENAMES if orig.count(old)]
                print("  patched %-58s %s" % (
                    os.path.relpath(p, root).replace(os.sep, "/"), ", ".join(hits)))
                shims_deployed.add(dirpath)
    # deploy the four new shims beside every touched binary (plus cua-driver dir
    # and runtime\\python always, mirroring the earlier fixes' layout)
    deploy = set(shims_deployed)
    deploy.add(os.path.join(root, "runtime", "cua-driver"))
    deploy.add(os.path.join(root, "runtime", "python"))
    for d in sorted(deploy):
        for new_name, src in SHIM_SOURCES.items():
            src_path = os.path.join(root, "shims", src)
            dst = os.path.join(d, new_name.decode())
            if not os.path.exists(dst):
                shutil.copy2(src_path, dst)
        print("  deployed 4 shims ->", os.path.relpath(d, root).replace(os.sep, "/"))
    print("  binaries patched: %d" % patched)


for tree in sys.argv[1:]:
    patch_tree(tree)