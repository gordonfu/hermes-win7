import os
from pathlib import Path

root = Path(r"D:\HermesPortable\Win7\app\hermes-agent")
needles = [
    "pywinpty",
    "winpty",
    "CreatePseudoConsole",
    "watchfiles",
    "GetSystemTimePrecise",
    "WaitOnAddress",
    "conpty",
    "ConPTY",
    "build >= 22000",
]
skip = {".git", "website", "node_modules", "tests", "evals"}
for dirpath, dirnames, filenames in os.walk(root):
    parts = set(Path(dirpath).parts)
    if parts.intersection(skip):
        dirnames[:] = []
        continue
    dirnames[:] = [d for d in dirnames if d not in skip]
    for fn in filenames:
        if not fn.endswith(".py"):
            continue
        p = Path(dirpath) / fn
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for n in needles:
            nl = n.lower()
            for i, line in enumerate(lines, 1):
                if nl in line.lower():
                    print("%s %s:%d: %s" % (n, p.relative_to(root), i, line.strip()[:180]))
                    break
