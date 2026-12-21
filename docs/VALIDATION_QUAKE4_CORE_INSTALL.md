# Quake 4 Core installation — validation record

Date: 2026-12-21  
Affected app component: `EngineCoreInstaller.ElfDependencies`  
Quake 4 Core: `oagin-engine-quake4-50600816569`  
App version: OAgin 0.5.89 / versionCode 97

## Device failure

The supplied screenshot shows Quake 4 Core build `50600816569` failing in the CORES tab with:

```text
Install failed: Invalid DT_NEEDED string offset.
```

The supplied `oagin.log` records the same failure as:

```text
ENGINE_CORE_INSTALL_FAILED engineId=quake4
message=Invalid DT_NEEDED string offset.
```

The failure occurs in the transactional Core installer while it builds the dependency order for the extracted native libraries. It occurs before the Core is activated and before the Quake 4 Activity or renderer is started.

## Root cause

`app/src/main/java/com/oagin/app/cores/EngineCoreInstaller.java` contains an ELF64 `DT_NEEDED` reader. The old implementation read `DT_STRTAB` and its file-backed `PT_LOAD` location, but it did not read the ELF dynamic tag `DT_STRSZ`. Instead it rejected any `DT_NEEDED` name offset larger than an arbitrary 1 MiB:

```java
if (offset < 0 || offset > 1024 * 1024)
    throw new IOException("Invalid DT_NEEDED string offset.");
```

A `DT_NEEDED` value is an offset into the dynamic string table. Its valid upper bound is the actual `DT_STRSZ`, not a global fixed limit. A valid library can therefore have a dependency name located after the 1 MiB boundary. The screenshot/log alone cannot distinguish that valid case from malformed ELF data, so the parser fix must retain the real table and file bounds instead of simply removing the check.

The Quake 4 native bundle itself was independently built and verified in workflow [#49219816681](https://github.com/Lacee5210/OAgin/actions/runs/49219816681). Its native verifier reported the exact seven-library ARM64 inventory, ELF64/AArch64, SONAMEs, dependency closure, SDL entry point and 16 KB `PT_LOAD` alignment as passing. The published Core [oagin-engine-quake4-50600816569](https://github.com/Lacee5210/OAgin/releases/tag/oagin-engine-quake4-50600816569) is a packaging-only replacement that reuses those verified native libraries. No evidence from the installation failure requires a Quake 4 native rebuild.

## Source correction

The installer parser now reads `DT_STRSZ` (dynamic tag 10) and validates:

1. The ELF64 program-header table is complete and lies inside the file.
2. When `PT_DYNAMIC` is present, it lies inside the file, has complete 16-byte entries and ends with `DT_NULL`. A dependency-free ELF with no `PT_DYNAMIC` retains the installer's previous empty-dependency behavior.
3. Both `DT_STRTAB` and `DT_STRSZ` are present when `DT_NEEDED` entries exist.
4. The entire dynamic string table fits inside one file-backed `PT_LOAD` segment and inside the native file.
5. Every `DT_NEEDED` offset satisfies `0 <= offset < DT_STRSZ`.
6. The referenced dependency name terminates within the string table and within the 256-byte filename limit; empty names and names containing a slash remain rejected.

This removes only the incorrect 1 MiB ceiling. It does not weaken the existing ARM64 ELF, dependency-order, checksum, archive traversal, manifest or 16 KB validation.

## Regression tests

The JVM test `app/src/test/java/com/oagin/app/cores/EngineCoreInstallerElfDependenciesTest.java` creates minimal ELF64 fixtures and checks:

- A valid dependency string whose offset is greater than 1 MiB is accepted.
- An offset exactly at the end of `DT_STRSZ` is rejected.
- A dependency name without a NUL terminator inside `DT_STRSZ` is rejected.

The Python regression `test_core_elf_dependency_offsets_are_bounded_by_dt_strsz` checks that the implementation uses `DT_STRSZ`, retains the PT_LOAD/file bounds and does not reintroduce the arbitrary 1 MiB ceiling.

## Build isolation and acceptance

This is an APK-owned Java parser correction. Quake 4, FTEQW and all other native engine artifacts are reused unchanged. The package-only build must run the full Python suite, `:app:testDebugUnitTest`, restore the twelve verified engine artifacts, verify the thirteen-engine ARM64 matrix, assemble OAgin 0.5.89, verify native hashes/dependencies and pass 16 KB APK ZIP alignment.

CI success is not a physical-device installation result. After installing OAgin 0.5.89, download Quake 4 from CORES and confirm that the Core reaches the installed/active state. Then run the existing Quake 4 runtime preflight. Record the device log before marking the Core installation smoke test as passed.
