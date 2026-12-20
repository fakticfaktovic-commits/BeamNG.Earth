# Desktop region launcher — project handoff

Last updated: 2026-12-20

## Latest repository changes
- Documentation commit: `2f1bcbdefc1600ff9ea52df00a5cca19ad675ecb`.
- Branch-scoped Windows build workflow: `.github/workflows/desktop-region-launcher-build.yml` (commit `ebdcc0924702fe962fde95d3ae66a4ecfa9b447b`). It is intended to build and upload a Windows EXE as an Actions artifact only; it does not publish a release.
- Workflow run `50642789763` (run #1) failed in `grains` because FFmpeg was missing (`error: ffmpeg: program not found`).
- Added Chocolatey FFmpeg installation before texture-bank packing. Workflow fix commit: `f1efd83bddd1db2660235d70d4e0e81de1078536`.
- Workflow run `50643183522` (run #2) completed successfully on 2026-12-20. Both `grains` and `windows` jobs passed, including `Build standalone EXE`, `Smoke test packaged server`, and artifact upload. Run URL: https://github.com/fakticfaktovic-commits/BeamNG.Earth/actions/runs/50643183522.
- Windows artifact: `BeamNG-Earth-desktop-region-launcher-windows`, artifact ID `17374081976`, 254,149,594 bytes (~242.3 MiB), expires 2027-01-03T15:43:49Z. It is an Actions artifact, not a GitHub Release.

## Latest reported launch failure and fix in progress
- User tested the first EXE and received: `the mod folder is missing: ..._MEI...\\mod\\beamng_earth`. The app bundle therefore failed before the desktop/game workflow could proceed; the earlier server-only smoke test did not catch this.
- Build commit `179b7b530ae6326ea53558d2b3822bde95e4b662`: package `mod/beamng_earth` and `mod/texture_sources` into one ZIP data asset instead of relying on PyInstaller's recursive directory collection.
- Runtime extraction commit `bd0595dcec7cee469d1daee1b6acb95bb93b9703`: frozen `install.py` safely extracts that archive into the PyInstaller temporary bundle when the mod tree is absent.
- Bundle smoke-test commit `cf5362ed95010c34ed355df2b767de391dfb216a`: added `--check-mod-bundle`, which imports the installer (thereby exercising extraction) and verifies both directories.
- Workflow commit `7b987221306d474b01cd6f1e6b1908384e0527b1`: Windows build now runs `--check-mod-bundle` before uploading the EXE.
- This fix is committed on `feature/desktop-region-launcher`; the new workflow run and artifact still need to complete before a replacement EXE is ready. Do not reuse the previous 1.11.5-beta artifact.

## Goal
A standalone Windows BeamNG.Earth executable opens a desktop map before starting the game. The user selects a rectangle, the app queues its geographic bounds for the existing persistent offline-area downloader, and Play starts the normal BeamNG.Earth launcher. This is an application feature, not a BeamNG mod-folder installation.

## Repository and branch
- Repository: https://github.com/fakticfaktovic-commits/BeamNG.Earth
- Working branch: `feature/desktop-region-launcher`
- Never commit this work to `main`.
- Upstream base recorded at start: `TecnaGamer/BeamNG.Earth` dev commit `7c283f56bf4048818ab13f07634043c599e2b6ce`.

## Current implementation recorded
- `desktop_launcher.py`: Tkinter desktop map UI with OSM tiles, rectangle selection, coordinate display and Play.
- `launcher.py`: on a normal Windows launch with no CLI args, opens the desktop UI; `--no-desktop` prevents reopening it when the GUI launches the app.
- GUI Play starts the frozen executable with `--no-desktop`; source mode starts `launcher.py --no-desktop`.
- GUI persists selected bounds as JSON at `%LOCALAPPDATA%\\BeamNG.Earth\\desktop-region.json`.
- `server/earthd.py`: on server startup, reads that JSON and submits bounds to the existing `server.areas.add(south, west, north, east, "Desktop selected region", "data", False)` queue. On success it renames the handoff file to `.queued`; the existing Areas manager is intended to persist and resume the download.
- Existing area manager in `server/areas.py` has area planning, limits, persistence and resume behavior. The max area is 2500 km²; minimum is 0.05 km².
- The GUI has a server-only download mode using `--no-game`; confirm process lifecycle and resume behavior in an actual Windows run.

## Existing commit(s) remembered
- `78c41ce571e496efaec2f51a7caa482156359044`: auto-open desktop GUI on normal Windows launch; `--no-desktop`.
- `9cd799be707fc2ea046665d81fa2d0d601e69e65`: GUI Play starts launcher with `--no-desktop`, status text.
- `e64d7a1dce589d3d4e849f818b0973423af7d3a5`: persist selected bounds JSON (cache path was subsequently aligned to LOCALAPPDATA).
- More commits may exist after these; inspect branch history/head before editing.

## Packaging
The project already has `tools/build_app.py`, which builds the one-file Windows EXE, and `.github/workflows/release.yml` contains the authoritative Windows build recipe:
1. Python 3.12
2. `python tools/build_native.py`
3. `python tools/build_weathersynth.py`
4. `python -m pip install pyinstaller==6.22.3 -r server/requirements.txt`
5. `python tools/build_bootloader.py`
6. Build weather grain and texture banks from `native/weathersynth` (see release workflow).
7. `python tools/build_app.py --require-own-bootloader --require-weathersynth`
8. Smoke-test `--server --help` and `--check-numpy`.
The release workflow only triggers for main/dev pushes and is not the desired trigger for this feature branch. A separate branch-scoped build workflow produces a downloadable Actions artifact without publishing a release. The first run exposed a missing FFmpeg dependency for `texbank-pack`; the feature workflow now installs FFmpeg before that step.

## Important caveats / not yet verified
- A new Windows EXE artifact has been built successfully and its packaged-server smoke test passed. The desktop GUI, map selection, region handoff, offline downloader, and restart/resume behavior have NOT yet been tested end-to-end on a Windows desktop. The user's previously installed `BeamNG.Earth-1.11.4-beta.exe` remains an older build.
- The local business of the feature isn't validated until a Windows executable is built and launched.
- Check that the selected-region folder is created before writing the JSON.
- Check imports in `server/earthd.py` (`json`, `os`, logger) and verify `Areas.add` return contract at current branch head.
- Check whether `--no-game` download mode is stopped cleanly; interruption should resume because the Areas manager persists state, but verify this.
- Ensure PyInstaller includes `desktop_launcher.py` (the runtime import is conditional in launcher.py); the Windows smoke test should explicitly launch the EXE without args and verify the GUI opens.
- Do not claim success based only on GitHub commits or a successful packaging job. Need real Windows GUI and downloader validation.

## Next actions for the next chat
1. Inspect latest branch head and recent commits.
2. Read current `desktop_launcher.py`, `launcher.py`, `server/earthd.py`, and relevant `server/areas.py` methods. Validate path, imports, bounds order, add() result and persistence.
3. Download artifact `17374081976` from run `50643183522` if a local binary inspection or Windows GUI test environment is available.
4. Test launch path, map selection, region queue, server-only download, restart/resume, and Play on Windows.
5. Update this document on every meaningful implementation, build, test, or known-issue change. Keep the date and exact commit/run IDs current.
6. Only then call the EXE fully validated. Keep all commits on this feature branch.

## User workflow constraints
- User launches a standalone EXE; do not ask them to install a BeamNG mod into a mods folder.
- User prefers execution over progress chatter and does not want repeated confirmations/questions.
- Do not ask the user to run Git commands or browse the repository unless absolutely unavoidable.
