"""Rename bcryptprimitives.dll imports to a collision-proof unique name.

Root cause of WinError 127 on the real Win7 box: the Rust wheels import
bcryptprimitives.dll!ProcessPrng. bcryptprimitives.dll is ALSO a real
System32 DLL on Windows 7 (CNG provider) that lacks the Win8+ ProcessPrng
export; the loader binds the already-loaded System32 module by name before
any directory search, so our shim beside the pyd never wins. On Win8+
System32's copy HAS ProcessPrng, masking the defect on dev hosts.

Fix (same technique as the kernel32->kernwin7 rename in this tree): rewrite
the import name in every consumer binary to bcprngshim_w7x64.dll (same byte
length), and deploy the shim under that name beside every consumer.

Consumers found by binary scan (import string present):
  runtime/python/Lib/site-packages/pydantic_core/_pydantic_core...pyd
  runtime/python/Lib/site-packages/cryptography/hazmat/bindings/_rust.pyd
  runtime/python/Lib/site-packages/jiter/jiter...pyd
  runtime/python/Lib/site-packages/watchfiles/_rust_notify...pyd
  runtime/python/Lib/site-packages/anydoc/_anydoc.pyd
  runtime/python/Lib/site-packages/nemo_relay/_native.pyd
  runtime/python/Lib/site-packages/winpty/winpty...pyd
  runtime/rg/rg.exe
  runtime/cua-driver/cua-driver.exe, cua-driver-uia.exe, cua_driver_sdk.dll
  runtime/node/node_modules/agent-browser/bin/agent-browser-win32-x64.exe
EXCLUDED (bundled Win7 runtime of its own; renaming would break IT):
  runtime/browser/Supermium/**  (chrome.dll imports bcryptprimitives.dll and
  Supermium resolves it via its OWN p_*.dll shim set shipped beside it)
"""
import os
import shutil
import sys

OLD = b"bcryptprimitives.dll\x00"
NEW = b"bcprngshim_w7x64.dll\x00"
assert len(OLD) == len(NEW) == 21

CONSUMERS = [
    "runtime/python/Lib/site-packages/pydantic_core/_pydantic_core.cp312-win_amd64.pyd",
    "runtime/python/Lib/site-packages/cryptography/hazmat/bindings/_rust.pyd",
    "runtime/python/Lib/site-packages/jiter/jiter.cp312-win_amd64.pyd",
    "runtime/python/Lib/site-packages/watchfiles/_rust_notify.cp312-win_amd64.pyd",
    "runtime/python/Lib/site-packages/anydoc/_anydoc.pyd",
    "runtime/python/Lib/site-packages/nemo_relay/_native.pyd",
    "runtime/python/Lib/site-packages/winpty/winpty.cp312-win_amd64.pyd",
    "runtime/rg/rg.exe",
    "runtime/cua-driver/cua-driver.exe",
    "runtime/cua-driver/cua-driver-uia.exe",
    "runtime/cua-driver/cua_driver_sdk.dll",
    "runtime/node/node_modules/agent-browser/bin/agent-browser-win32-x64.exe",
]

# Deploy the renamed shim beside every consumer, and also in the app dir
# (runtime/python) + site-packages root, mirroring install_shims.py layout.
SHIM_DEST_DIRS = sorted({os.path.dirname(p) for p in CONSUMERS} | {
    "runtime/python",
    "runtime/python/Lib/site-packages",
})

SHIM_SRC = "shims/bcryptprimitives.dll"

def patch_tree(root):
    print("=" * 72)
    print("TREE:", root)
    if not os.path.isdir(root):
        print("  MISSING TREE - skipped")
        return
    # 1) rewrite import strings in consumers
    for rel in CONSUMERS:
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            print("  SKIP (absent): %s" % rel)
            continue
        data = open(p, "rb").read()
        n = data.count(OLD)
        if n == 0 and data.count(NEW) == 0:
            print("  WARN no import string in %s" % rel)
            continue
        if n == 0 and data.count(NEW):
            print("  already patched: %s" % rel)
        else:
            data = data.replace(OLD, NEW)
            open(p, "wb").write(data)
            print("  patched %s (%d import name%s)" % (rel, n, "s" if n > 1 else ""))
    # 2) deploy renamed shim
    src = os.path.join(root, SHIM_SRC)
    for d in SHIM_DEST_DIRS:
        dst = os.path.join(root, d, "bcprngshim_w7x64.dll")
        shutil.copy2(src, dst)
        print("  deployed bcprngshim_w7x64.dll -> %s" % d)
    # 3) remove the old-name shim copies to avoid future confusion
    for dirpath, dirs, files in os.walk(root):
        if os.sep + ".cache" in dirpath:
            dirs[:] = [x for x in dirs if x != ".cache"]
            continue
        if dirpath.endswith(os.sep + "shims") or dirpath == root + os.sep + "shims":
            continue
        for f in files:
            if f.lower() == "bcryptprimitives.dll":
                p = os.path.join(dirpath, f)
                # keep shims/bcryptprimitives.dll as the source (unrenamed)
                if os.path.normcase(os.path.normpath(p)) == os.path.normcase(os.path.join(root, "shims", "bcryptprimitives.dll")):
                    continue
                os.remove(p)
                print("  removed old %s" % os.path.relpath(p, root))
    print("  DONE")


for tree in sys.argv[1:]:
    patch_tree(tree)