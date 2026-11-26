"""Rename api-ms-win-core-synch-l1-2-0.dll imports to a collision-proof name. v2

Root cause (proven by dll-diag v3 on the real Win7 box, 2026-10-08):
the box's System32 contains a stub file api-ms-win-core-synch-l1-2-0.DLL
that forwards to KERNELBASE - which on Win7 lacks
WaitOnAddress/WakeByAddress*. Avast's snxhk.dll (injected into every
process) loads that stub before Python finishes initializing (visible
in the module snapshot), so the loader reuses it BY NAME before ever
searching the pyd's directory. Every consumer's import of
api-ms-win-core-synch-l1-2-0.dll therefore bound to the toothless stub:
"The specified procedure could not be found" (error 127).

Fix - the tree's proven byte-length-matched rename technique:
  api-ms-win-core-synch-l1-2-0.dll  ->  w7-waitonaddress-synch-l1-2-0.dll
  (both exactly 33 chars), with the WaitOnAddress shim
  (shims\\api-ms-win-core-synch-l1-2-0.dll) deployed under the new name
  beside every consumer.

Also fixes a leftover from the bcryptprimitives pass:
  cua-cursor-theme.exe still imported bcryptprimitives.dll - renamed
  to bcprngshim_w7x64.dll (same length) with the shim already beside it.

Old-name deployed shim copies (which contain their own name internally)
are removed, not rewritten. EXCLUDED: runtime\\browser\\Supermium\\**.
"""
import os
import shutil
import sys

OLD_SYNCH = b"api-ms-win-core-synch-l1-2-0.dll"
NEW_SYNCH = b"w7-waitonaddress-shim-l1-2-0.dll"
assert len(OLD_SYNCH) == len(NEW_SYNCH) == 32, (len(OLD_SYNCH), len(NEW_SYNCH))

OLD_BCP = b"bcryptprimitives.dll"
NEW_BCP = b"bcprngshim_w7x64.dll"
assert len(OLD_BCP) == len(NEW_BCP) == 20

NEW_SYNCH_NAME = NEW_SYNCH.decode()
OLD_SYNCH_NAME = OLD_SYNCH.decode()


def patch_tree(root):
    print("=" * 72)
    print("TREE:", root)
    if not os.path.isdir(root):
        print("  MISSING TREE - skipped")
        return
    synch_dirs, bcp_dirs, dead_old_copies = set(), set(), []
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
            low = f.lower()
            if not low.endswith((".pyd", ".dll", ".exe")):
                continue
            p = os.path.join(dirpath, f)
            # deployed old-name shim copies: dead after this patch, remove
            if low == OLD_SYNCH_NAME:
                dead_old_copies.append(p)
                continue
            data = open(p, "rb").read()
            orig = data
            n_synch = data.count(OLD_SYNCH)
            n_bcp = data.count(OLD_BCP)
            if not (n_synch or n_bcp):
                continue
            if n_synch:
                data = data.replace(OLD_SYNCH, NEW_SYNCH)
                synch_dirs.add(dirpath)
            if n_bcp:
                data = data.replace(OLD_BCP, NEW_BCP)
                bcp_dirs.add(dirpath)
            if data != orig:
                open(p, "wb").write(data)
                patched += 1
                print("  patched %-74s synch=%d bcprng=%d" % (
                    os.path.relpath(p, root).replace(os.sep, "/"), n_synch, n_bcp))

    synch_src = os.path.join(root, "shims", "api-ms-win-core-synch-l1-2-0.dll")
    bcp_src = os.path.join(root, "shims", "bcryptprimitives.dll")
    deploy = set(synch_dirs)
    deploy.add(os.path.join(root, "runtime", "python"))
    deploy.add(os.path.join(root, "runtime", "python", "Lib", "site-packages"))
    for d in sorted(deploy):
        shutil.copy2(synch_src, os.path.join(d, NEW_SYNCH_NAME))
        print("  deployed %s -> %s" % (NEW_SYNCH_NAME,
              os.path.relpath(d, root).replace(os.sep, "/")))
    for d in sorted(bcp_dirs):
        if not os.path.exists(os.path.join(d, "bcprngshim_w7x64.dll")):
            shutil.copy2(bcp_src, os.path.join(d, "bcprngshim_w7x64.dll"))
            print("  deployed bcprngshim_w7x64.dll -> %s" %
                  os.path.relpath(d, root).replace(os.sep, "/"))
    for p in dead_old_copies:
        os.remove(p)
        print("  removed dead old-name shim %s" %
              os.path.relpath(p, root).replace(os.sep, "/"))
    print("  binaries patched: %d; synch-consumer dirs: %d" % (patched, len(synch_dirs)))


for tree in sys.argv[1:]:
    patch_tree(tree)