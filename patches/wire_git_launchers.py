"""Wire portable git into both Start-Hermes.bat launchers.
open(..., newline='') keeps CRLF intact (Path.read_text universal-newlines was the bug)."""
from pathlib import Path


def load(path):
    with open(path, "r", encoding="ascii", newline="") as f:
        return f.read()


def save(path, text):
    with open(path, "w", encoding="ascii", newline="") as f:
        f.write(text)


GIT_LINE = ('set "PATH=%ROOT%runtime\\git\\mingw64\\bin;%ROOT%runtime\\git\\usr\\bin;%PATH%"'
            "\r\n")

# ---- Win7 ----
p = Path(r"D:\HermesPortable\Win7\Start-Hermes.bat")
text = load(p)
old = ('set "PATH=%ROOT%runtime\\node;%ROOT%runtime\\rg;%ROOT%runtime\\python;'
       '%ROOT%runtime\\python\\Scripts;%PATH%"')
new = ('set "PATH=%ROOT%runtime\\node;%ROOT%runtime\\git\\cmd;%ROOT%runtime\\rg;'
       '%ROOT%runtime\\python;%ROOT%runtime\\python\\Scripts;%PATH%"')
assert old in text, "Win7 PATH line not found"
text = text.replace(old, new)
marker = 'set "VIRTUAL_ENV="\r\n'
assert marker in text, "Win7 VIRTUAL_ENV marker not found"
if GIT_LINE not in text:
    text = text.replace(marker, GIT_LINE + marker)
save(p, text)
print("Win7 launcher updated")

# ---- Win11 ----
p = Path(r"D:\HermesPortable\Win11\Start-Hermes.bat")
text = load(p)
old11 = ('set "PATH=%ROOT%runtime\\node;%ROOT%runtime\\rg;%ROOT%runtime\\python;'
         '%ROOT%runtime\\python\\Scripts;%PATH%"')
new11 = ('set "PATH=%ROOT%runtime\\node;%ROOT%runtime\\git\\cmd;%ROOT%runtime\\rg;'
         '%ROOT%runtime\\python;%ROOT%runtime\\python\\Scripts;%PATH%"')
if old11 in text:
    text = text.replace(old11, new11)
    marker = 'set "VIRTUAL_ENV="\r\n'
    if marker in text and GIT_LINE not in text:
        text = text.replace(marker, GIT_LINE + marker)
    save(p, text)
    print("Win11 launcher updated")
else:
    print("Win11 PATH pattern differs:")
    for l in text.splitlines():
        if l.startswith("set \"PATH"):
            print("   ", repr(l))