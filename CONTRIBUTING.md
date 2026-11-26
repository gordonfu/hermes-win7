# Contributing

Thanks for improving the Windows 7 backport!

## Where should the fix go?

- **Win7-specific problems** (console rendering, DLL loading, shims,
  portability, launcher): fix them **here** — open an issue or PR on this
  repository. LIMITATIONS.txt records every fix applied so far and how it was
  verified; continue that log in your PR.
- **Hermes Agent problems** (anything that also breaks on Win10/11):
  fix them **upstream** at https://github.com/NousResearch/hermes-agent
  (their CONTRIBUTING.md applies — search existing issues/PRs first). This
  tree vendors a pinned snapshot; we re-vendor after releases.

## Rules for this repository

1. Every change to the tree must keep the tree **portable**: no writes
   outside the folder, no registry edits beyond the documented console
   fixes, no absolute paths (the pip trampoline removal in
   `runtime\python\Scripts\` exists precisely because of that).
2. Binary/import-table changes must go through the idempotent scripts in
   `patches\` (byte-length-matched renames, shim deployment) — never hand-
   patch binaries, and never name-shim a DLL that exists in the target OS's
   System32 (see LIMITATIONS.txt for the failure history).
3. Verify on a real Windows 7 SP1 x64 box before claiming a fix: run
   `Hermes-Doctor.bat`, `Win7-Console-Check.bat` and `Win7-DLL-Check.bat`
   on the box and attach the reports.
4. `data\` is never committed. It holds user credentials and state.

## Reproducing a runtime upgrade

See `patches\README.md` for the survey → rename → deploy → doctor procedure
after bumping any of the pinned runtimes.
