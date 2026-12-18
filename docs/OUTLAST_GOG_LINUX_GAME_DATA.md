# Outlast — GOG Linux game-data import

This guide is for the OAgin `outlast` ARM64 Core. It documents the input format required by the existing Linux x86-64 compatibility runtime.

## Important platform distinction

The OAgin Outlast Core does **not** execute the Windows `OLGame.exe`. It loads the Linux x86-64 game executable:

`Binaries/Linux/OLGame.x86_64`

The runtime translates this x86-64 guest executable to Android ARM64 with the pinned clean-room Cranelift runtime. It is not a native ARM64 Linux build of Outlast and it does not convert the Windows executable.

GOG lists Outlast for Windows, Linux and macOS, and provides an offline-installer option without requiring GOG Galaxy. Download the **Linux** installer from the owner's GOG library. Do not use a Windows installer as the source for this Core.

## Required installed game layout

Import the complete Linux installation, preserving its relative paths:

```text
Outlast/
├── Binaries/
│   └── Linux/
│       └── OLGame.x86_64
├── Engine/
└── OLGame/
```

The executable must be a little-endian ELF64 x86-64 (EM_X86_64) file. The base `Engine/` and `OLGame/` trees must both be present. Do not rename `OLGame.exe` to `OLGame.x86_64`; changing a filename does not convert a PE executable into Linux ELF.

A useful check on a Linux computer is:

```bash
file Binaries/Linux/OLGame.x86_64
```

The result should identify an ELF 64-bit x86-64 executable. If the GOG installation does not contain this exact path, it is not the Linux package expected by the current Core.

## Import into OAgin

After the Outlast Core host integration is installed in OAgin:

1. Grant the storage access requested by OAgin, or use its **IMPORT GAME FOLDER** picker.
2. Copy/import the *contents* of the installed Linux Outlast directory so the resulting root is:
   `/storage/emulated/0/OAgin/Games/Outlast/`
3. Confirm that the three required entries are directly below that root: `Binaries/Linux/OLGame.x86_64`, `Engine/` and `OLGame/`.
4. Let OAgin complete its private-profile staging and file validation. The shared folder is the user-managed source; the runtime launches from OAgin's app-private staged copy.

Avoid an extra nested directory such as `Games/Outlast/Outlast/Binaries/`.

## What is and is not shared with the Windows build

The Windows GOG installation and Linux GOG installation are distinct platform packages. Some cooked content may be similar, but this runtime's accepted input is the complete Linux package, including its Linux executable. Do not merge the Windows `Binaries/Win32/` tree into the Linux tree or assume the Windows 1.0/1.0a executable is compatible.

The separate Windows recomp project has its own exact executable and licensing gates. It must not be used as a substitute for this Linux runtime.

## Core provenance and distribution boundary

The existing Outlast Core was built in the isolated Outlast-only workflow [#182](https://github.com/Lacee5210/OAgin/actions/runs/50148407137) from the pinned clean-room source documented in [OUTLAST_ANDROID_RUNTIME.md](OUTLAST_ANDROID_RUNTIME.md). Its public prerelease is [oagin-engine-outlast-50148407137](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-outlast-50148407137).

The Core contains the ARM64 runtime libraries and required license/provenance notices. It does **not** contain `OLGame.x86_64`, `Engine/`, `OLGame/`, or any other commercial game data. Do not upload the GOG installer, game executable, cooked assets, saves or generated user-specific AOT output to the public repository, CI artifacts or Core Release.

The Core's native packaging success is not a claim of playable status. The Android launch gate remains closed until the documented guest ELF-loader and Android native heap pointer-tagging security reviews are completed and the complete rendering/audio/input/lifecycle path is validated on a physical device.
