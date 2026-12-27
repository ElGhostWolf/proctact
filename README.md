# ProcTact

[Español](README.es.md) · **v0.7.0-alpha** · Windows 10/11 x64 target · MIT

A local, open-source performance assistant: monitor resource pressure, select a game or application, and apply only the opt-in background rules you approve.

## Download for Windows x64

[**Download v0.7.0-alpha portable ZIP**](https://github.com/ElGhostWolf/proctact/releases/download/v0.7.0-alpha/ProcTact-v0.7.0-alpha-windows-x64.zip) · [Release notes and SHA-256 checksum](https://github.com/ElGhostWolf/proctact/releases/tag/v0.7.0-alpha)

Extract the whole ZIP, open `ProcTact/ProcTact.exe`, and keep `_internal` next to the executable. No Python installation, installer, administrator privileges or command prompt required. This is an **unsigned alpha**. Do not disable Windows security protections.

## What's new in v0.7

- Opt-in categories (communication, peripheral/RGB apps, secondary launchers, cloud/media/mail) and exact-path rules: keep, lower CPU priority, or request a graceful close. New categories default to keep.
- Separate confirmation before WM_CLOSE, configurable timeout, no forced termination; explicit reopening only after an observed exit. Reopen does not restore documents or sessions.
- Windows service, token/integrity, account/session, target-tree and active-launcher safeguards; unknown safety checks fail closed.
- Available RAM, used percentage, top CPU/RSS consumers, customizable Smart thresholds and three presets.
- Compact dashboard, per-app actions, cleaner app library, benchmark cards and measured minimum window size: the scrollable table shrinks while bottom controls remain visible.
- The original CPU priority recovery journal and rollback format are unchanged.

## Validation

67 automated tests passed on Windows 11 x64. Real disposable-window validation on Windows 11 confirmed Normal → Below Normal → Normal, recovery after target exit and ProcTact close, WM_CLOSE without forced termination, timeout leaving an unresponsive app alive, and a confirmed reopen with a new process. The actual portable interface and packaged runtime were tested.

The final EXE passed normal-window resize checks at Tk's 100% and 125% equivalent scaling (96/120 DPI, without altering the system display setting). Measured minimum client sizes on the test PC were 940×814 and 974×872; the program derives its minimum from actual widget geometry. [Validation reports](validation/).

These are functional and guardrail tests, **not a measured FPS or memory gain**. Windows 10 and broader real-game/launcher combinations remain unverified. Compare matched PresentMon captures before attributing any gain.

## Development

Use a new directory on Windows with Python 3.11+; run `setup.bat` then `launch.bat`. Run `build-portable.bat` to make a console-free portable. Tests: `python -m unittest discover -s tests -v` inside the project's virtual environment. Layout probe: `python portable_entry.py --layout-check validation/layout-local.json`.

Profile settings and recovery journals stay local. Never run two versions simultaneously, delete a pending recovery journal, or use the new features with unsaved work; review the requested change first. [Architecture and limitations](CAMBIOS_v0.7.md) · [Security](SECURITY.md) · [License](LICENSE). Previous [v0.6.0-alpha release](https://github.com/ElGhostWolf/proctact/releases/tag/v0.6.0-alpha) remains available.
