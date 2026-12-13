#!/usr/bin/env python3
"""Reapply OAgin OpenJK SDL startup diagnostics after importing clean SDL2 sources.

The SDL Java sources are generated from the checksum-pinned SDL2 archive on every
packaging run. This patch is deliberately separate from the visual/touch patch so
the first-load error and native-main lifecycle diagnostics cannot disappear when
the source importer replaces SDLActivity.java.
"""
from __future__ import annotations

import argparse
from pathlib import Path


def replace_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"Expected exactly one {label} anchor in imported SDLActivity.java; found {count}."
        )
    return source.replace(old, new, 1)


def patch(activity: Path) -> None:
    if not activity.is_file():
        raise SystemExit(f"SDLActivity.java is missing: {activity}")
    source = activity.read_text(encoding="utf-8")

    source = replace_once(
        source,
        "import java.util.Hashtable;\nimport java.util.Locale;",
        "import java.util.Hashtable;\nimport java.util.Locale;\n\n"
        "import com.oagin.openjk.OpenJkDiagnostics;",
        "OpenJkDiagnostics import",
    )
    if "import com.oagin.openjk.OpenJkDiagnostics;" not in source:
        raise SystemExit("OpenJK diagnostics import was not applied.")

    source = replace_once(
        source,
        "    public static boolean mBrokenLibraries = true;",
        "    public static boolean mBrokenLibraries = true;\n"
        "    /** Original SDL native-library load/version error for OAgin diagnostics. */\n"
        "    public static String mBrokenLibrariesError = \"\";",
        "mBrokenLibrariesError field",
    )

    load_old = """        String errorMsgBrokenLib = "";
        try {
            loadLibraries();
            mBrokenLibraries = false; /* success */
        } catch(UnsatisfiedLinkError e) {
            System.err.println(e.getMessage());
            mBrokenLibraries = true;
            errorMsgBrokenLib = e.getMessage();
        } catch(Exception e) {
            System.err.println(e.getMessage());
            mBrokenLibraries = true;
            errorMsgBrokenLib = e.getMessage();
        }"""
    load_new = """        String errorMsgBrokenLib = "";
        mBrokenLibrariesError = "";
        try {
            loadLibraries();
            mBrokenLibraries = false; /* success */
        } catch(UnsatisfiedLinkError e) {
            System.err.println(e.getMessage());
            mBrokenLibraries = true;
            errorMsgBrokenLib = e.getMessage() == null ? e.toString() : e.getMessage();
            mBrokenLibrariesError = errorMsgBrokenLib;
            OpenJkDiagnostics.error(this, "OPENJK_SDL_NATIVE_LIBRARY_LOAD_ERROR", errorMsgBrokenLib, e);
        } catch(Exception e) {
            System.err.println(e.getMessage());
            mBrokenLibraries = true;
            errorMsgBrokenLib = e.getMessage() == null ? e.toString() : e.getMessage();
            mBrokenLibrariesError = errorMsgBrokenLib;
            OpenJkDiagnostics.error(this, "OPENJK_SDL_LIBRARY_LOAD_EXCEPTION", errorMsgBrokenLib, e);
        }"""
    source = replace_once(source, load_old, load_new, "SDL native-library load diagnostics")

    version_old = """            if (!version.equals(expected_version)) {
                mBrokenLibraries = true;
                errorMsgBrokenLib = "SDL C/Java version mismatch (expected " + expected_version + ", got " + version + ")";
            }"""
    version_new = """            if (!version.equals(expected_version)) {
                mBrokenLibraries = true;
                errorMsgBrokenLib = "SDL C/Java version mismatch (expected " + expected_version + ", got " + version + ")";
                mBrokenLibrariesError = errorMsgBrokenLib;
                OpenJkDiagnostics.error(this, "OPENJK_SDL_VERSION_MISMATCH", errorMsgBrokenLib, null);
            }"""
    source = replace_once(source, version_old, version_new, "SDL version mismatch diagnostics")

    native_run_old = "        SDLActivity.nativeRunMain(library, function, arguments);"
    native_run_new = """        OpenJkDiagnostics.info(SDLActivity.mSingleton, "OPENJK_NATIVE_MAIN_ENTER",
                "library=" + library + " function=" + function + " argumentCount=" + arguments.length);
        try {
            int result = SDLActivity.nativeRunMain(library, function, arguments);
            OpenJkDiagnostics.info(SDLActivity.mSingleton, "OPENJK_NATIVE_MAIN_RETURN",
                    "library=" + library + " function=" + function + " result=" + result);
        } catch (RuntimeException | LinkageError failure) {
            OpenJkDiagnostics.error(SDLActivity.mSingleton, "OPENJK_NATIVE_MAIN_EXCEPTION",
                    "library=" + library + " function=" + function, failure);
            throw failure;
        }"""
    source = replace_once(source, native_run_old, native_run_new, "SDL native main lifecycle diagnostics")

    required = (
        "public static String mBrokenLibrariesError",
        "OPENJK_SDL_NATIVE_LIBRARY_LOAD_ERROR",
        "OPENJK_SDL_LIBRARY_LOAD_EXCEPTION",
        "OPENJK_SDL_VERSION_MISMATCH",
        "OPENJK_NATIVE_MAIN_ENTER",
        "OPENJK_NATIVE_MAIN_RETURN",
        "OPENJK_NATIVE_MAIN_EXCEPTION",
    )
    missing = [marker for marker in required if marker not in source]
    if missing:
        raise SystemExit("OpenJK SDL diagnostics patch incomplete: " + ", ".join(missing))

    activity.write_text(source, encoding="utf-8")
    print(f"PASS: SDL load errors and native-main lifecycle are logged by OAgin: {activity}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path, help="Imported OAgin OpenJK SDLActivity.java")
    args = parser.parse_args()
    patch(args.activity.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
