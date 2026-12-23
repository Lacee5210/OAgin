# OAgin 0.5.97

## Highlights

- Fix Quake 4's openQ4 runtime content search path by explicitly binding the installed Engine Core's `baseoq4` content root through `fs_cdpath`.
- Keep the user's Quake 4 retail `q4base` directory separate under `fs_basepath`; no game files are bundled or duplicated.
- Add isolated Quake 4 process startup diagnostics and capture Android native process-exit records and recent openQ4 logs.

## Upgrade notes

Install OAgin 0.5.97, keep the already installed Quake 4 Core, and launch the existing Quake 4 profile again. The Quake 4 native Core does not need to be rebuilt or re-downloaded.

The Quake 4 device launch still needs confirmation on the target Android device before gameplay is marked validated.
