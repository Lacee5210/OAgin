# Quake 4 Balanced graphics preset — OpenGL recovery failure

Date: 2026-12-28  
Source: user-provided device screenshot and reproduction description  
App/Core pairing context: OAgin 0.5.116 / Quake 4 Core #364 (run 52170104855), based on the immediately preceding device validation

## Reproduction reported by the user

1. Increase the in-game Quake 4 graphics quality to **Balanced**.
2. Quake 4 exits back to the OAgin Library.
3. On the next launch, the engine displays:

```text
Settings display recovery failed: Unable to initialize OpenGL.
Recovery data was retained.
```

The screen points to:

`.../files/oagin/runtime-staging/quake4_quake4/<profileId>/user-data/baseoq4/ui-settings-recovery.dat`

and says the game can start with the last saved settings after this failed display-recovery journal is removed.

## What is established

- The failure follows the Balanced graphics-quality change.
- The next engine startup cannot complete the saved display-settings recovery because OpenGL initialization fails.
- The engine retains `ui-settings-recovery.dat` rather than silently discarding the failed display transaction.
- The screenshot does not identify the exact cvar, EGL config, GL context attribute, resolution, multisampling or driver call that failed. Do not claim a specific unsupported setting without the native log.

## Existing safe recovery in OAgin 0.5.116

`Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery()` runs before the next native engine startup. It checks the previous profile's `baseoq4/logs/openq4.log` for `FATAL: Settings display recovery failed:` or `FATAL: Settings startup recovery failed:`, and verifies that the failure occurred after the latest renderer-start marker.

When that evidence is present, it atomically moves only `baseoq4/ui-settings-recovery.dat` to a timestamped backup in `baseoq4/logs/`:

`ui-settings-recovery.failed-<timestamp>.dat`

The backup preserves the original bytes. Saved settings, save games, retail PK4 files, installed Core binaries and other engine files remain untouched. Symbolic links and paths outside the app-private profile are rejected.

## Next device check

1. Press **Quit** on the error screen.
2. Start Quake 4 once more without reapplying the Balanced preset.
3. Verify that the next exported `oagin.log` contains `QUAKE4_SETTINGS_RECOVERY_ARCHIVED`, followed by successful GLES/OpenGL renderer startup and main-menu entry.
4. If the same fatal repeats, export the fresh `oagin.log`. Inspect the recovery marker and captured `openq4.log` around `R_InitOpenGL` before modifying renderer cvars or native code.

## Scope / build decision

This is a renderer-settings recovery issue, not evidence of an invalid Core or mismatched native-library provenance. Keep Quake 4 Core #364 and the verified OAgin 0.5.116 package unchanged while checking recovery. No native engine rebuild is justified by the screenshot alone. Do not retry the Balanced preset until the baseline launch has been restored and the failing renderer setting is identified.


## Uploaded crash traces — 2026-12-28

The uploaded oagin.log and protobuf tombstone establish two separate failures that must not be conflated.

### 1. The display-recovery failure is a strict Android window-policy rejection

In the earlier process PID 24622, SDL successfully creates a GLES 3.0 context with MSAA 0 and reports a 24-bit depth buffer plus 8-bit stencil. Immediately afterwards, the patched strict window-settings path emits:

"SDL3: strict screen parameter application failed: Android Activity owns window visibility and maximization"

It shuts down the already-created OpenGL subsystem and then emits the higher-level fatal:

"FATAL: Settings display recovery failed: Unable to initialize OpenGL. Recovery data was retained."

This is not evidence that EGL/GLES context creation itself failed. The specific failure is the Android Activity-owned visibility/maximization guard in tools/patch_quake4_android_window_placement.py, which currently rejects a recovered desktop hiddenWindow or maximized request before strict settings recovery can complete.

The following process PID 25920 proves that OAgin 0.5.116's existing safe recovery executed successfully: it emitted QUAKE4_SETTINGS_RECOVERY_ARCHIVED, moved the 11,640-byte journal to baseoq4/logs/ui-settings-recovery.failed-1798415472455.dat, verified installed Core #364, and recreated a GLES 3.0 context. Thus the archive/recovery mechanism is working; the remaining issue is the native Android window-state policy.

### 2. A separate native renderer SIGSEGV occurred in an earlier process

The protobuf tombstone is from PID 23859 / TID 23900 (SDLThread) at 2026-12-28 00:44:38 +0100. It records SIGSEGV (signal 11), SEGV_MAPERR, and a null pointer dereference.

The native stack begins inside the APK's librenderer-gles_arm64.so at module-relative PCs 0x304788 and 0x24f110, then enters libgame-sp_arm64.so at 0x260e78, 0x319374, 0x319dac and 0x23b560, followed by the named engine frames idSessionLocal::Draw(), idSessionLocal::UpdateScreen(bool) and idCommonLocal::Frame(). The fault therefore occurs on the SDL render thread during a game-frame draw path, not in Java startup or the Core installer.

The current post-recovery PID 25920 log also repeats a renderer bootstrap inconsistency on the actual Core #364:
- selected renderer tier: ModernGL41;
- bridge=none, modernExecutor=no, defaultVisible=ARB2;
- the GLES path reports that it has no ARB assembly programs/ARB2 bridge;
- it then reports that the modern tier is routed through an ARB2 compatibility bridge even though that bridge is absent on the ES profile.

This is a concrete compatibility warning on the current build and a diagnostic lead for the draw-path crash, but it does not by itself prove which null pointer was dereferenced. Do not assign fault to the Mali driver or alter renderer source until the two exact PCs are symbolized against the APK's matching ELF files.

### 3. Exact-binary Ghidra analysis

Added a diagnostics-only workflow at .github/workflows/quake4-renderer-crash-symbolication.yml. It downloads OAgin v0.5.116, verifies the published APK SHA-256, extracts the exact renderer/SP-game libraries, and uses the installed Ghidra headless analyzer on the self-hosted Linux runner. It analyzes the two renderer PCs and four SP-game caller PCs listed above. It does not configure Gradle, NDK, Meson or Ninja, and does not compile or publish any Engine Core. Its temporary APK/project directory is removed at the end; the persistent Quake 4 incremental build cache is untouched.

### Current decision

Keep OAgin 0.5.116 and Quake 4 Core #364 installed as the recovery baseline. The display-recovery policy has a source-level fix candidate: Android Activity-owned hide/maximize state should be treated as non-authoritative and ignored during strict recovery, while preserving the actual Activity Surface state. The independent SIGSEGV remains under symbol-level investigation; no speculative renderer/null-pointer patch has been applied yet.


## Ghidra locator retry — 2026-12-28

The first diagnostics workflow run (#1) successfully downloaded the exact OAgin 0.5.116 APK and verified its SHA-256, extracted the renderer and SP game libraries, then stopped because analyzeHeadless was not found in PATH, the home-directory search (depth 7), /opt or /usr/local. The temporary 213 MB APK/workspace was removed successfully; persistent engine caches were not touched. The locator now searches deeper and includes /usr/share, /usr/lib, the runner's Dokumentumok and Downloads trees, plus locate's index. No APK, engine binary or source was changed.


## Strict Android window-state recovery source fix — 2026-12-28

The uploaded device log identifies the actual display-recovery fatal as the Q4-specific preflight guard Android Activity owns window visibility and maximization, after GLES 3.0 context creation succeeds. The existing recovery journal archive ran successfully, so this is not a remaining archive/recovery-file failure.

Patch v2 removes that Android-only rejection. Saved desktop hidden/maximized flags are ignored on Android because Java Activity/Surface owns visibility and size. The synthetic strict-window test must show that a saved hidden or maximized setting is safely applied while the live Android surface remains visible, non-maximized, and at its Activity-defined dimensions. Desktop/Wayland paths remain unchanged.

The independent SIGSEGV from the earlier SDLThread draw path is not yet symbolized. No renderer null-pointer code is altered based only on the tombstone addresses or the ModernGL41/ARB2 warning.


## Ghidra first-pass findings — exact OAgin 0.5.116 APK ELF

The diagnostics-only workflow [Ghidra run #2](https://github.com/Lacee5210/OAgin/actions/runs/52191927387) found the Ghidra installation at `/opt/ghidra/support/analyzeHeadless`, verified the exact published APK SHA-256, extracted the two crash-related ARM64 ELF files, and completed both analyses. The 420 MB temporary APK/project directory was removed successfully; persistent engine caches were untouched.

The tombstone records `x19 = 0x30` at renderer PC `0x304788`. Ghidra identifies the exact instruction as:

```asm
ldr w8, [x19, #0x428]
```

The effective address at the fault is therefore `0x458`, a low invalid address consistent with a null/near-null object base plus a member offset. Auto-analysis places the instruction in stripped function `FUN_003034b8` inside `librenderer-gles_arm64.so`; the name is not a recovered source symbol. Its decompilation is 871 lines, while the initial analysis script emitted only the first 220, so the data-flow producing x19 was not in that report. This does not yet identify the source-level object or prove which caller supplied the invalid base pointer.

The SP library's PC `0x319374` is in stripped function `FUN_003190f8` and is a SIMD floating-point multiply; its decompilation performs interpolation over pointer-backed float/vector arrays. The additional SP offsets `0x260e78`, `0x319dac` and `0x23b560` did not all land in auto-identified executable functions, so the renderer's invalid object base remains the stronger direct fault site.

The Ghidra analysis script is expanded to emit the full decompilation (up to 1,600 lines), all instructions mentioning x19 up to the crash PC, references to the containing function, and a wider instruction window. The next diagnostic run will determine where x19 becomes 0x30. No renderer source or Core binary has been modified from this partial analysis.


## PID-by-PID chronology clarification from the uploaded device log

The uploaded `oagin.log` contains more than one Quake 4 process; these events must remain separate:

- **PID 24622**: SDL successfully created a GLES 3.0 context with MSAA 0, depth 24 and stencil 8. The subsequent fatal was the strict Android window-policy rejection `Android Activity owns window visibility and maximization`; it shut down the already-created OpenGL subsystem. This is the deterministic display-recovery bug addressed by Quake 4 patch v2.
- **PID 25920**: OAgin archived the previous 11,640-byte recovery journal, verified Core #364 and launched another process. The touch trace records `command=1` for `guis/menu/settings/system.rui`, proving that this menu action was accepted. During the later renderer reinitialization, SDL created another GLES 3.0 context with MSAA=2 requested; the driver reported one buffer and four actual samples, with depth 24/stencil 8. The uploaded log capture ends at the framebuffer-attribute report, so it does not contain enough tail evidence to declare the Balanced preset fully successful or to identify a crash in PID 25920.
- **PID 23859 / TID 23900**: the separate protobuf tombstone is timestamped 00:44:38 +0100, before the PID 25920 log activity around 00:51. It reports a native SDLThread SIGSEGV in the GLES renderer. Do not claim that this tombstone belongs to PID 25920 or was caused by its specific MSAA=2 renderer reinitialization.

The two confirmed issues are therefore: (1) the strict Android Activity-owned visibility/maximization guard, which is covered by the Q4-only v2 source fix and Core build #366; and (2) a separate renderer draw-path SIGSEGV in an earlier process, still requiring the expanded exact-binary Ghidra x19 data-flow analysis. The post-recovery MSAA=2 context creation is a separate observed event, not proof of the tombstone's cause.


## Quake 4 #366 failure and v3 retry — 2026-12-28

Run #366 did not reach Meson/Ninja native compilation. The pinned source patcher applied successfully and all Python/source/host/NDK checks passed. The strict-window C++ harness aborted at the new Android Activity assertion that required `!maximized.hidden && !maximized.maximized && !maximized.minimized`. This was an over-constrained expected baseline, not a C++ engine compile/link error.

The v3 harness now saves the actual initial Android snapshot, applies one stale desktop visibility/maximization request, then asserts all Activity-owned window flags and logical dimensions are identical to the saved snapshot. This verifies no mutation without assuming a specific driver-reported initial flag state. The actual backend behavior remains the v2 policy: Android skips unsupported visibility, restore, position, size, and desktop state validation operations. The next build remains isolated to Quake 4; no other Core is selected.


## Quake 4 #369 v5 successful ARM64 build — 2026-12-28

The v5 Android Activity-owned Surface fix passed the previously failing strict SDL3 regression. The pinned openQ4 patcher reported `PASS: android-activity-owned-surface-v5 applied`; the C++ harness explicitly confirmed that saved hidden/maximized desktop requests do not mutate Android Activity-owned window flags or logical dimensions. The strict SDL query/preflight/apply/failure/Wayland/video-pin checks and the SDL3 multi-display test also passed.

The isolated Quake 4 ARM64 native build then completed all 1,295 Ninja targets successfully. It linked `libquake4.so`, `librenderer-gles_arm64.so`, the single- and multiplayer game libraries, and the supporting runtime libraries. Independent verification passed for the exact seven-library ARM64 inventory, ELF64/AArch64 architecture, SONAMEs, dependency closure, SDL_main and 16 KiB PT_LOAD alignment. The pinned upstream openQ4 source was verified pristine apart from the eight reviewed patch targets; 732 game source files remained unchanged. No other OAgin engine was selected or rebuilt.

Build workflow #369: https://github.com/Lacee5210/OAgin/actions/runs/52303574005
Source commit: `c55bc05f2e22df66b3c4f33d74598e8f4f3a01fa`. The verified native archive and SHA-256 were persisted on `Ghostware-laptop`; the separate native Release upload is still in progress at the time of this entry. No combined APK has been assembled from this Core yet, and no physical Android-device test has been performed. The separate renderer GLES SIGSEGV/Ghidra x20-producer investigation remains unresolved and must not be conflated with the now-passing SDL3 Activity-window regression.

The runner retained the persistent Quake 4 Ninja/source/dependency caches and removed only the per-run scratch workspace. The build host reported about 27 GiB free before compilation; do not clear unrelated SDKs or engine caches as part of this Quake 4 result.


## Android display-mode policy v6 — source fix candidate, device test pending

The v5 source change fixed saved hidden/maximized window-state requests, but an additional audit found strict display recovery still used SDL fullscreen-mode transitions and PC exclusive-resolution readback on Android. Those paths conflicted with the Activity-owned immersive fullscreen Surface and could leave stale PC resolution requests in the strict transition path.

The v6 candidate now no-ops SDL fullscreen and fullscreen-mode transitions only on Android, reports the Activity Surface as fullscreen-desktop, ignores saved PC desktop geometry/mode requests, and retains the actual 16:9 Surface dimensions as the renderer dimensions. Desktop/Wayland behavior remains delegated to SDL. The independent 3D resolution-scale control is not forcibly changed, and Balanced/MSAA settings are not silently downgraded.

The strict SDL C++ harness now includes Android cases for windowed/fullscreen/exclusive/fullscreen-desktop, borderless, hidden, maximize and multi-display requests. The acceptance condition is that Android performs no unsupported desktop mode mutations and that the actual Surface geometry remains unchanged. Device acceptance is pending; this source-level fix does not prove that the graphics menu is fully operational on the phone.


## Android fullscreen lifecycle refinement v7 — regression fix

The strict Android window query intentionally reports fullscreen because the Activity is immersive. The previous candidate then attempted a redundant SDL fullscreen exit before applying settings. v7 skips that desktop-only pre-transition on Android and adds a harness assertion that the existing Activity fullscreen state is not mutated. The test continues to require exactly one final synchronization and unchanged Surface geometry.


## v8 patcher anchor correction — 2026-12-28

Builds #372 and #373 failed before native compilation because the patcher matched the SDL fullscreen-state helper without the spaces used in the pinned source. It now matches the exact pinned spelling, verifies precisely two legacy/strict assignments and checks that both are rewritten to the Activity-aware state. Native ARM64 compilation and device validation remain pending.


## Quake 4 Core #391 and matched APK follow-up — 2026-12-28

The newest Quake 4-only native build #391 / run 52384125038 completed successfully and published seven verified ARM64 libraries with 16 KiB PT_LOAD alignment. Its build gate passed 642 tests (2 skipped), including the GLES supersampling-safety test, Android display-settings unit tests and SDL3 strict/multi-display contracts. The 21-file Android provenance boundary passed and all 732 upstream SP/MP game source files remained unchanged. This fixes/validates the Android display-mode policy and keeps Resolution Scale available for 3D scene rendering.

The previously released 0.5.117 APK manifest still pointed to Core #369, so a newer Core could be installed next to mismatched APK-owned libraries. A package-only OAgin 0.5.118 / versionCode 126 run is now requested with the artifact manifest pinned to Core #391; it reuses the other twelve successful Core artifacts and does not rebuild any engine. Even after package verification, the visual zoom/texture-proportion symptom and the separate SDLThread renderer SIGSEGV remain unproven fixed until the matching APK/Core is installed and tested on the physical handset with the relevant renderer log/tombstone.


## Ghidra #4: renderer x19 data-flow and tombstone/ELF discrepancy — 2026-12-28

The diagnostics-only workflow [Ghidra run #4](https://github.com/Lacee5210/OAgin/actions/runs/52398597249) completed successfully against the exact OAgin 0.5.116 APK: the APK SHA-256 was checked before extracting `librenderer-gles_arm64.so` and `libgame-sp_arm64.so`. The 420 MiB temporary APK/project directory was removed after analysis; the persistent engine caches were untouched.

For renderer module-relative PC `0x304788`, Ghidra identifies `librenderer-gles_arm64.so` instruction `ldr w8,[x19,#0x428]` inside stripped function `FUN_003034b8`. Its decoded path sets the register as follows:

- `0x003043fc: adrp x20,0x3835000`
- `0x00304400: add x20,x20,#0xbf3`
- `0x00304408: sub x19,x20,#0x3`

That produces the image-relative address `0x03835bf0`. In the decoded instruction range from `0x00304408` up to the faulting `0x00304788`, Ghidra finds no further instruction writing `x19/w19`; the intervening code repeatedly reads fields through `x19`, including offsets `0x360` through `0x454`. The direct caller reference is `FUN_003edfc0` at call site `0x003ee3f4`; immediately before the call it places `x20` in `x0` and a stack address in `x1`.

**Important discrepancy:** the earlier tombstone transcription recorded `x19=0x30` at this same renderer PC. That value is inconsistent with the register setup in the exact 0.5.116 ELF if the PC and module-relative offset are correct. This may indicate that the tombstone came from a different native binary/build, that the address/register transcription needs checking, or that runtime register state was corrupted after the decoded setup. It is not enough evidence to identify a specific source-level null pointer or safely patch the renderer. The next Ghidra pass therefore also decompiles the direct caller `FUN_003edfc0` to trace the two arguments passed into `FUN_003034b8`; the exact APK/Core build ID and the device tombstone must still be matched before changing renderer code.

The other requested offsets do not resolve this mismatch by themselves: `0x24f110` is in `FUN_0024eff8`, where `x20` is copied from the second argument; SP game PC `0x319374` is in `FUN_003190f8` and uses `x20=x0` plus stack-local `x19); `0x319dac` is a branch-and-link site; and `0x23b560` falls inside `.eh_frame_hdr`, not decoded executable code. Keep these observations separate from the Android display-settings correction and from the successful #391 native build.


## Ghidra #4 — exact renderer x20 register flow

The new diagnostics-only Ghidra pass succeeded against the exact OAgin 0.5.116 release APK (APK SHA-256 checked before analysis; exact renderer and SP game ELF files extracted). In FUN_003034b8 the final x20 assignment before the 0x00304788 fault is adrp x20, 0x3835000 / add x20, x20, #0xbf3 at 0x003043fc–0x00304400, followed by sub x19, x20, #3 at 0x00304408. The faulting instruction is ldr w8, [x19, #0x428]. The direct caller is FUN_003edfc0 at 0x003ee3f4; its call site passes x20 in x0 and a stack-local block in x1.

The sequential x19 base derived from the static address (0x38350bf0) does not agree with the tombstone's x19=0x30. There are no calls between the shown x19 assignment and the faulting load in the analyzed linear instruction range. This is now treated as an unresolved tombstone/binary/control-flow mismatch, not proof of a null object pointer or a proven renderer bug in the current Core. Do not patch the GLES renderer or change MSAA/quality presets based solely on the 0x30 register snapshot. Ghidra #5 will inspect xrefs and symbols for the target static addresses, the direct caller expression, and branches entering the fault block. The published Quake 4 Core #391 remains unchanged.


## Ghidra caller-decompilation formatting correction — 2026-12-28

The new Ghidra caller-analysis pass exposed a Java string-escaping error in `printCallerExpression`: the decompiled C text was split with a regex for literal backslash sequences rather than actual CR/LF line endings. The source now uses Java regex `"\\r?\\n"`, so each decompiled C line is searched separately and the call expression with its surrounding context can be printed accurately. A repository unit test checks the Java source spelling, the direct-caller invocation, and the crash-region/static-address analysis hooks. This is diagnostic tooling only; it does not modify any Quake 4 binary or renderer source. Ghidra run #5 was already running the previous script revision; run #7 will validate this correction after the runner queue clears.


## Ghidra #5 — direct caller argument source, not a proven null dereference — 2026-12-28

Ghidra run #5 completed successfully against the exact OAgin 0.5.116 APK and the matching extracted renderer/SP ELF files. It located the direct caller at renderer offset `0x003ee3f4`: `bl 0x003034b8`. Immediately before that call the caller moves `x20` to `x0` and sets `x1=sp+0x410`, matching the decompiler's `FUN_003034b8(puVar17, &local_afd0)` expression.

The caller is stripped function `FUN_003edfc0(ulong *param_1)`. In its active initialization path, the first argument `puVar17` is assigned by one of two branches:

- `puVar17 = (undefined *)FUN_003d4d84();` when `((local_b380 & 1) == 0) && ((FUN_003d4dbc() & 1) != 0)`.
- Otherwise `puVar17 = &DAT_0435c798;` and `FUN_003d5034(param_1, &DAT_0435c798)` is called before the renderer handoff.

Before the failing renderer function, the caller passes this same `puVar17` through `FUN_003d54e8`, `FUN_00342194`, `FUN_003d2b98`, and several optional backend callbacks. The second argument is a large stack-local render-state/configuration block initialized and populated in `local_afd0`.

This narrows the next investigation to the two producers/initializers `FUN_003d4d84` and `FUN_003d5034`, plus the lifecycle/consumer `FUN_003d54e8`. It does **not** establish that `puVar17` is NULL or that it caused the `0x304788` fault. The faulting function separately writes `x19` from the static address `0x03835bf0`; that remains inconsistent with the tombstone's reported `x19=0x30`. The current evidence therefore still points to a binary/PC/register-state discrepancy or an untraced control-flow path, not a proven source-level null-pointer bug.

The next Ghidra pass should decompile `FUN_003d4d84`, `FUN_003d5034`, `FUN_003d54e8` and `FUN_003d2b98`, inspect xrefs to `DAT_0435c798`, and trace whether either producer can return a low/tag value such as `0x30`. Do not patch `librenderer-gles` based on the `puVar17` handoff until that path and the tombstone/build identity are reconciled.


## Ghidra #8 target expansion — renderer object producers and CFG edges — 2026-12-28

The Ghidra #5 caller decompilation identifies the first argument to FUN_003034b8 as `puVar17`. FUN_003edfc0 selects this value from either the return of FUN_003d4d84 or the global DAT_0435c798; FUN_003d5034 initializes the global branch, and FUN_003d54e8/FUN_003d2b98 consume the selected object before the failing renderer call. The next diagnostic pass now decompiles all five of these functions, includes FUN_003d4dbc (the selection predicate), and prints xrefs/data details for DAT_0435c798.

The previous control-flow report only examined branch destinations in the 128 bytes immediately preceding 0x304788. That could miss a branch target or fall-through from an alternate block. It now scans the entire containing function for control-flow edges whose target or fall-through is within +/- 4 KiB of the fault PC. This captures the nearby conditional branch at 0x3043f8 and any backward/forward edges into the fault region. The caller decompilation now splits on actual Java CR/LF boundaries (fixed in commit b83d9fb), and the dedicated unit test guards the literal regex spelling and the expanded analysis targets.

This pass remains diagnostic-only against the exact OAgin 0.5.116 ELF; no native renderer source or Core is modified. A non-null global pointer and a NULL or tagged `puVar17` would be distinct candidate problems, and no fix should be applied until the producers, consumer, and original tombstone/build identity are reconciled.


## Ghidra #7 execution gate correction — 2026-12-28

The corrected decompiled-caller line split in commit b83d9fb was valid, but Ghidra run #7 still did not execute the Java post-script: the runtime decompiler instance was local to run() while printReferences used it without a parameter. AnalyzeHeadless completed import/analysis and the workflow incorrectly returned success despite the script compilation error. This was discovered by inspecting the job log after the completion marker. The decompiler is now passed explicitly into printReferences, and the workflow fails if the Java script emits a compile/load error or omits its completion marker. The renderer pass must also emit the x20 global-address, crash-region CFG and direct-caller decompilation sections. The #7 xref/CFG output is therefore invalid/incomplete; a new Ghidra run will be needed to obtain those diagnostics. The exact OAgin 0.5.116 APK and ELF hashes remain the same; no native engine was built.
