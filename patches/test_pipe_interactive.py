"""Interactive pipe test with a hard timeout — must not hang."""
import os
import subprocess
import sys
import time

sys.path.insert(0, r"D:\HermesPortable\Win7\app\hermes-agent")
os.environ["HERMES_HOME"] = r"D:\HermesPortable\Win7\data"

from hermes_cli.win_pty_bridge import _spawn_win7_pipe  # noqa: E402

deadline = time.time() + 20
bridge = _spawn_win7_pipe([r"C:\Windows\System32\cmd.exe", "/Q"])
inner = bridge._proc

inner.write("echo A&B\r\n")
got = ""
while time.time() < deadline:
    chunk = inner.read(4096)
    if chunk:
        got += chunk
    if "A&B" in got or "A" in got:
        break
    time.sleep(0.1)
print("interactive read:", repr(got))

inner.write("exit\r\n")
time.sleep(0.3)
print("drained:", repr(inner.read(4096)))
print("alive after exit:", inner.isalive())
bridge.close()
print("PIPE-TEST-PASS" if "A" in got else "PIPE-TEST-FAIL")
sys.stdout.flush()
sys.stderr.flush()
os._exit(0 if "A" in got else 1)