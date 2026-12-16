# SDL native library and Java/JNI namespace isolation

## Problem

GZDoom, Xash3D and OpenJK are separate SDL Android ports. If their shared objects are all packaged as `libSDL2.so`, Android's APK namespace contains only one file at that ABI path. `pickFirst` would make the selected binary dependent on packaging order and can bind an engine to the wrong SDL/JNI bridge. The Java SDL host classes can also collide if two modules both compile `org.libsdl.app.*`.

## OAgin names

| Engine | ELF filename and `DT_SONAME` | Java load token | Java package |
|---|---|---|---|
| GZDoom | `libGZDM.so` | `GZDM` | `com.oagin.gzdoom.sdl` |
| Xash3D | `libXSH2.so` | `XSH2` | `org.libsdl.app` |
| OpenJK | `libOJK2.so` | `OJK2` | `com.oagin.openjk.sdl` |

All three ELF aliases are exactly the same byte length as `libSDL2.so`. That permits an in-place rewrite of ELF dynamic string-table values without shifting subsequent ELF data.

## ELF rewrite

`tools/namespace_sdl_elf.py` verifies each input as ELF64, little-endian AArch64 `ET_DYN`, locates its `PT_DYNAMIC` and `DT_STRTAB`/`DT_STRSZ`, and rewrites the SDL object's `DT_SONAME` plus all `DT_NEEDED` strings referencing the SDL library. It refuses malformed headers, unsupported architectures, unexpected library counts, offsets outside the string table, old references after patching, or alias-length changes. The output SDL filename is renamed to match the SONAME. It has a `--check-only` path for already normalized runtime trees.

## Java/JNI rewrite

The GZDoom importer calls `tools/relocate_sdl_java_package.py`. It relocates `org.libsdl.app` and app-prefixed subpackages (such as `org.libsdl.app2012`) to `com.oagin.gzdoom.sdl` / `com.oagin.gzdoom.sdl2012`, updates Java/Kotlin package and import declarations, rewrites JNI exported symbol prefixes (`Java_org_libsdl_app_*`) and native class-path strings (`org/libsdl/app/...`) in C/C++ sources, and rewrites both SDL2_OpenTouch `SDL_JAVA_PREFIX` branches while preserving suffixes such as `2012`. The post-relocation audit rejects stale dotted, slashed, JNI-symbol and underscore-macro spellings. Xash3D deliberately retains upstream `org.libsdl.app`. OpenJK uses `com.oagin.openjk.sdl`; its bootstrap must relocate both the core SDL JNI registration in SDL_android.c and hidapi callback exports in hid.cpp so SDLActivity and HIDDeviceManager resolve consistently.

## Build integration and gates

- Before invoking upstream `build_native.sh`, `scripts/build_gzdoom_native.sh` temporarily replaces the upstream JNI build input with the exact relocated tree from `gzdoom-runtime/src/main/jni`. It preserves the NDK r27 16 KB `Application.mk` patch and restores the original third-party checkout on exit. This keeps compiled `FindClass` strings, JNI registration and exported symbols aligned with the packaged Java namespace.
- The native verifier rejects stale upstream dotted/slashed SDL class names in the final ARM64 libraries; a Java-only source relocation is not sufficient.
- `scripts/build_gzdoom_native.sh` normalizes the complete GZDoom ARM64 library directory to `libGZDM.so` before the ELF/dependency verifier runs.
- `scripts/build_xash3d_upstream_android.sh` normalizes extracted Xash3D ARM64 libraries to `libXSH2.so` before verification.
- OpenJK's supplied native bundle was normalized to `libOJK2.so`; both OpenJK SP engine libraries now declare `DT_NEEDED` on `libOJK2.so`.
- Each Android Activity's `System.loadLibrary` string matches its alias.
- `scripts/verify_arm64_runtime_matrix.py` checks manifest SONAME, Java loader and Java package declarations; rejects stale `libSDL2.so` dependency strings, unresolved non-system dependencies, duplicated actual library basenames and duplicate declared package/SONAME values.
- No Gradle `pickFirst` rule is used. The strict all-engine build gate still requires native binaries and provenance for all four engines.

## Current limitations

GZDoom's native compiler input and packaged Java/JNI sources now share the same relocated namespace. Both conditional `SDL_JAVA_PREFIX` variants (`app` and `app2012`) are rewritten and tested, and the native verifier independently checks the built libraries before publication. Xash3D and OpenJK retain their separate namespace procedures. FTEQW has no SDL2 alias. Device-side gameplay still requires a physical ARM64 launch test.
