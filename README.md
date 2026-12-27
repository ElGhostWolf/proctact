# ProcTact

[Español](README.es.md) · **v0.6.0-alpha** · Windows 11 / x64 · MIT

ProcTact is a local, open-source Windows performance assistant. Choose a game, observe CPU contention, and temporarily lower the CPU priority of compatible background apps. It restores the original priorities when the game exits. **It does not promise an FPS increase, or claim to free RAM by changing CPU priority.**

> Alpha release: automated logic tests have passed. A Windows x64 portable build passed its packaged smoke test (bundled runtime, locale, tray import and icon extraction). Real priority changes, tray interaction and the bilingual GUI still require hands-on validation. No real FPS improvement has been measured.

## Download for Windows x64

[**Download ProcTact v0.6.0-alpha (portable ZIP)**](https://github.com/ElGhostWolf/proctact/releases/download/v0.6.0-alpha/ProcTact-windows-x64.zip) · [Release notes and SHA-256 checksum](https://github.com/ElGhostWolf/proctact/releases/tag/v0.6.0-alpha)

1. Extract the entire ZIP to a folder.
2. Open `ProcTact\ProcTact.exe`. Keep the `_internal` folder next to the executable.

No Python installation, installer, or command prompt is required. The executable is unsigned; don't disable Windows security protections. This is an alpha, not a verified FPS boost.

## Features

- Launcher-inspired interface with English and Spanish language switcher, runtime statistics and a searchable desktop app library with locally extracted icons.
- Per-game profiles, optional detection of saved profiles and independent background-app exclusions. Choose a real game process whenever possible; a launcher that remains running keeps its profile armed.
- Smart mode waits for two consecutive CPU contention samples (background app ≥2% normalized CPU and target ≥1% or system ≥60%). Direct mode is optional and adjusts the same compatible families without waiting for those thresholds.
- Only compatible, same-account background processes with Normal priority are eligible. A verified-change counter checks the actual priority. Browsers and specific editors are supported, not arbitrary services or processes.
- A recovery journal records PID, creation time, executable path, owner and original priority before changes; rollback avoids reusing PIDs or overwriting externally changed priorities. Restore on stop/game exit; recovery retries after unexpected closure.
- System tray mode and local post-session reports. Before/after values appear only when baseline samples from the same game are available. Compare matching PresentMon CSVs; there is no built-in FPS capture.
- No subscriptions, telemetry, drivers, process termination, memory cleaning, antivirus disabling, registry tweaks, or game injection.

## Start developing on Windows

1. Install Python 3.11+ (Python 3.13 x64 recommended): [python.org](https://www.python.org/downloads/windows/).
2. Extract the source archive and run `setup.bat`. It creates a local `.venv`, installs dependencies and runs the test suite.
3. Launch `launch.bat` (uses pythonw, so the console closes). If the window fails to open, `debug-launch.bat` shows diagnostic output.

## Build the standalone Windows app

Run `build-portable.bat` once on Windows. It installs PyInstaller in the virtual environment, runs tests, builds `dist\ProcTact\ProcTact.exe` with no console and smoke-checks the bundled runtime. Keep the **entire `dist\ProcTact` directory**, including dependencies, together. The built app can run on compatible Windows PCs without Python installed. The unsigned alpha is not a code-signed release; don't disable OS protections to run it.

[PyInstaller is not a cross-compiler](https://pyinstaller.org/en/stable/). This repository contains the source. The published [Windows portable alpha](https://github.com/ElGhostWolf/proctact/releases/tag/v0.6.0-alpha) was built and tested by GitHub Actions.

## GitHub Actions

The included `.github/workflows/windows.yml` runs tests on Windows, builds an x64 portable executable, checks the packaged Tcl runtime, dependencies, both languages and icon extraction, then uploads a portable ZIP with SHA-256 and a smoke report. It supports manual runs (Actions → Test and build Windows portable → Run workflow) and branch/tag builds. The [successful Windows CI run](https://github.com/ElGhostWolf/proctact/actions/runs/52144502088) passed 32 tests and the packaged smoke test. A separate publishing workflow verified the ZIP and checksum and attached them to the v0.6.0-alpha pre-release. The regular build workflow uploads artifacts rather than publishing a release.

## How to use

Choose a game in Applications; if it is missing, open it and refresh or add its executable. Choose Smart or Direct mode, optionally turn on Auto profiles, then click Activate boost and confirm the scope. When you finish, click Stop and restore or exit the target. The tray menu also allows stopping and restoring. To switch language, stop first, then select Español or English at the top; the choice persists locally.

Eligible background app families are intentionally narrow: Chrome, Edge, Firefox, Brave, Opera, Vivaldi, VS Code, Notepad++, Sublime Text, Paint.NET, Inkscape and GIMP (specific executable names only). Services, launchers, voice/chat, audio, recording tools, drivers, antivirus, anticheat and unrecognized processes remain excluded. Do not run as administrator. If restoration is pending, reopen ProcTact or click Restore; do not delete the journal. Local preferences and the journal are stored in `%LOCALAPPDATA%\ProcTact`; exported JSON omits full process paths and PIDs, but review app names before sharing. No remote telemetry.

## Development and testing

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m proctact compare examples/before.csv examples/after.csv
```

The examples are synthetic data, not results from a physical PC. CPU is normalized across logical cores; RAM working set does not mean reclaimable memory, and process I/O does not necessarily equal physical disk throughput. The A/B importer expects one process/swap-chain group per run and a matching time column. Average FPS uses the mean frame interval; 1% low uses the mean of the slowest 1%; P99 uses nearest rank. Presented FPS may differ from rendered/native FPS. Repeat matched runs and report limitations.

Current validation: 32 automated tests passed on Linux and [Windows CI](https://github.com/ElGhostWolf/proctact/actions/runs/52144502088); the tests simulate all priority changes. A source-level smoke test also passed on Linux. A local Windows x64 build passed its packaged smoke test (`frozen=true`, Tcl 8.6.15, language switch, Windows tray backend and executable icon). Interactive GUI/tray and real priority rollback still need validation. See [CHANGELOG.md](CHANGELOG.md) and [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE). Third-party software remains under its respective license. App icons are read from the installed local executable and are not bundled in this project.

References: [PresentMon](https://github.com/GameTechDev/PresentMon), [psutil](https://github.com/giampaolo/psutil), [pystray](https://pystray.readthedocs.io/en/latest/usage.html), [Windows scheduler priorities](https://learn.microsoft.com/en-us/windows/win32/procthread/scheduling-priorities).
