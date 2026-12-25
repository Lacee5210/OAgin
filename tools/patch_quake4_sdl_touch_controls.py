#!/usr/bin/env python3
"""Install OAgin's menu/gameplay touch overlay and SDL3 cursor-state bridge in Quake 4's SDL Activity."""

from __future__ import annotations

import argparse
from pathlib import Path

PATCH_ID = "quake4-sdl-touch-overlay-v1"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{PATCH_ID}: expected one {label} anchor, found {count}.")
    return source.replace(old, new, 1)


def transform(source: str) -> str:
    required = (
        "mOaginTouchControls = new OaginTouchControlsView",
        "mLayout.addView(mOaginTouchControls, touchLayoutParams);",
        "OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled)",
        "OaginTouchControlsView.setCursorVisibleForActiveView(",
        "OAGIN_HIDDEN_CURSOR_IDS",
        "SDLActivity.onNativeMouse(buttonState, action, x, y, relative)",
    )
    if all(marker in source for marker in required):
        return source
    if any(marker in source for marker in required):
        raise SystemExit(f"{PATCH_ID}: partial patch detected; refusing to guess at SDL input state.")

    # This patch runs after the 16:9 viewport patch, which introduces the first import.
    source = replace_once(
        source,
        "import com.oagin.touchcontrols.OaginGameViewport;\n",
        "import com.oagin.touchcontrols.OaginGameViewport;\n"
        "import com.oagin.touchcontrols.OaginTouchControlsView;\n",
        "OAgin touch-control import",
    )
    source = replace_once(
        source,
        "import android.view.KeyEvent;\n",
        "import android.view.KeyEvent;\nimport android.view.MotionEvent;\n",
        "MotionEvent import",
    )
    source = replace_once(
        source,
        "import java.util.ArrayList;\n",
        "import java.util.ArrayList;\nimport java.util.HashSet;\nimport java.util.Set;\n",
        "cursor collection imports",
    )
    source = replace_once(
        source,
        "    protected static SDLSurface mSurface;\n",
        "    protected static SDLSurface mSurface;\n"
        "    protected static OaginTouchControlsView mOaginTouchControls;\n",
        "touch overlay field",
    )
    source = replace_once(
        source,
        "    protected static int mLastCursorID;\n",
        "    protected static int mLastCursorID;\n"
        "    private static final Set<Integer> OAGIN_HIDDEN_CURSOR_IDS = new HashSet<>();\n",
        "hidden cursor inventory",
    )

    overlay = """        mLayout.addView(mSurface, surfaceLayoutParams);

        // Route Android touchscreen input through OAgin's shared menu/gameplay HUD.
        // Menu mode starts active so a tap works even before openQ4 requests a cursor.
        OaginTouchControlsView.Config oaginTouchConfig = new OaginTouchControlsView.Config();
        oaginTouchConfig.profileId = "quake4";
        mOaginTouchControls = new OaginTouchControlsView(this, oaginTouchConfig,
                new OaginTouchControlsView.InputSink() {
                    @Override public void keyDown(int keyCode) {
                        Log.i(TAG, "OAGIN_TOUCH_KEY_DOWN keyCode=" + keyCode);
                        SDLActivity.onNativeKeyDown(keyCode);
                    }

                    @Override public void keyUp(int keyCode) {
                        Log.i(TAG, "OAGIN_TOUCH_KEY_UP keyCode=" + keyCode);
                        SDLActivity.onNativeKeyUp(keyCode);
                    }

                    @Override public void mouse(int buttonState, int action,
                                                float x, float y, boolean relative) {
                        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_UP) {
                            Log.i(TAG, "OAGIN_TOUCH_MOUSE action=" + action
                                    + " buttons=" + buttonState + " relative=" + relative
                                    + " x=" + x + " y=" + y);
                        }
                        SDLActivity.onNativeMouse(buttonState, action, x, y, relative);
                    }
                });
        mOaginTouchControls.setGameplayMode(false);
        RelativeLayout.LayoutParams touchLayoutParams = new RelativeLayout.LayoutParams(
                RelativeLayout.LayoutParams.MATCH_PARENT,
                RelativeLayout.LayoutParams.MATCH_PARENT);
        touchLayoutParams.addRule(RelativeLayout.ALIGN_PARENT_START);
        touchLayoutParams.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        mLayout.addView(mOaginTouchControls, touchLayoutParams);
        mOaginTouchControls.bringToFront();
"""
    source = replace_once(
        source,
        "        mLayout.addView(mSurface, surfaceLayoutParams);\n",
        overlay,
        "full-screen touch overlay attachment",
    )
    source = replace_once(
        source,
        "        return SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);\n",
        "        boolean applied = SDLActivity.getMotionListener().setRelativeMouseEnabled(enabled);\n"
        "        if (applied) {\n"
        "            OaginTouchControlsView.setRelativeMouseModeForActiveView(enabled);\n"
        "        }\n"
        "        return applied;\n",
        "relative-mouse state callback",
    )

    cursor_helper = """    private static boolean isOaginHiddenCursor(int[] colors) {
        if (colors == null || colors.length == 0) {
            return false;
        }
        for (int color : colors) {
            if ((color >>> 24) != 0) {
                return false;
            }
        }
        return true;
    }

"""
    source = replace_once(
        source,
        "    public static int createCustomCursor(int[] colors, int width, int height, int hotSpotX, int hotSpotY) {\n",
        cursor_helper
        + "    public static int createCustomCursor(int[] colors, int width, int height, int hotSpotX, int hotSpotY) {\n",
        "custom cursor visibility helper",
    )
    source = replace_once(
        source,
        "        ++mLastCursorID;\n",
        "        ++mLastCursorID;\n"
        "        if (isOaginHiddenCursor(colors)) {\n"
        "            OAGIN_HIDDEN_CURSOR_IDS.add(mLastCursorID);\n"
        "        } else {\n"
        "            OAGIN_HIDDEN_CURSOR_IDS.remove(mLastCursorID);\n"
        "        }\n",
        "transparent cursor tracking",
    )
    source = replace_once(
        source,
        "                mCursors.remove(cursorID);\n",
        "                mCursors.remove(cursorID);\n"
        "                OAGIN_HIDDEN_CURSOR_IDS.remove(cursorID);\n",
        "custom cursor cleanup",
    )
    source = replace_once(
        source,
        "                mSurface.setPointerIcon(mCursors.get(cursorID));\n",
        "                mSurface.setPointerIcon(mCursors.get(cursorID));\n"
        "                OaginTouchControlsView.setCursorVisibleForActiveView(\n"
        "                        !OAGIN_HIDDEN_CURSOR_IDS.contains(cursorID));\n",
        "custom cursor visibility callback",
    )
    source = replace_once(
        source,
        "                mSurface.setPointerIcon(PointerIcon.getSystemIcon(getContext(), cursor_type));\n",
        "                mSurface.setPointerIcon(PointerIcon.getSystemIcon(getContext(), cursor_type));\n"
        "                OaginTouchControlsView.setCursorVisibleForActiveView(true);\n",
        "system cursor visibility callback",
    )

    for marker in required:
        if marker not in source:
            raise SystemExit(f"{PATCH_ID}: postcondition failed for {marker!r}.")
    if source.count("mOaginTouchControls = new OaginTouchControlsView") != 1:
        raise SystemExit(f"{PATCH_ID}: touch overlay attachment is not unique.")
    return source


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity", required=True, type=Path)
    args = parser.parse_args()
    path = args.activity
    original = path.read_text(encoding="utf-8")
    updated = transform(original)
    if updated != original:
        temporary = path.with_name(path.name + ".oagin-touch.tmp")
        temporary.write_text(updated, encoding="utf-8")
        temporary.replace(path)
    print(f"PASS: {PATCH_ID} is present and idempotent in {path}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
