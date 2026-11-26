# HANDOFF: Hermes Win7 Portable Repair Log (2026-10-14)

Status at end of session: ALL FIXED AND VERIFIED. Fixes 1-3 below were
applied and live-tested on this machine.

## Fix 1 - "Git Bash not found" (terminal / read_file / search_files broken)

### Symptom
Every Hermes tool that shells out failed with:

    RuntimeError: Git Bash not found. Hermes Agent requires Git for Windows on Windows.

`read_file` in particular returned empty/error output. The `terminal` tool was
completely unusable (chicken-and-egg: fixing it normally requires the terminal).

### Root cause
`runtime\git` on this USB build was a **headless MinGit** (git 2.46.2.windows.1)
with `usr\bin` coreutils present but **no `bash.exe`**. MinGit does not ship one.
Additionally `usr\bin\hostname.exe`, `which.exe`, `locale.exe` were missing, so
even a login shell (`bash -l`) spewed `/etc/profile` errors:

    /etc/profile: line 112: /usr/bin/hostname: No such file or directory
    /etc/profile: line 113: which: command not found
    /etc/profile.d/lang.sh: line 19: /usr/bin/locale: No such file or directory

Note: do NOT "fix" this by installing win-bash - Hermes's `_bash_starts` probe
(`tools/environments/local_gitbash_probe.py`) requires a real MSYS2 Git-for-Windows
bash that can fork MSYS children (`/usr/bin/true; /usr/bin/cat --version`).
A Win32-standalone bash cannot do that. Keep the MSYS runtime.

### Fix applied (all inside the USB folder, nothing touched on C:)
1. Downloaded `PortableGit-2.46.2-64-bit.7z.exe` from the git-for-windows
   GitHub release (v2.46.2.windows.1 - matches the installed git, and 2.46 is
   the last line that runs on Windows 7; newer releases target Win10+).
   MinGit alone does NOT contain bash - use the PortableGit bundle.
2. Extracted it with the system 7-Zip (`C:\Program Files\7-Zip\7z.exe`)
   into `data\cache\scratch\portablegit`, then synced all 6,123 missing files
   into `runtime\git` (bash.exe in `usr\bin` and `bin`, hostname/which/locale,
   plus the rest of the full distribution so there are no other silent gaps).
3. Added to `Start-Hermes.bat` (line 12, after the mingw64 PATH line):

       set "HERMES_GIT_BASH_PATH=%ROOT%runtime\git\usr\bin\bash.exe"

   This makes `_find_bash()` find it regardless of PATH ordering.
4. Repaired `Start-Hermes.bat`: a corrupted earlier write had prepended 197
   bytes of `/etc/profile` error text before `@echo off` - stripped it. The
   file must start with `@echo off`.

### Verification (all passed on the live session)
- Hermes bash probe: `bash --noprofile --norc -c "/usr/bin/true; /usr/bin/cat --version"`
  -> exit 0.
- `bash -l` clean: no profile errors; hostname/which/locale resolve.
- `terminal` tool: `git --version` works (2.46.2.windows.1).
- `read_file` tool: returns correct file content.
- Tools recovered LIVE mid-session - no restart required.

## Fix 2 - pdf skill "broken"

### Symptom
The `pdf` skill's scripts failed - every import missing.

### Root cause
The portable Python (`runtime\python`) shipped with NO third-party
dependencies and NO pip or ensurepip (stripped from the USB build).

### Fix applied
1. Bootstrapped pip: downloaded https://bootstrap.pypa.io/get-pip.py and ran
   it with the portable python. pip 26.2.1 installed into the runtime (USB-local).
2. Installed the PDF stack wheels-only (no compiler on Win7):

       runtime\python\python.exe -m pip install --only-binary=:all: pypdf reportlab pdfplumber pypdfium2

   Everything lands in `runtime\python\Lib\site-packages` - fully portable.

### Verification
- `pdf_create.py` built a PDF (exit 0, valid 1.6 KB output).
- `pdf_read.py --text` extracted the correct text.
- `pdf_page_image.py` rendered a page to PNG via pypdfium2 (exit 0).

### Still missing (by design)
OCR path: `pymupdf` alone is feasible on Win7; `marker` pulls torch - too big
for the USB. Install pymupdf only if scanned-PDF OCR is actually needed.

## Fix 3 - launcher exit code 9009 + "'ROOTROOT*' is not recognized"

That was a symptom of the corrupted `Start-Hermes.bat` from fix 1, step 4
(cmd executed junk lines as commands). After stripping the junk the launcher
is byte-clean (verified with `cat -A`): starts with `@echo off`, CRLF intact,
`%ROOT%` expansions correct. The 9009 / ROOTROOT error will not recur.

## Generalized procedure (if this recurs on another USB build)
1. Check for `runtime\git\usr\bin\bash.exe` FIRST. If missing: fetch the
   PortableGit 7z matching `runtime\git\cmd\git.exe --version` (must be <=2.46
   for Win7), 7z-extract, copy `usr\bin\bash.exe` (+ ideally a full missing-file
   sync), and set `HERMES_GIT_BASH_PATH` in the launcher .bat.
2. Python deps missing: bootstrap pip via get-pip.py, then install with
   `--only-binary=:all:` (wheels only - no compiler on Win7).
3. NEVER write .bat files via the Hermes `patch` tool - it corrupted the
   launcher in this incident (prepending junk, mangling bytes). Edit .bat
   files via Python `open(p,'rb')/write` in execute_code and assert the file
   still starts with `@echo off` afterward.

A reusable skill `win7-portable-hermes-repair` (category: devops) was also
created in this profile's skills directory - it auto-loads in future sessions
that hit this failure class and contains the full procedure above.

## Known cosmetics / leftovers
- MSYS login shell prints harmless `/dev/shm` + `/dev/mqueue` warnings on
  Win7 (read-only FS) - cosmetic, ignore.
- Scratch leftovers in `data\cache\scratch\` (~500 MB): PortableGit 7z SFX,
  MinGit zip, `portablegit\` extract, get-pip.py, pdf test files. Safe to
  delete; scratch is pruned after 24h idle anyway.
