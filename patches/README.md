# Patch scripts that produced this tree

These are the idempotent scripts used to backport the pinned runtimes to
Windows 7. They were run against the tree in place; they are shipped here for
reproducibility, review, and re-application after a runtime upgrade.
Full context for every change is in `..\LIMITATIONS.txt`.

## Import renames (byte-length-matched PE edits)

Windows 7's loader binds an already-loaded System32 module **by name** before
any directory search, so a same-named shim beside a consumer never wins when
the OS copy is preloaded (AV injectors preload system DLLs). The fix in each
case was to rewrite the import string in every consumer PE to a unique,
same-byte-length name and deploy the shim under that name.

| Script | Rename | Consumers |
|---|---|---|
| `rename_synch_imports.py` | `api-ms-win-core-synch-l1-2-0.dll` → `w7-waitonaddress-shim-l1-2-0.dll` | 41 binaries (7 wheel pyds, 19 pip exes, rg.exe, agent-browser, 4 cua binaries) |
| `rename_cuasys_imports.py` | `ole32/user32/d3d11/userenv` → `ole7x/u32w7x/d3d7x/usrenv7.dll` | cua-driver.exe, cua-driver-uia.exe, cua_driver_sdk.dll ONLY |
| `revert_broad_cuasys.py` | reverts an over-broad earlier pass that renamed 58 unrelated binaries | (safety net, keep) |

The `bcryptprimitives.dll` → `bcprngshim_w7x64.dll` rename used the same
technique (consumers: pydantic_core, cryptography, jiter, watchfiles, anydoc,
nemo_relay, winpty pyds, rg.exe, cua-driver and agent-browser binaries).

**Scope rule (learned the hard way):** only rename binaries whose ENTIRE import
set of that DLL the shim covers. Renaming every ole32/user32 consumer in the
tree broke `_ctypes`, pywin32 and node within minutes — see
`revert_broad_cuasys.py`.

## Shim build/deploy

- `shims\*.c` / `shims\*.def` — sources. Built with MinGW-w64
  (`-shared -static`); the import names resolve through the UCRT API-set
  schema, which KB3063858 provides.
- `collect_k32.py`, `grow_kernwin7.py`, `rebuild_kernwin7_def.py` — generate
  the kernwin7 forwarder export list (union of every patched binary's
  kernel32 imports; 192 exports).
- `install_shims.py`, `deploy_cua_shims.py` — deploy shim DLLs into every
  directory a renamed consumer loads from.
- `diff_kernwin7.py`, `diff_kernwin7_fixed.py`, `show_dll_funcs.py`,
  `pe_imports.py`, `survey_imports.py`, `survey_dlls.py`, `survey_cua.py` —
  PE import-table audit tooling (x64-correct parsing; run instead of
  re-deriving a parser).

## Verification

- `find_hermes_apis.py` — locates the Hermes source touch points patched for
  the console fixes.
- `test_pipe_interactive.py` — pipe-mode terminal behavior (no ConPTY on 6.1).
- `ab_daemon_test.py` — agent-browser daemon spawn/IPC pattern (stdout/stderr
  to files in the socket dir, never pipes — forked daemons inherit handles).

Re-run order after upgrading a runtime: survey imports of the new binaries,
re-apply the renames (scripts are idempotent), re-deploy shims, then run
`Hermes-Doctor.bat` and `Win7-DLL-Check.bat` on the target box.
