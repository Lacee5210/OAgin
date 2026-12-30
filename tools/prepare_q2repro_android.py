#!/usr/bin/env python3
"""Apply the reviewed, deterministic Android host patch to the pinned Q2REPRO tree."""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

UPSTREAM_COMMIT = "d9b759715e798cdba37200998607152480231850"
RERELEASE_GAME_COMMIT = "e4e233a5f38bd0a7c2c143916723386051241091"
Q2PROTO_COMMIT = "17cdce41baa1032dee9e79cfe2f110a90f7b13e8"
SDL3_VERSION = "3.4.14"
SDL3_SHA256 = "30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb"


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def git(source: pathlib.Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(source), *args],
        check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode:
        fail(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def read(path: pathlib.Path) -> str:
    if not path.is_file():
        fail(f"required upstream source file is missing: {path}")
    return path.read_text(encoding="utf-8")


def replace_once(path: pathlib.Path, original: str, replacement: str, label: str) -> None:
    text = read(path)
    if replacement in text:
        return
    count = text.count(original)
    if count != 1:
        fail(f"source drift in {path}: expected one {label} anchor, found {count}")
    path.write_text(text.replace(original, replacement, 1), encoding="utf-8")


def verify_pinned_submodules(source: pathlib.Path) -> None:
    actual = {
        "subprojects/rerelease-game": git(source, "rev-parse", "HEAD:subprojects/rerelease-game"),
        "q2proto": git(source, "rev-parse", "HEAD:q2proto"),
    }
    expected = {
        "subprojects/rerelease-game": RERELEASE_GAME_COMMIT,
        "q2proto": Q2PROTO_COMMIT,
    }
    if actual != expected:
        fail(f"upstream submodule pins changed: expected {expected}, found {actual}")
    status = git(source, "submodule", "status", "--recursive")
    if status.startswith("-") or any(line.startswith(("-", "+", "U")) for line in status.splitlines()):
        fail("one or more pinned Q2REPRO submodules are uninitialized or at the wrong commit")


def patch_android_dirent_compat(source: pathlib.Path) -> None:
    """Provide glibc's DTTOIF mapping when building against Android bionic."""
    path = source / "src/unix/system.c"
    marker = "#include <errno.h>\n"
    compatibility = """#if defined(__ANDROID__) && !defined(DTTOIF)
 /*
  * Android bionic defines the DT_* directory-entry types but omits glibc's
  * DTTOIF helper. Preserve the d_type fast path with the POSIX mode mapping.
  */
 #define DTTOIF(type) \\
     ((type) == DT_REG ? S_IFREG : \\
      (type) == DT_DIR ? S_IFDIR : \\
      (type) == DT_LNK ? S_IFLNK : \\
      (type) == DT_FIFO ? S_IFIFO : \\
      (type) == DT_SOCK ? S_IFSOCK : \\
      (type) == DT_CHR ? S_IFCHR : \\
      (type) == DT_BLK ? S_IFBLK : 0)
#endif

"""
    text = read(path)
    if compatibility.strip() in text:
        return
    if text.count(marker) != 1:
        fail(f"source drift in {path}: expected one errno.h include for Android DTTOIF compatibility")
    path.write_text(text.replace(marker, marker + compatibility, 1), encoding="utf-8")


def patch_android_mvd_client_config_default(source: pathlib.Path) -> None:
    """Emit USE_MVD_CLIENT as 0 when the Android build disables MVD."""
    path = source / "meson.build"
    original = "if get_option('mvd-client')\n  common_src += [\n    'src/server/mvd/client.c',\n    'src/server/mvd/game.c',\n    'src/server/mvd/parse.c'\n  ]\n  config.set10('USE_MVD_CLIENT', true)\nendif"
    replacement = "# Keep this feature flag explicit: entities.c also evaluates USE_MVD_CLIENT\n# in a regular C expression, not only in preprocessor conditionals.\nconfig.set10('USE_MVD_CLIENT', get_option('mvd-client'))\n\nif get_option('mvd-client')\n  common_src += [\n    'src/server/mvd/client.c',\n    'src/server/mvd/game.c',\n    'src/server/mvd/parse.c'\n  ]\nendif"
    text = read(path)
    if replacement in text:
        return
    if text.count(original) != 1:
        fail(f"source drift in {path}: expected one MVD client option block")
    path.write_text(text.replace(original, replacement, 1), encoding="utf-8")

def patch_system_entrypoint(source: pathlib.Path) -> None:
    path = source / "src/unix/system.c"
    replace_once(
        path,
        "int main(int argc, char **argv)\n{\n",
        "#if defined(__ANDROID__)\n"
        "q_exported int SDL_main(int argc, char **argv);\n"
        "q_exported int SDL_main(int argc, char **argv)\n"
        "#else\n"
        "int main(int argc, char **argv)\n"
        "#endif\n"
        "{\n",
        "Android SDL_main entry point",
    )


def patch_game_library_override(source: pathlib.Path) -> None:
    path = source / "src/common/gamedll.c"
    old = """void *GameDll_Load(void)
{
    void *gamelib = NULL;

    // for debugging or `proxy' mods
"""
    new = """void *GameDll_Load(void)
{
    void *gamelib = NULL;

#if defined(__ANDROID__)
    /*
     * OAgin loads only the hash-verified rerelease game module from its active
     * Core. Do not silently fall back to another game DLL when this path is set.
     */
    const char *oagin_game_library = getenv("OAGIN_Q2REPRO_GAME_LIBRARY");
    if (oagin_game_library && *oagin_game_library) {
        if (oagin_game_library[0] != '/') {
            Com_EPrintf("OAgin game library path must be absolute\\n");
            return NULL;
        }
        return LoadGameLibraryFrom(oagin_game_library);
    }
#endif

    // for debugging or mods
"""
    replace_once(path, old, new, "verified game library override")


def patch_android_gles(source: pathlib.Path) -> None:
    path = source / "src/unix/video/sdl.c"
    old = """    if (cfg.profile) {
        if (cfg.profile == QGL_PROFILE_ES)
            SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
        else
            SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_CORE);
        SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, cfg.major_ver);
        SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, cfg.minor_ver);
    }
"""
    new = """#if defined(__ANDROID__)
    /* Q2REPRO's QGL loader supports ES 3.0; ES 1.1 cannot run the shader path. */
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
#else
    if (cfg.profile) {
        if (cfg.profile == QGL_PROFILE_ES)
            SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
        else
            SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_CORE);
        SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, cfg.major_ver);
        SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, cfg.minor_ver);
    }
#endif
"""
    replace_once(path, old, new, "Android OpenGL ES 3.0 context")


def patch_android_sdl_dependency(source: pathlib.Path) -> None:
    path = source / "meson.build"
    old = """sdl3 = dependency('sdl3', required: get_option('sdl3'))
"""
    new = """if host_machine.system() == 'android'
  # The WrapDB Meson port for SDL3 3.4.14 has no Android subsystem backend.
  # Build upstream SDL3 with its official Android-aware CMake project instead.
  sdl3 = dependency('sdl3', method: 'pkg-config', required: true)
else
  sdl3 = dependency('sdl3', required: get_option('sdl3'))
endif
"""
    replace_once(path, old, new, "Android SDL3 pkg-config dependency")


def patch_android_shared_target(source: pathlib.Path) -> None:
    path = source / "meson.build"
    old = """executable('q2repro', common_src, client_src, refresh_src,
  dependencies:          common_deps + client_deps,
  include_directories:   ['inc', 'q2proto/inc'],
  gnu_symbol_visibility: 'hidden',
  win_subsystem:         'windows,6.0',
  link_args:             exe_link_args,
  c_args:                ['-DUSE_CLIENT=1', '-DUSE_REF=1', engine_args],
  install:               true,
  install_dir:           bindir,
)
"""
    android = """if host_machine.system() == 'android'
  shared_library('q2repro', common_src, client_src, refresh_src,
    dependencies:          common_deps + client_deps,
    include_directories:   ['inc', 'q2proto/inc'],
    gnu_symbol_visibility: 'hidden',
    link_args:             exe_link_args + ['-Wl,-z,max-page-size=16384', '-Wl,-z,common-page-size=16384'],
    c_args:                ['-DUSE_CLIENT=1', '-DUSE_REF=1', '-DSDL_MAIN_HANDLED=1', engine_args],
    install:               true,
    install_dir:           bindir,
  )
else
""" + old + """endif
"""
    replace_once(path, old, android, "Android shared client target")

    old_profile = """if host_machine.system() == 'darwin'
  config.set_quoted('DEFGLPROFILE', 'gl3.2')
elif get_option('opengl-es1')
  config.set_quoted('DEFGLPROFILE', 'es1')
else
  config.set_quoted('DEFGLPROFILE', '')
endif
"""
    new_profile = """if host_machine.system() == 'android'
  config.set_quoted('DEFGLPROFILE', 'es3.0')
elif host_machine.system() == 'darwin'
  config.set_quoted('DEFGLPROFILE', 'gl3.2')
elif get_option('opengl-es1')
  config.set_quoted('DEFGLPROFILE', 'es1')
else
  config.set_quoted('DEFGLPROFILE', '')
endif
"""
    replace_once(path, old_profile, new_profile, "Android default GLES3 profile")


def verify_java_bridge_sources(java_root: pathlib.Path, java_destination: pathlib.Path) -> None:
    if not java_destination.is_dir():
        fail(f"vendored Q2REPRO SDL3 Java bridge is missing: {java_destination}")
    source_files = {
        path.relative_to(java_root).as_posix(): path.read_bytes()
        for path in java_root.rglob("*.java") if path.is_file()
    }
    destination_files = {
        path.relative_to(java_destination).as_posix(): path.read_bytes()
        for path in java_destination.rglob("*.java") if path.is_file()
    }
    missing = sorted(set(source_files) - set(destination_files))
    extra = sorted(set(destination_files) - set(source_files))
    changed = sorted(
        name for name in set(source_files) & set(destination_files)
        if source_files[name] != destination_files[name]
    )
    if missing or extra or changed:
        fail(
            "vendored SDL3 Java bridge does not match the pinned 3.4.14 source "
            f"(missing={missing[:8]}, extra={extra[:8]}, changed={changed[:8]})"
        )


def patch_android_sdl_touch_hud(
    java_root: pathlib.Path, java_destination: pathlib.Path
) -> None:
    """Patch both SDL3 bridge copies to synchronize the FPS HUD with mouse mode."""
    patch_script = pathlib.Path(__file__).with_name("patch_sdl_android_activity.py").resolve()
    if not patch_script.is_file():
        fail(f"OAgin SDL touch-HUD patcher is missing: {patch_script}")
    activities = (
        java_root.resolve() / "SDLActivity.java",
        java_destination.resolve() / "SDLActivity.java",
    )
    for activity in activities:
        result = subprocess.run(
            [sys.executable, str(patch_script), "--activity", str(activity)],
            check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        if result.returncode:
            fail(
                f"SDL3 touch-HUD integration failed for {activity}: "
                f"{result.stdout.strip()} {result.stderr.strip()}"
            )
    verify_java_bridge_sources(java_root.resolve(), java_destination.resolve())


def _exclude_meson_target_for_android(
    path: pathlib.Path, marker: str, label: str
) -> None:
    """Wrap one desktop-only Meson target so it is not declared for Android."""
    text = read(path)
    count = text.count(marker)
    if count != 1:
        fail(f"source drift in {path}: expected one {label} target, found {count}")
    start = text.index(marker)
    prior_lines = text[:start].splitlines()
    condition = "if host_machine.system() != 'android'"
    if prior_lines and prior_lines[-1].strip() == condition:
        return

    close = text.find("\n)", start)
    if close < 0:
        fail(f"source drift in {path}: could not find the end of {label} target")
    end = close + 2
    block = text[start:end]
    cleaned_lines = []
    for line in block.splitlines():
        if line.strip().startswith("build_by_default:"):
            if "false" not in line:
                fail(f"unexpected build_by_default setting in {label} target")
            continue
        cleaned_lines.append(line)
    block = "\n".join(cleaned_lines)
    wrapped = condition + "\n" + block + "\nendif"
    path.write_text(text[:start] + wrapped + text[end:], encoding="utf-8")


def patch_android_default_targets(source: pathlib.Path) -> None:
    path = source / "meson.build"
    _exclude_meson_target_for_android(
        path, "executable('q2reproded', common_src, server_src,", "Q2REPRO dedicated server"
    )
    _exclude_meson_target_for_android(
        path, "shared_library('game' + cpu, game_src,", "classic game module"
    )


def relocate_sdl_jni_namespace(
    sdl_source: pathlib.Path, java_destination: pathlib.Path | None = None
) -> int:
    java_root = sdl_source / "android-project/app/src/main/java/org/libsdl/app"
    if not java_root.is_dir() or not (java_root / "SDLActivity.java").is_file():
        fail(f"pinned SDL3 {SDL3_VERSION} Android Java source tree is missing")
    native_extensions = {".c", ".h", ".cc", ".cpp", ".cxx", ".m", ".mm"}
    changed = 0
    references = 0
    already_relocated = 0
    for path in sorted(sdl_source.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in native_extensions:
            continue
        try:
            original = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        updated = original.replace("org_libsdl_app", "com_oagin_q2repro_sdl")
        updated = updated.replace("org/libsdl/app", "com/oagin/q2repro/sdl")
        updated = updated.replace("org.libsdl.app", "com.oagin.q2repro.sdl")
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed += 1
        references += original.count("org_libsdl_app") + original.count("org/libsdl/app") + original.count("org.libsdl.app")
        already_relocated += (original.count("com_oagin_q2repro_sdl")
                              + original.count("com/oagin/q2repro/sdl")
                              + original.count("com.oagin.q2repro.sdl"))
    if references == 0 and already_relocated == 0:
        fail("SDL3 Android JNI bindings contain neither the upstream nor Q2REPRO namespace.")
    for path in sdl_source.rglob("*"):
        if path.is_file() and path.suffix.lower() in native_extensions:
            try:
                value = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "org_libsdl_app" in value or "org/libsdl/app" in value or "org.libsdl.app" in value:
                fail(f"stale SDL JNI package reference remains in {path}")
    java_files = sorted(java_root.rglob("*.java"))
    if not java_files:
        fail("SDL3 Android Java sources are missing.")
    java_changed = 0
    for java_file in java_files:
        java_text = java_file.read_text(encoding="utf-8")
        updated = java_text.replace("org.libsdl.app", "com.oagin.q2repro.sdl")
        updated = updated.replace("org/libsdl/app", "com/oagin/q2repro/sdl")
        if updated != java_text:
            java_file.write_text(updated, encoding="utf-8")
            java_changed += 1
        if "org.libsdl.app" in updated or "com.oagin.q2repro.sdl" not in updated:
            fail(f"SDL3 Java package relocation is incomplete: {java_file}")
    activity = java_root / "SDLActivity.java"
    if "package com.oagin.q2repro.sdl;" not in activity.read_text(encoding="utf-8"):
        fail("SDL3 Android Activity package was not relocated to the Q2REPRO namespace.")
    if java_destination is not None:
        verify_java_bridge_sources(java_root, java_destination.resolve())
    return changed + java_changed


def patch_wheel_missing_assets(source: pathlib.Path) -> None:
    """Keep the circular wheel visible even when optional rerelease artwork is absent."""
    path = source / "src/client/wheel.c"
    replace_once(
        path,
        """    scr.carousel_selected = R_RegisterPic("carousel/selected");
    scr.wheel_circle = R_RegisterPic("/gfx/weaponwheel.png");
    R_GetPicSize(&scr.wheel_size, &scr.wheel_size, scr.wheel_circle);
    scr.wheel_button = R_RegisterPic("/gfx/wheelbutton.png");
    R_GetPicSize(&scr.wheel_button_size, &scr.wheel_button_size, scr.wheel_button);
""",
        """    scr.carousel_selected = R_RegisterPic("carousel/selected");
    scr.wheel_circle = R_RegisterPic("/gfx/weaponwheel.png");
    if (scr.wheel_circle) {
        R_GetPicSize(&scr.wheel_size, &scr.wheel_size, scr.wheel_circle);
        if (scr.wheel_size <= 74) {
            Com_WPrintf("Q2REPRO: missing or invalid gfx/weaponwheel.png (R_NOTEXTURE); using procedural circle\\n");
            scr.wheel_circle = 0;
            scr.wheel_size = 512;
        }
    } else {
        Com_WPrintf("Q2REPRO: missing gfx/weaponwheel.png; drawing weapon icons without wheel background\\n");
        scr.wheel_size = 512;
    }

    scr.wheel_button = R_RegisterPic("/gfx/wheelbutton.png");
    if (scr.wheel_button) {
        R_GetPicSize(&scr.wheel_button_size, &scr.wheel_button_size, scr.wheel_button);
        if (scr.wheel_button_size <= 32) {
            Com_WPrintf("Q2REPRO: missing or invalid gfx/wheelbutton.png (R_NOTEXTURE); using procedural pointer\\n");
            scr.wheel_button = 0;
            scr.wheel_button_size = 24;
        }
    } else {
        Com_WPrintf("Q2REPRO: missing gfx/wheelbutton.png; using procedural pointer\\n");
        scr.wheel_button_size = 24;
    }
""",
        "weapon-wheel precache asset checks",
    )
    replace_once(
        path,
        """    const int wheel_content_size = scr.wheel_size - wheel_padding;
    int real_hud_height = scr.hud_height / scr.hud_scale;
    int wheel_draw_size;
""",
        """    const int safe_wheel_size = scr.wheel_size > wheel_padding ? scr.wheel_size : 512;
    const int wheel_content_size = safe_wheel_size - wheel_padding;
    int real_hud_height = scr.hud_height / scr.hud_scale;
    int wheel_draw_size;
""",
        "non-negative wheel geometry input",
    )
    replace_once(
        path,
        """        wheel_draw_size = scr.wheel_size / wheel_size_div;
""",
        """        wheel_draw_size = safe_wheel_size / wheel_size_div;
""",
        "safe wheel-size division",
    )
    replace_once(
        path,
        """        wheel_draw_size = scr.wheel_size * wheel_size_mul;
""",
        """        wheel_draw_size = safe_wheel_size * wheel_size_mul;
""",
        "safe wheel-size multiplication",
    )
    wheel_text = path.read_text(encoding="utf-8")
    if "static void draw_wheel_fallback_circle(" not in wheel_text:
        replace_once(
            path,
            """void CL_Wheel_Draw(void)
{
""",
            """static void draw_wheel_fallback_disc(int cx, int cy, int radius, color_t color)
{
    const int step = 8;
    const int radius2 = radius * radius;
    for (int y = -radius; y <= radius; y += step) {
        int sample = y + step / 2;
        if (sample > radius) sample = radius;
        int remaining = radius2 - sample * sample;
        if (remaining < 0) remaining = 0;
        int half = (int)sqrtf((float)remaining);
        int height = step;
        if (y + height > radius + 1) height = radius + 1 - y;
        if (height > 0 && half > 0)
            R_DrawFill32(cx - half, cy + y, half * 2, height, color);
    }
}

static void draw_wheel_fallback_circle(int cx, int cy, int size, float alpha)
{
    int radius = size / 2;
    if (radius < 32) return;
    draw_wheel_fallback_disc(cx, cy, radius,
        COLOR_SETA_F(COLOR_RGB(190, 202, 218), alpha * 0.72f));
    draw_wheel_fallback_disc(cx, cy, radius * 96 / 100,
        COLOR_SETA_F(COLOR_RGB(26, 35, 48), alpha * 0.90f));
    draw_wheel_fallback_disc(cx, cy, radius * 70 / 100,
        COLOR_SETA_F(COLOR_RGB(8, 13, 21), alpha * 0.80f));
}

void CL_Wheel_Draw(void)
{
""",
            "procedural circular inventory fallback",
        )

    replace_once(
        path,
        """    R_DrawStretchPic(center_x - (wheel_draw_size / 2), center_y - (wheel_draw_size / 2), wheel_draw_size, wheel_draw_size, base_color, scr.wheel_circle);
""",
        """    if (scr.wheel_circle) {
        R_DrawStretchPic(center_x - (wheel_draw_size / 2), center_y - (wheel_draw_size / 2),
                         wheel_draw_size, wheel_draw_size, base_color, scr.wheel_circle);
    } else {
        draw_wheel_fallback_circle(center_x, center_y, wheel_draw_size, wheel_alpha);
    }
""",
        "guarded wheel background draw",
    )
    replace_once(
        path,
        """    R_SetScale(1);
    int wheel_button_draw_size = (int)(scr.wheel_button_size / scr.hud_scale);
    R_DrawStretchPic((int)((center_x / scr.hud_scale) + cl.wheel.position[0] - (wheel_button_draw_size / 2)),
                     (int)((center_y / scr.hud_scale) + cl.wheel.position[1] - (wheel_button_draw_size / 2)),
                     wheel_button_draw_size,
                     wheel_button_draw_size,
                     COLOR_SETA_F(COLOR_WHITE, wheel_alpha * 0.5f), scr.wheel_button);
""",
        """    R_SetScale(1);
    if (scr.wheel_button) {
        int wheel_button_draw_size = (int)(scr.wheel_button_size / scr.hud_scale);
        R_DrawStretchPic((int)((center_x / scr.hud_scale) + cl.wheel.position[0] - (wheel_button_draw_size / 2)),
                         (int)((center_y / scr.hud_scale) + cl.wheel.position[1] - (wheel_button_draw_size / 2)),
                         wheel_button_draw_size, wheel_button_draw_size,
                         COLOR_SETA_F(COLOR_WHITE, wheel_alpha * 0.5f), scr.wheel_button);
    } else {
        int pointer_x = (int)((center_x / scr.hud_scale) + cl.wheel.position[0]);
        int pointer_y = (int)((center_y / scr.hud_scale) + cl.wheel.position[1]);
        color_t color = COLOR_SETA_F(COLOR_WHITE, wheel_alpha * 0.85f);
        R_DrawFill32(pointer_x - 2, pointer_y - 12, 4, 24, color);
        R_DrawFill32(pointer_x - 12, pointer_y - 2, 24, 4, color);
    }
""",
        "guarded wheel-button draw",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=pathlib.Path, required=True)
    parser.add_argument("--sdl-source-dir", type=pathlib.Path, required=True)
    parser.add_argument("--java-destination", type=pathlib.Path, required=True)
    args = parser.parse_args()
    source = args.source_dir.resolve()
    sdl_source = args.sdl_source_dir.resolve()

    actual_commit = git(source, "rev-parse", "HEAD")
    if actual_commit != UPSTREAM_COMMIT:
        fail(f"Q2REPRO source pin mismatch: expected {UPSTREAM_COMMIT}, found {actual_commit}")
    verify_pinned_submodules(source)

    wrap_text = read(source / "subprojects/sdl3.wrap")
    if f"directory = SDL3-{SDL3_VERSION}" not in wrap_text or SDL3_SHA256 not in wrap_text:
        fail("Q2REPRO SDL3 wrap no longer matches the reviewed 3.4.14 source archive pin")
    if not (sdl_source / "CMakeLists.txt").is_file() or not (sdl_source / "include/SDL3/SDL.h").is_file():
        fail("SDL3 source tree is incomplete")

    patch_android_mvd_client_config_default(source)
    patch_android_dirent_compat(source)
    patch_system_entrypoint(source)
    patch_game_library_override(source)
    patch_android_gles(source)
    patch_android_sdl_dependency(source)
    patch_android_shared_target(source)
    patch_android_default_targets(source)
    patch_wheel_missing_assets(source)
    changed = relocate_sdl_jni_namespace(sdl_source)
    java_root = sdl_source / "android-project/app/src/main/java/org/libsdl/app"
    patch_android_sdl_touch_hud(java_root, args.java_destination.resolve())
    print(f"PASS: Q2REPRO {actual_commit} pinned; game module, SDL_main and GLES3 Android hooks prepared.")
    print("PASS: SDL3 relative-mouse lifecycle is connected to OAgin's menu/gameplay touch HUD.")
    print(f"PASS: relocated {changed} SDL3 native JNI source files to com.oagin.q2repro.sdl.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
