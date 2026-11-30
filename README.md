# Hermes Agent on Windows 7: portable backport

**Got an old PC that can't leave Windows 7?** A lab bench whose instrument
software only runs on it. A test rig, a CNC controller, a point-of-sale
machine, the family laptop, a box the vendor locked to a 2009 driver.
Windows 7 machines are stuck in the past, but they don't have to sit
there doing nothing. **This project puts a modern AI agent on them.**

Hermes Agent is a full-featured, open-source AI agent: chat, terminal,
file work, web browsing, even computer use (it can drive the PC's own
windows and keyboard). Upstream, it targets modern Windows, macOS and
Linux. This backport makes it run on stock **Windows 7 SP1 x64**, packaged
as one portable folder: unzip, double-click `Start-Hermes.bat`, and you're
talking to an agent. No installer, no admin rights, no Python or Node
setup, and nothing is written outside the folder. Delete the folder and
the machine is exactly as it was.

So if you want to try AI on the hardware you already have, without buying
a new PC, installing Linux, or touching the one machine your instrument,
POS, or legacy application depends on, this is for you. It also runs on
Windows 8/10/11 as a zero-install demo (the Win7 fixes are no-ops there).
And if you port modern software to legacy Windows yourself, every
compatibility problem here (console crashes, DLL name collisions, missing
Win8+ APIs) is documented step by step in `LIMITATIONS.txt`.

**Current release: v0.1.0-beta.1.** Beta quality: tested on several real Win7
SP1 x64 machines, but expect rough edges. Known issue: computer use works on some
Win7 PCs and not others (cause not yet found). Report issues with box-side
diagnostics (Win7-Console-Check / Win7-DLL-Check output). Not ready for
production use.
Based on Hermes Agent v2026.9.24 (upstream v0.21.5, commit f97608f); see
VERSION.txt for the exact pinned snapshot.

> ⚠️ **Use at your own risk.** Windows 7 is end-of-life and receives no
> security updates. This backport runs an AI agent with full tool access on
> that OS, stores your API keys in `data\.env`, bundles binary-patched
> runtimes that the upstream projects have not reviewed, and ships an older
> Chromium fork (Supermium) for browser automation. Run it on hardware or a
> VM whose compromise you can tolerate, and do not use the bundled browser
> for daily browsing. The MIT license disclaims all warranties.

> **Unofficial community backport.** This project is not affiliated with,
> endorsed by, or supported by Nous Research. "Hermes" / "Hermes Agent" are
> project names of Nous Research; this repo just backports their MIT-licensed
> agent (https://github.com/NousResearch/hermes-agent) to Windows 7.

## Requirements

- **Windows 7 SP1 x64** (also runs on Windows 8/10/11; the Win7 fixes are gated
  to OS <= 6.1 and are no-ops on newer systems)
- **KB3063858, "Update for Universal C Runtime in Windows".** This is a
  regular Microsoft update for Windows 7, **not** something bundled in this
  repo: it must already be installed on the machine (or installed once,
  manually) before Hermes will start. It provides the Universal C Runtime
  (`api-ms-win-crt-*.dll`), which the bundled Python interpreter and shims
  import. To get it: run Windows Update if the machine still receives
  updates, or download the x64 package directly from the
  [Microsoft Download Center](https://www.microsoft.com/en-us/download/details.aspx?id=49077)
  and install the `.msu` (double-click, then reboot). Many boxes updated
  any time after mid-2015 already have it. Check
  *Control Panel → Programs and Features → Installed Updates* for
  "KB3063858", or simply try `Start-Hermes.bat`: if it starts, you have it;
  if you see `api-ms-win-crt-*.dll was not found` errors, you don't.
  **Do not** copy `ucrtbase.dll` from a newer Windows; that does not work,
  the update is required.

## Run

Double-click (or run from `cmd`):

    Start-Hermes.bat          interactive agent
    Hermes-Setup.bat          setup wizard (model/provider/keys)
    Hermes-Doctor.bat         environment health check
    Win7-Console-Check.bat    console diagnostics (run on the Win7 box)
    Win7-DLL-Check.bat        DLL-load diagnostics (run on the Win7 box)

## Layout

    Start-Hermes.bat      portable launcher (sets HERMES_HOME, PATH, etc.)
    hermes-portable.py    entry shim: Win7 console code-page/font/geometry fixes
    app\hermes-agent\     Hermes source, patched for Win7 (see LIMITATIONS.txt)
    runtime\              pinned runtimes: Python 3.12.14 (Win7 build), Node
                          20.19.2 (Win7 build), PortableGit 2.46.2, ripgrep,
                          cua-driver 0.32.0, agent-browser 0.26.0, Supermium
                          (Chromium 144 fork for Win7/8.1)
    shims\                small compatibility DLLs + sources (.c/.def) for the
                          Win8+/Win10+ imports the pinned wheels hard-require
    patches\              the idempotent import-rename / shim-deploy scripts
                          that produced this tree (see LIMITATIONS.txt)
    data\                 NOT in the repo. Created on first run; holds YOUR
                          config.yaml, .env (API keys), sessions, memory and
                          skills. Never commit it.

`runtime\python\Scripts\` holds the pip/uv console-script launchers (`.exe`
trampolines) and is NOT included: they embed the build machine's absolute
interpreter path and break anywhere else. Use `runtime\python\python.exe -m <module>` instead
(`python -m pip`, `python -m edge_tts`, ...). Re-running
`runtime\python\python.exe get-pip.py` regenerates working launchers in place.

`LIMITATIONS.txt` is the authoritative engineering log: every Win7 fix
(console CP65001 crash, double-cell glyph geometry, DLL name-collision
renames, capability shims, banner ASCII fallback, no-ConPTY pipe fallback),
how each was verified, and what still needs a box confirm.

## Licensing

This backport's own work (launcher, shims, patch scripts) is MIT; see
[LICENSE](LICENSE). Hermes Agent is MIT-licensed and vendored with its
license preserved at `app\hermes-agent\LICENSE` (© 2025 Nous Research).

The pinned runtimes under `runtime\` are third-party distributions under
their upstream licenses: Python (PSF-2.0), Node.js (MIT), Git for Windows
(GPLv2, invoked as a separate program), ripgrep (MIT/Unlicense), cua-driver
(MIT), agent-browser (Apache-2.0), Supermium (Chromium, BSD-3-style; full
component list in the binary at `chrome://credits`). Complete attribution
per component: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
