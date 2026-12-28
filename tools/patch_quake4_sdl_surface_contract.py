#!/usr/bin/env python3
"""Patch pinned SDL3 so Quake 4 publishes the full native-aspect Android surface.

openQ4 derives gameplay FOV from the native drawable dimensions. The patch
rejects portrait, invalid, stale or mismatched surface/view bounds, but does
not impose a fixed 16:9 ratio on modern ultrawide Android displays.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

MARKER = "OAGIN_QUAKE4_SURFACE_CONTRACT_V2_NATIVE_ASPECT"
LEGACY_MARKER = "OAGIN_QUAKE4_SURFACE_CONTRACT_V1"
LEGACY_HELPER = "    private static boolean hasOaginGameAspect(int width, int height) {\n        if (width <= 0 || height <= 0) {\n            return false;\n        }\n        double aspect = (double) width / (double) height;\n        return Math.abs(aspect - (16.0 / 9.0)) <= 0.02;\n    }\n\n"
NATIVE_HELPER = "    private static boolean hasValidOaginGameDimensions(int width, int height) {\n        return width >= 320 && height >= 240\n                && width <= 16384 && height <= 16384\n                && width >= height;\n    }\n\n"
LEGACY_GUARD = "        if (oaginViewport == null\n                || !hasOaginGameAspect(width, height)\n                || !hasOaginGameAspect(viewWidth, viewHeight)\n                || !hasOaginGameAspect(measuredWidth, measuredHeight)\n                || !hasOaginGameAspect(renderWidth, renderHeight)\n                || viewWidth != renderWidth\n                || viewHeight != renderHeight\n                || measuredWidth != viewWidth\n                || measuredHeight != viewHeight) {\n            Quake4ProcessDiagnostics.info(\"QUAKE4_SURFACE_ASPECT_REJECTED\", surfaceGeometry);\n            Log.e(\"SDL\", \"Quake 4 rejected a non-16:9 or mismatched Android render surface: \" + surfaceGeometry);\n            mIsSurfaceReady = false;\n            return;\n        }\n\n        Quake4ProcessDiagnostics.info(\"QUAKE4_SURFACE_ASPECT_ACCEPTED\", surfaceGeometry);\n"
NATIVE_GUARD = "        if (oaginViewport == null\n                || !hasValidOaginGameDimensions(width, height)\n                || !hasValidOaginGameDimensions(viewWidth, viewHeight)\n                || !hasValidOaginGameDimensions(measuredWidth, measuredHeight)\n                || !hasValidOaginGameDimensions(renderWidth, renderHeight)\n                || width != viewWidth\n                || height != viewHeight\n                || viewWidth != renderWidth\n                || viewHeight != renderHeight\n                || measuredWidth != viewWidth\n                || measuredHeight != viewHeight) {\n            Quake4ProcessDiagnostics.info(\"QUAKE4_SURFACE_GEOMETRY_REJECTED\", surfaceGeometry);\n            Log.e(\"SDL\", \"Quake 4 rejected an invalid or mismatched Android render surface: \" + surfaceGeometry);\n            mIsSurfaceReady = false;\n            return;\n        }\n\n        Quake4ProcessDiagnostics.info(\"QUAKE4_SURFACE_GEOMETRY_ACCEPTED\", surfaceGeometry);\n"
IMPORTS = (
    "import android.view.ViewParent;",
    "import java.util.Locale;",
    "import com.oagin.quake4.Quake4ProcessDiagnostics;",
    "import com.oagin.touchcontrols.OaginGameViewport;",
)
HELPERS = """    private OaginGameViewport findOaginGameViewport() {
        ViewParent current = getParent();
        while (current instanceof View) {
            View ancestor = (View) current;
            if (ancestor instanceof OaginGameViewport) {
                return (OaginGameViewport) ancestor;
            }
            current = ancestor.getParent();
        }
        return null;
    }

    private static boolean hasValidOaginGameDimensions(int width, int height) {
        return width >= 320 && height >= 240
                && width <= 16384 && height <= 16384
                && width >= height;
    }

"""

DIAGNOSTICS = """        int[] surfaceOrigin = new int[2];
        getLocationOnScreen(surfaceOrigin);
        OaginGameViewport oaginViewport = findOaginGameViewport();
        int viewWidth = getWidth();
        int viewHeight = getHeight();
        int measuredWidth = getMeasuredWidth();
        int measuredHeight = getMeasuredHeight();
        int renderWidth = oaginViewport == null ? 0 : oaginViewport.getViewportWidth();
        int renderHeight = oaginViewport == null ? 0 : oaginViewport.getViewportHeight();
        String surfaceGeometry = "buffer=" + width + "x" + height
                + " view=" + viewWidth + "x" + viewHeight
                + " measured=" + measuredWidth + "x" + measuredHeight
                + " surfaceScreenOrigin=" + surfaceOrigin[0] + "," + surfaceOrigin[1]
                + " display=" + nDeviceWidth + "x" + nDeviceHeight
                + " bufferAspect=" + String.format(Locale.US, "%.6f",
                        height > 0 ? (double) width / (double) height : 0.0)
                + " renderViewport=" + renderWidth + "x" + renderHeight
                + " viewportWindow=" + (oaginViewport == null ? "missing" :
                        oaginViewport.getWidth() + "x" + oaginViewport.getHeight());
        Quake4ProcessDiagnostics.info("QUAKE4_SURFACE_GEOMETRY", surfaceGeometry);
"""

MULTIWINDOW_OLD = """        // Don't skip if we might be multi-window or have popup dialogs
        if (skip) {
            if (Build.VERSION.SDK_INT >= 24 /* Android 7.0 (N) */) {
                skip = false;
            }
        }
"""
MULTIWINDOW_NEW = """        // API availability is not the same as actually running in multi-window mode.
        // Only relax this orientation guard when Android really resized the Activity.
        if (skip && Build.VERSION.SDK_INT >= 24 && SDLActivity.mSingleton != null
                && SDLActivity.mSingleton.isInMultiWindowMode()) {
            skip = false;
        }
"""

SKIP_OLD = """        if (skip) {
           Log.v("SDL", "Skip .. Surface is not ready.");
           mIsSurfaceReady = false;
           return;
        }

        /* If the surface has been previously destroyed by onNativeSurfaceDestroyed, recreate it here */
"""
SKIP_NEW = """        if (skip) {
           Quake4ProcessDiagnostics.info("QUAKE4_SURFACE_ORIENTATION_REJECTED", surfaceGeometry);
           Log.w("SDL", "Quake 4 surface orientation does not match the Activity; waiting for a corrected surface.");
           mIsSurfaceReady = false;
           return;
        }

        // Do not publish invalid or mismatched surface geometry to openQ4.
        // Its FOV is calculated from this drawable, so all three Android bounds must agree.
        if (oaginViewport == null
                || !hasValidOaginGameDimensions(width, height)
                || !hasValidOaginGameDimensions(viewWidth, viewHeight)
                || !hasValidOaginGameDimensions(measuredWidth, measuredHeight)
                || !hasValidOaginGameDimensions(renderWidth, renderHeight)
                || width != viewWidth
                || height != viewHeight
                || viewWidth != renderWidth
                || viewHeight != renderHeight
                || measuredWidth != viewWidth
                || measuredHeight != viewHeight) {
            Quake4ProcessDiagnostics.info("QUAKE4_SURFACE_GEOMETRY_REJECTED", surfaceGeometry);
            Log.e("SDL", "Quake 4 rejected an invalid or mismatched Android render surface: " + surfaceGeometry);
            mIsSurfaceReady = false;
            return;
        }

        Quake4ProcessDiagnostics.info("QUAKE4_SURFACE_GEOMETRY_ACCEPTED", surfaceGeometry);
        // Publish dimensions only after orientation and all render bounds agree.
        mWidth = width;
        mHeight = height;
        SDLActivity.nativeSetScreenResolution(width, height, nDeviceWidth, nDeviceHeight, density, mDisplay.getRefreshRate());
        SDLActivity.onNativeResize();

        /* If the surface has been previously destroyed by onNativeSurfaceDestroyed, recreate it here */
"""

def add_imports(source: str) -> str:
    package = re.search(r"(?m)^package [^;]+;[ \t]*\r?\n", source)
    if package is None:
        raise ValueError("Pinned SDL3 SDLSurface.java has no package declaration.")
    for statement in IMPORTS:
        count = source.count(statement)
        if count > 1:
            raise ValueError(f"Duplicate SDL3 surface import: {statement}")
        if count == 0:
            package = re.search(r"(?m)^package [^;]+;[ \t]*\r?\n", source)
            assert package is not None
            source = source[:package.end()] + "\n" + statement + source[package.end():]
    return source

def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"Expected exactly one {label}; found {count}.")
    return source.replace(old, new, 1)

def validate_patched(source: str) -> None:
    required = (
        "private OaginGameViewport findOaginGameViewport()",
        "private static boolean hasValidOaginGameDimensions(int width, int height)",
        "SDLActivity.mSingleton.isInMultiWindowMode()",
        "QUAKE4_SURFACE_ORIENTATION_REJECTED",
        "QUAKE4_SURFACE_GEOMETRY_REJECTED",
        "QUAKE4_SURFACE_GEOMETRY_ACCEPTED",
        MARKER,
    )
    missing = [item for item in required if item not in source]
    if missing:
        raise ValueError(f"Quake 4 SDL surface contract is incomplete: {missing}")
    for call in ("SDLActivity.nativeSetScreenResolution(", "SDLActivity.onNativeResize();"):
        if source.count(call) != 1:
            raise ValueError(f"Expected one native resize handoff: {call}")
    accepted = source.index("QUAKE4_SURFACE_GEOMETRY_ACCEPTED")
    if source.index("SDLActivity.nativeSetScreenResolution(") < accepted:
        raise ValueError("Native drawable dimensions are published before the 16:9 acceptance check.")
    if source.index("SDLActivity.onNativeResize();") < accepted:
        raise ValueError("SDL native resize notification occurs before the 16:9 acceptance check.")
    if source.index("QUAKE4_SURFACE_GEOMETRY_REJECTED") > accepted:
        raise ValueError("Quake 4 surface rejection must be checked before acceptance.")
    for dimension_check in ("width != viewWidth", "height != viewHeight",
                            "viewWidth != renderWidth", "viewHeight != renderHeight"):
        if dimension_check not in source:
            raise ValueError(f"Native drawable/view geometry agreement is missing: {dimension_check}")

def patch(source: str) -> str:
    if MARKER in source:
        validate_patched(source)
        return source

    if LEGACY_MARKER in source:
        # SDL's Android subproject persists between retries. Upgrade a previously
        # patched v1 source rather than retaining its fixed 16:9 gate.
        source = replace_once(source, LEGACY_HELPER, NATIVE_HELPER,
                              "upgrade legacy 16:9 surface dimension helper")
        source = replace_once(source, LEGACY_GUARD, NATIVE_GUARD,
                              "upgrade legacy 16:9 surface gate")
        source = replace_once(source, "// " + LEGACY_MARKER,
                              "// " + MARKER, "upgrade legacy surface contract marker")
        source = replace_once(
            source,
            "// Do not publish a transient fullscreen, portrait or stretched buffer to openQ4.",
            "// Do not publish invalid or mismatched surface geometry to openQ4.",
            "upgrade legacy surface contract comment",
        )
        validate_patched(source)
        return source

    source = add_imports(source)
    old_helper = "    private String getOaginViewportGeometry() {"
    resize_comment = "    // Called when the surface is resized"
    if old_helper in source:
        start = source.index(old_helper)
        end = source.find(resize_comment, start)
        if end < 0:
            raise ValueError("Cannot locate the end of the earlier viewport helper.")
        source = source[:start] + HELPERS + source[end:]
    else:
        source = replace_once(source, resize_comment, HELPERS + resize_comment,
                              "SDL3 surfaceChanged insertion point")

    old_dimensions = "        mWidth = width;\n        mHeight = height;\n"
    if source.count(old_dimensions) != 1:
        raise ValueError("Expected exactly one early SDL3 SurfaceView dimension assignment.")
    source = source.replace(old_dimensions, "", 1)

    if source.count("if (mWidth > mHeight)") != 1 or source.count("if (mWidth < mHeight)") != 1:
        raise ValueError("Pinned SDL3 orientation comparison changed.")
    source = source.replace("if (mWidth > mHeight)", "if (width > height)", 1)
    source = source.replace("if (mWidth < mHeight)", "if (width < height)", 1)
    if source.count("Math.min(mWidth, mHeight)") != 1 or source.count("Math.max(mWidth, mHeight)") != 1:
        raise ValueError("Pinned SDL3 square-display fallback changed.")
    source = source.replace("Math.min(mWidth, mHeight)", "Math.min(width, height)", 1)
    source = source.replace("Math.max(mWidth, mHeight)", "Math.max(width, height)", 1)

    native_resolution = "        SDLActivity.nativeSetScreenResolution(width, height, nDeviceWidth, nDeviceHeight, density, mDisplay.getRefreshRate());\n"
    native_resize = "        SDLActivity.onNativeResize();\n"
    old_diagnostics_start = "        int[] surfaceOrigin = new int[2];"
    if old_diagnostics_start in source:
        start = source.index(old_diagnostics_start)
        end = source.find(native_resolution, start)
        if end < 0:
            raise ValueError("Existing surface geometry log is missing its native resize boundary.")
        source = source[:start] + DIAGNOSTICS + source[end:]
    else:
        device_log = '        Log.v("SDL", "Device size: " + nDeviceWidth + "x" + nDeviceHeight);\n'
        source = replace_once(source, device_log, device_log + DIAGNOSTICS,
                              "SDL3 device-size diagnostic anchor")

    if source.count(native_resolution) != 1 or source.count(native_resize) != 1:
        raise ValueError("Pinned SDL3 surface native resize calls are missing or duplicated.")
    source = source.replace(native_resolution, "", 1).replace(native_resize, "", 1)

    if MULTIWINDOW_OLD in source:
        source = replace_once(source, MULTIWINDOW_OLD, MULTIWINDOW_NEW,
                              "API-level multi-window fallback")
    elif MULTIWINDOW_NEW not in source:
        raise ValueError("Pinned SDL3 multi-window/orientation guard changed.")

    source = replace_once(source, SKIP_OLD, SKIP_NEW,
                          "final SDL3 surface readiness guard")

    marker = "        // Do not publish invalid or mismatched surface geometry to openQ4."
    source = replace_once(source, marker,
        "        // " + MARKER + "\n" + marker,
        "Quake 4 native-aspect surface contract marker")

    validate_patched(source)
    return source

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--surface", required=True, type=Path,
                        help="Pinned SDL3 3.4.18 Android SDLSurface.java")
    args = parser.parse_args()
    path = args.surface
    if not path.is_file() or path.is_symlink():
        print(f"ERROR: SDL3 surface source is missing or unsafe: {path}", file=sys.stderr)
        return 2
    try:
        original = path.read_text(encoding="utf-8")
        updated = patch(original)
    except (OSError, ValueError) as error:
        print(f"ERROR: Quake 4 SDL surface patch failed: {error}", file=sys.stderr)
        return 2
    if updated != original:
        temporary = path.with_suffix(path.suffix + ".oagin-tmp")
        temporary.write_text(updated, encoding="utf-8")
        temporary.replace(path)
    print("PASS: Quake 4 SDL3 now publishes only validated native-aspect Android surface geometry.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
