# Hermes Agent — Windows 7 portable backport

**Current release: v0.1.0-beta.1** — beta quality: verified on real Win7 SP1
x64 hardware, but expect rough edges; report issues with box-side diagnostics
(Win7-Console-Check / Win7-DLL-Check output). Not ready for production use.
Based on Hermes Agent v2026.9.24 (upstream v0.21.5, commit f97608f) — see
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

A fully portable, self-contained build of [Hermes Agent](https://github.com/NousResearch/hermes-agent)
(v2026.9.24, commit f97608f) that runs on **Windows 7 SP1 x64** — console, TUI,
tools, browser and computer-use included — with no installer and no writes
outside this folder.

## Requirements

- Windows 7 SP1 x64 (also runs on Windows 8/10/11 — the Win7 fixes are gated
  to OS <= 6.1 and are no-ops on newer systems)
- [KB3063858](https://www.microsoft.com/en-us/download/details.aspx?id=49077)
  (Universal C Runtime). Do not copy `ucrtbase.dll` from a newer Windows.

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

`runtime\python\Scripts\` — pip/uv console-script launchers (`.exe` trampolines)
are NOT included: they embed the build machine's absolute interpreter path and
break anywhere else. Use `runtime\python\python.exe -m <module>` instead
(`python -m pip`, `python -m edge_tts`, ...). Re-running
`runtime\python\python.exe get-pip.py` regenerates working launchers in place.

`LIMITATIONS.txt` is the authoritative engineering log: every Win7 fix
(console CP65001 crash, double-cell glyph geometry, DLL name-collision
renames, capability shims, banner ASCII fallback, no-ConPTY pipe fallback),
how each was verified, and what still needs a box confirm.

## Licensing

This backport's own work (launcher, shims, patch scripts) is MIT — see
[LICENSE](LICENSE). Hermes Agent is MIT-licensed and vendored with its
license preserved at `app\hermes-agent\LICENSE` (© 2025 Nous Research).

The pinned runtimes under `runtime\` are third-party distributions under
their upstream licenses — Python (PSF-2.0), Node.js (MIT), Git for Windows
(GPLv2, invoked as a separate program), ripgrep (MIT/Unlicense), cua-driver
(MIT), agent-browser (Apache-2.0), Supermium (Chromium, BSD-3-style; full
component list in the binary at `chrome://credits`). Complete attribution
per component: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
