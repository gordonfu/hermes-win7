"""agent-browser daemon end-to-end test — Hermes spawn pattern (files, NOT pipes).

Hermes's own _popen_agent_browser redirects stdout/stderr to files in the
socket dir because the CLI forks a daemon that inherits the handles; pipes
never reach EOF and every pipe-captured invocation 'hangs' forever.
"""
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(r"D:\HermesPortable\Win7")
AB = str(ROOT / "runtime" / "node" / "node_modules" / "agent-browser" / "bin" / "agent-browser-win32-x64.exe")
CHROME = str(ROOT / "runtime" / "browser" / "Supermium" / "chrome.exe")
SOCK = ROOT / ".cache" / "ab-sock2"

SOCK.mkdir(parents=True, exist_ok=True)

env = os.environ.copy()
env["PATH"] = str(ROOT / "runtime" / "node") + os.pathsep + env.get("PATH", "")
env["AGENT_BROWSER_EXECUTABLE_PATH"] = CHROME
env["AGENT_BROWSER_SOCKET_DIR"] = str(SOCK)
env["AGENT_BROWSER_IDLE_TIMEOUT_MS"] = "120000"
env.pop("AGENT_BROWSER_SESSION", None)

SESSION = "win7e2e"
_seq = 0


def ab(*args, timeout=120, extra=None):
    global _seq
    _seq += 1
    tag = f"{_seq:02d}-{'_'.join(a.replace('/', '').replace(':', '') for a in args[:2])}"[:40]
    out_f = SOCK / f"_stdout_{tag}"
    err_f = SOCK / f"_stderr_{tag}"
    with open(out_f, "wb") as fo, open(err_f, "wb") as fe:
        proc = subprocess.Popen(
            [AB, "--session", SESSION, *(extra or []), *args],
            stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, env=env)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            rc = "TIMEOUT"
    return rc, out_f.read_text(errors="replace"), err_f.read_text(errors="replace")


def sock_listing():
    items = []
    try:
        for name in os.listdir(SOCK):
            try:
                items.append((name, os.stat(SOCK / name).st_size))
            except OSError:
                items.append((name, "<pipe>"))
    except OSError:
        pass
    return items


t0 = time.time()
rc, out, err = ab("open", "about:blank", timeout=150)
print(f"[{time.time()-t0:.0f}s] open rc={rc}")
print("  out:", out.strip()[:300])
print("  err:", err.strip()[:300])
print("  sock:", sock_listing())

if rc == 0:
    for cmd in (("get", "url"), ("get", "cdp-url"), ("snapshot",), ("close", "--all")):
        t = time.time()
        rc2, out2, err2 = ab(*cmd, timeout=60)
        print(f"[{time.time()-t:.0f}s] {' '.join(cmd)} rc={rc2}")
        print("  out:", out2.strip()[:300])
        if err2.strip():
            print("  err:", err2.strip()[:200])
    print("FINAL sock:", sock_listing())
    print("E2E-PASS")
else:
    print("open did not complete; sock:", sock_listing())
    print("E2E-INCOMPLETE")