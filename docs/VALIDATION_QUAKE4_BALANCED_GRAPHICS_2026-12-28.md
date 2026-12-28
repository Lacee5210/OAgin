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


## Ghidra #3 x19 data-flow result and Quake 4 build #366 — 2026-12-28

The successful exact-APK Ghidra run #3 expanded the renderer function analysis beyond the first 220 decompiler lines. In stripped renderer function `FUN_003034b8`, the last instruction before the fault that writes x19 is:

```asm
00304408: sub x19, x20, #0x3
...
00304788: ldr w8, [x19, #0x428]
```

The tombstone records x19=0x30 at the fault PC. Subject to the normal callee-saved x19 preservation shown by the intervening instruction stream, this implies x20 held 0x33 when the tagged-pointer adjustment ran. The dereference at x19+0x428 therefore uses a near-null tagged object base. The producer/source of x20 is still unresolved; no null-pointer guard has been added from this inference alone. The next reverse-engineering pass must trace x20 backward through its last write and the incoming render-list/entity selection path.

The same successful run #3 imported and analyzed the exact renderer and SP-game ELF files from the SHA-256-verified 0.5.116 APK and removed its 420 MB temporary Ghidra workspace successfully.

Quake 4-only build #366 applied the v2 backend patch and passed the earlier source/Python/host/NDK gates, but its C++ strict-window harness failed at the newly added assertion that all three mock SDL flags must be false after the saved-maximized request. This assertion assumed an absolute mock/driver baseline instead of checking that Android-owned state is unchanged. The v3 test now captures a baseline snapshot before each stale hidden/maximized request and compares the returned state/dimensions against that baseline. This is a test invariant correction; the Android backend policy is unchanged from v2.

The v3 change is commit `cab6e0cd8cd2a45005a45a8480935574904c9fa7`, matrix revision 162, with only `engine=quake4` selected. Build #367 is queued. Core #364 remains the active fallback; no new APK or native Core has been published by #366.
