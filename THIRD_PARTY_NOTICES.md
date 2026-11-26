# Third-Party Notices

This repository redistributes the following third-party software, unmodified
except where "patched" is noted. Each entry lists its license, the license
location inside this tree, and the upstream source. License texts shipped
inside the tree are authoritative; this file is an index.

This repository's own LICENSE (MIT) covers only the backport's original work
(launcher, shims, patch scripts, documentation). The largest part of the code
here is Hermes Agent, distributed under its own MIT license: see
`app\hermes-agent\LICENSE` (Copyright (c) 2025 Nous Research). This project is
an unofficial backport, not affiliated with or endorsed by Nous Research.

The backport's own compatibility work (import renames, shim DLLs, launcher
fixes) is described in LIMITATIONS.txt and `patches\`.

## 1. Hermes Agent (the vendored application)

- **What:** Hermes Agent v2026.9.24, commit f97608f, full source tree under
  `app\hermes-agent\`
- **License:** MIT — Copyright (c) 2025 Nous Research
- **License text:** `app\hermes-agent\LICENSE` (preserved in place)
- **Source:** https://github.com/NousResearch/hermes-agent
- **Modification:** patched for Windows 7 (console code-page/font/geometry,
  no-ConPTY pipe fallback, banner ASCII fallback, lazy-deps Matrix gate);
  every change is documented in `LIMITATIONS.txt`
- **Trademark note:** "Hermes" / "Hermes Agent" are project names of Nous
  Research. This repository is an unofficial backport and is not affiliated
  with or endorsed by Nous Research. The MIT license does not grant trademark
  rights.

## 2. Python 3.12.14 (Windows 7-compatible build)

- **What:** adang1345 PythonWin7 embeddable build (amd64), under
  `runtime\python\`, plus third-party packages installed into its
  site-packages (see §7)
- **License:** Python Software Foundation License 2.0
- **License text:** `runtime\python\LICENSE.txt` (ships with the runtime)
- **Source:** https://github.com/adang1345/PythonWin7 (build packaging MIT;
  the interpreter itself is PSF-licensed)

## 3. Node.js 20.19.2 (Windows 7-compatible build)

- **What:** vladimir-andreevich win7 build under `runtime\node\`, including
  the npm package agent-browser 0.26.0 in its prefix
- **License:** Node.js license (MIT-style, "Copyright Node.js contributors")
- **License text:** `runtime\node\LICENSE` (ships with the runtime)
- **Source:** https://github.com/vladimir-andreevich/node.js-windows-7
  (repackaging of official Node.js source)

### 3a. agent-browser 0.26.0 (npm package)

- **License:** Apache-2.0
- **Source:** https://github.com/vercel-labs/agent-browser
- **Location:** `runtime\node\node_modules\agent-browser\`
- **Modification:** its native binary's import table was patched for Win7
  (documented in LIMITATIONS.txt); no license-relevant content changed

## 4. Git for Windows (PortableGit 2.46.2)

- **What:** full PortableGit distribution under `runtime\git\`
- **License:** GNU General Public License v2.0
- **License text:** `runtime\git\LICENSE.txt` (ships with the runtime)
- **Source code:** https://github.com/git-for-windows/git/releases
  (tag v2.46.2.windows.1 — source tarballs published by upstream)
- **Note:** GPL software invoked as a separate program by the launcher
  ("mere aggregation"); the rest of this repository keeps its own licenses.
  2.46.x is the last Git for Windows line supporting Windows 7.

## 5. Supermium v144-r5 (Chromium 144 fork for Win7/8.1)

- **What:** official nonsetup portable distribution under
  `runtime\browser\Supermium\`, including its own Win7 shim DLLs
  (`p_*.dll`, `ucrtbase.dll`, `DWrite.dll`, ...)
- **License:** Chromium and its bundled third-party components are licensed
  under BSD-3-Clause and the licenses embedded in the binary — the full list
  is available in the browser at `chrome://credits`. The upstream release
  archive ships no standalone license file.
- **Source:** https://github.com/win32ss/supermium
- **Trademark note:** "Supermium" is the project name of its author (win32ss);
  "Chrome"/"Chromium" marks belong to Google LLC. No trademark is claimed or
  granted by this redistribution.
- **Security note:** this is a fork of an older Chromium (144) maintained for
  legacy Windows; it receives updates on the fork's schedule, not Google's.

## 6. Standalone tools

| Tool | Version | License | Source |
|---|---|---|---|
| cua-driver (trycua) | 0.32.0 | MIT | https://github.com/trycua/cua (libs/cua-driver) |
| ripgrep (BurntSushi) | 15.2.0 | MIT OR Unlicense (dual) | https://github.com/BurntSushi/ripgrep |

Both are redistributable; neither archive ships a license file, so this notice
serves as the license attribution. Import tables were patched for Win7 (see
LIMITATIONS.txt).

## 7. Python packages in `runtime\python\Lib\site-packages\`

Installed from PyPI. Most are MIT/BSD/Apache-2.0/PSF (permissive). Copyleft
and otherwise notable entries:

| Package | Version | License | License text in tree |
|---|---|---|---|
| edge-tts | 7.2.7 | LGPL-3.0 | `edge_tts-7.2.7.dist-info\licenses\` |
| mautrix | 0.21.1 | MPL-2.0 | `mautrix-0.21.1.dist-info\licenses\` |
| certifi | 2026.10.23 | MPL-2.0 | `certifi-*.dist-info\licenses\` |
| pathspec | 1.1.1 | MPL-2.0 | `pathspec-*.dist-info\licenses\` |
| tqdm | 4.67.3 | MPL-2.0 AND MIT | `tqdm-*.dist-info\licenses\` |
| aiohttp | 3.14.3 | Apache-2.0 AND MIT | `aiohttp-*.dist-info\licenses\` |
| pywin32 | 311 | PSF-2.0 | (see §2, same license text) |

All packages are redistributed unmodified. MPL-2.0, LGPL-3.0 and Apache-2.0
require retaining the license notices, which ship inside each package's
`dist-info\licenses\` directory and remain in place. Corresponding source
code is public on PyPI (sdist) for every listed package.

## 8. Shims and patch tooling

`shims\*.c` / `shims\*.def` and `patches\*.py` are original work of this
backport (MIT, this repository's LICENSE). `shims\kernwin7.dll`,
`bcprngshim_w7x64.dll`, `w7-waitonaddress-shim-l1-2-0.dll`, `ole7x.dll`,
`u32w7x.dll`, `d3d7x.dll`, `usrenv7.dll` are built from those sources with
MinGW-w64 (runtime-independent, no GPL contamination; the MinGW runtime is
not linked into `-static` shim builds beyond the UCRT API set, which Windows
itself provides).
