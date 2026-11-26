# Security Policy

## Supported versions

This backport tracks a pinned Hermes Agent snapshot (see `VERSION.txt`).
Only the state published from the `main` branch of this repository is
supported.

## Reporting a vulnerability

Please use GitHub's **private vulnerability reporting** on this repository
(Report a vulnerability) — do not open a public issue for security problems.

Vulnerabilities in Hermes Agent itself (not specific to this backport) should
be reported upstream: https://github.com/NousResearch/hermes-agent/security

## Handling credentials

The tree is portable and self-contained: all credentials (API keys, OAuth
tokens) live in `data\.env` / `data\auth.json` under the user's copy of the
tree, which is excluded from this repository by `.gitignore`. Never commit
`data\`.

## Known security-relevant caveats

- **Supermium is an older Chromium** (144, maintained by the win32ss fork on
  its own schedule, not Google's). It is bundled so the agent's browser tool
  works on Windows 7. Do not use it as your daily browser; sites may also
  serve it modern-JS that a legacy Windows lacks APIs for.
- **The tree bundles a fixed, pinned toolchain** (Python 3.12.14, Node
  20.19.2, Git 2.46.2). Security updates require re-pinning and re-running
  the import-rename patches in `patches\` — see `patches\README.md`.
- **E2EE is unavailable for the optional Matrix gateway** on Windows
  (python-olm has no Windows wheels); rooms are plaintext by design. See
  LIMITATIONS.txt.
