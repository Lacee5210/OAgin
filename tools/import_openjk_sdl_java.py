#!/usr/bin/env python3
"""Import SDL2 Android Java sources into an OAgin-private package.

Xash3D currently ships an OAgin fixture class in org.libsdl.app. Keeping OpenJK's
SDLActivity in that package would create duplicate classes in the merged APK.
This importer relocates the SDL Java package and binds it to the OpenJK library
namespace, while leaving upstream source files intact under src/main/jni/SDL2.
"""
from __future__ import annotations
import argparse
import re
import shutil
from pathlib import Path

UPSTREAM_PACKAGE = "org.libsdl.app"
OAGIN_PACKAGE = "com.oagin.openjk.sdl"


def patch_sdl_activity(text: str) -> str:
    """Keep the native SDL entrypoint failure report in every clean import."""
    if "showNativeMainFailure(int status" in text:
        if "int result = SDLActivity.nativeRunMain(library, function, arguments);" not in text:
            raise SystemExit("SDLActivity diagnostic hook is partial or inconsistent.")
        return text

    destroy_anchor = "    @Override\n    protected void onDestroy() {"
    diagnostic_method = """    /** Read optional engine-specific diagnostics after the native entrypoint exits. */
    protected String getNativeMainFailureDetails() {
        return "";
    }

    /** Surface SDL native loader/entrypoint failures instead of silently closing the game Activity. */
    void showNativeMainFailure(int status, String library, String function) {
        String details;
        try {
            details = getNativeMainFailureDetails();
        } catch (RuntimeException error) {
            details = "A natív hibajelentés nem olvasható: " + error.getClass().getSimpleName();
        }
        final String detailText = details == null ? "" : details.trim();
        final String message = "A játék natív belépési pontja nem indult el.\\n\\n"
                + "Library: " + library + "\\n"
                + "Function: " + function + "\\n"
                + "Return code: " + status
                + (detailText.isEmpty() ? "" : "\\n\\n" + detailText);
        Log.e(TAG, "Native SDL entrypoint failed: status=" + status
                + ", library=" + library + ", function=" + function);
        runOnUiThread(() -> {
            if (isFinishing()) return;
            new AlertDialog.Builder(this)
                    .setTitle("OAgin – indítási hiba")
                    .setMessage(message)
                    .setPositiveButton("Bezárás", (dialog, which) -> finish())
                    .setCancelable(false)
                    .show();
        });
    }

"""
    if destroy_anchor not in text:
        raise SystemExit("SDLActivity onDestroy anchor changed; cannot add the native error dialog safely.")
    text = text.replace(destroy_anchor, diagnostic_method + destroy_anchor, 1)

    run_anchor = """        SDLActivity.nativeRunMain(library, function, arguments);

        Log.v("SDL", "Finished main function");

        if (SDLActivity.mSingleton != null && !SDLActivity.mSingleton.isFinishing()) {"""
    run_patch = """        int result = SDLActivity.nativeRunMain(library, function, arguments);

        Log.v("SDL", "Finished main function with status " + result);

        if (result != 0 && SDLActivity.mSingleton != null && !SDLActivity.mSingleton.isFinishing()) {
            SDLActivity.mSDLThread = null;
            SDLActivity.mSingleton.showNativeMainFailure(result, library, function);
            return;
        }

        if (SDLActivity.mSingleton != null && !SDLActivity.mSingleton.isFinishing()) {"""
    if run_anchor not in text:
        raise SystemExit("SDLMain nativeRunMain anchor changed; cannot add the native failure handler safely.")
    text = text.replace(run_anchor, run_patch, 1)
    if "showNativeMainFailure(result, library, function)" not in text:
        raise SystemExit("SDLActivity native error handler was not installed completely.")
    return text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path,
                        help="SDL2 android-project/app/src/main/java/org/libsdl/app")
    parser.add_argument("--destination", required=True, type=Path,
                        help="OAgin isolated Java package directory")
    args = parser.parse_args()
    source = args.source.resolve()
    destination = args.destination.resolve()
    if not source.is_dir():
        raise SystemExit(f"SDL2 Android Java source directory is missing: {source}")
    files = sorted(source.rglob("*.java"))
    if len(files) < 8:
        raise SystemExit(f"Unexpectedly small SDL2 Java source set: {len(files)} files")
    if not any(path.name == "SDLActivity.java" for path in files):
        raise SystemExit("SDL2 SDLActivity.java is missing")

    temporary = destination.with_name(destination.name + ".importing")
    if temporary.exists():
        shutil.rmtree(temporary)
    temporary.mkdir(parents=True)
    for path in files:
        relative = path.relative_to(source)
        target = temporary / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8")
        if not re.search(rf"(?m)^\s*package\s+{re.escape(UPSTREAM_PACKAGE)}\s*;", text):
            raise SystemExit(f"Unexpected SDL Java package in {path.name}")
        text = re.sub(rf"(?m)^(\s*package\s+){re.escape(UPSTREAM_PACKAGE)}(\s*;)",
                      rf"\g<1>{OAGIN_PACKAGE}\g<2>", text, count=1)
        text = text.replace(UPSTREAM_PACKAGE + ".", OAGIN_PACKAGE + ".")
        if UPSTREAM_PACKAGE in text:
            raise SystemExit(f"Unrelocated SDL package reference remains in {path.name}")
        if path.name == "SDLActivity.java":
            text = patch_sdl_activity(text)
        target.write_text(text, encoding="utf-8")

    activity = temporary / "SDLActivity.java"
    activity_text = activity.read_text(encoding="utf-8")
    for required in ("public class SDLActivity", "nativeSetenv", "onNativeMouse", "getLibraries"):
        if required not in activity_text:
            raise SystemExit(f"SDL2 SDLActivity lacks required API: {required}")

    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary.rename(destination)
    print(f"Imported {len(files)} SDL2 Java files into {OAGIN_PACKAGE}; upstream sources remain unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
