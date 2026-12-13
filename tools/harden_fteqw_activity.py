#!/usr/bin/env python3
"""Harden the upstream FTEQW Android Activity for OAgin lifecycle and process isolation.

The patch is intentionally tied to the reviewed upstream Activity structure. It
fails closed if upstream changes the native callbacks or lifecycle anchors.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path


FIELDS = '''\n\tprivate boolean nativeStarted;\n\tprivate boolean nativeShutdown;\n\tprivate boolean activityResumed;\n\tprivate boolean surfaceReady;\n\tprivate android.view.SurfaceHolder currentSurfaceHolder;\n'''

CREATE = '''\t@Override\n\tprotected void onCreate(android.os.Bundle savedInstanceState)\n\t{\n\t\tsuper.onCreate(savedInstanceState);\n\t\tgetWindow().takeSurface(this);\n\t\tgetWindow().setFormat(android.graphics.PixelFormat.RGB_565);\n\t\tgetWindow().setSoftInputMode(\n\t\t\t\tWindowManager.LayoutParams.SOFT_INPUT_STATE_UNSPECIFIED\n\t\t\t\t| WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);\n\t\tmNativeContentView = new NativeContentView(this);\n\t\tmNativeContentView.mActivity = this;\n\t\tsetContentView(mNativeContentView);\n\t\tmNativeContentView.requestFocus();\n\t\tmNativeContentView.getViewTreeObserver().addOnGlobalLayoutListener(this);\n\n\t\ttry\n\t\t{\n\t\t\tSystem.loadLibrary("ftedroid");\n\t\t\tandroid.content.Intent launchIntent = getIntent();\n\t\t\tString runtimeDirectory = launchIntent == null ? null\n\t\t\t\t\t: launchIntent.getStringExtra("oagin.fteqw.runtime_directory");\n\t\t\tif (runtimeDirectory == null || runtimeDirectory.trim().isEmpty())\n\t\t\t\tthrow new IllegalStateException("OAgin did not provide a private FTEQW runtime directory.");\n\t\t\tjava.io.File runtimeRoot = new java.io.File(runtimeDirectory).getCanonicalFile();\n\t\t\tjava.io.File privateRoot = getFilesDir().getCanonicalFile();\n\t\t\tString privatePrefix = privateRoot.getPath() + java.io.File.separator;\n\t\t\tif (!runtimeRoot.getPath().startsWith(privatePrefix) || !runtimeRoot.isDirectory())\n\t\t\t\tthrow new SecurityException("FTEQW runtime data must be inside OAgin private storage.");\n\t\t\tif (!startup(runtimeRoot.getAbsolutePath(), getNativeLibraryDirectory()))\n\t\t\t\tthrow new IllegalStateException("FTEQW native engine initialization failed.");\n\t\t\tnativeStarted = true;\n\t\t\thandleIntent(launchIntent);\n\t\t}\n\t\tcatch (UnsatisfiedLinkError | java.io.IOException | RuntimeException failure)\n\t\t{\n\t\t\tandroid.util.Log.e("FTEDroid", "Could not start the FTEQW Android runtime", failure);\n\t\t\tandroid.widget.Toast.makeText(this, "FTEQW could not start: " + failure.getMessage(), android.widget.Toast.LENGTH_LONG).show();\n\t\t\tfinish();\n\t\t}\n\t}\n\n\tprivate void attachSurfaceIfReady(android.view.SurfaceHolder holder)\n\t{\n\t\tif (!nativeStarted || !activityResumed || holder == null) return;\n\t\tandroid.view.Surface surface = holder.getSurface();\n\t\tif (surface == null || !surface.isValid()) return;\n\t\tsurfacechange(surfaceReady, true, holder, surface);\n\t\tsurfaceReady = true;\n\t}\n\n\tprivate void detachSurface()\n\t{\n\t\tif (nativeStarted && surfaceReady)\n\t\t{\n\t\t\tsurfacechange(true, false, null, null);\n\t\t\tsurfaceReady = false;\n\t\t}\n\t}\n\n\t@Override\n\tprotected void onResume()\n\t{\n\t\tsuper.onResume();\n\t\tactivityResumed = true;\n\t\tattachSurfaceIfReady(currentSurfaceHolder);\n\t}\n\n\t@Override\n\tprotected void onPause()\n\t{\n\t\tactivityResumed = false;\n\t\tdetachSurface();\n\t\tsuper.onPause();\n\t}\n\n\t@Override\n\tprotected void onDestroy()\n\t{\n\t\tactivityResumed = false;\n\t\tdetachSurface();\n\t\tif (nativeStarted && !nativeShutdown)\n\t\t{\n\t\t\tnativeShutdown = true;\n\t\t\t// Native shutdown joins the engine thread; keep that wait off Android's UI thread.\n\t\t\tThread shutdownThread = new Thread(() -> {\n\t\t\t\ttry { shutdown(); }\n\t\t\t\tcatch (RuntimeException | LinkageError error) {\n\t\t\t\t\tandroid.util.Log.e("FTEDroid", "FTEQW native shutdown failed", error);\n\t\t\t\t}\n\t\t\t}, "FTEQW-native-shutdown");\n\t\t\tshutdownThread.start();\n\t\t}\n\t\tsuper.onDestroy();\n\t}\n'''

SURFACE = '''\tpublic void surfaceRedrawNeeded(android.view.SurfaceHolder holder)\n\t{\n\t}\n\tpublic void surfaceCreated(android.view.SurfaceHolder holder)\n\t{\n\t\tcurrentSurfaceHolder = holder;\n\t}\n\tpublic void surfaceChanged(android.view.SurfaceHolder holder, int format, int width, int height)\n\t{\n\t\tcurrentSurfaceHolder = holder;\n\t\tattachSurfaceIfReady(holder);\n\t}\n\tpublic void surfaceDestroyed(android.view.SurfaceHolder holder)\n\t{\n\t\tif (currentSurfaceHolder == holder) currentSurfaceHolder = null;\n\t\tdetachSurface();\n\t}\n'''

SHOW_QUIT = '''\t// Called by native code on errors / normal engine exit. Never terminate the OAgin process.\n\tpublic void showMessageAndQuit(String errormessage)\n\t{\n\t\tfinal String message = errormessage == null ? "" : errormessage.trim();\n\t\trunOnUiThread(() -> {\n\t\t\tif (isFinishing()) return;\n\t\t\tif (message.isEmpty())\n\t\t\t{\n\t\t\t\tfinish();\n\t\t\t\treturn;\n\t\t\t}\n\t\t\tnew android.app.AlertDialog.Builder(this)\n\t\t\t\t\t.setTitle("FTEQW error")\n\t\t\t\t\t.setMessage(message)\n\t\t\t\t\t.setCancelable(false)\n\t\t\t\t\t.setPositiveButton(android.R.string.ok, (dialog, which) -> finish())\n\t\t\t\t\t.show();\n\t\t});\n\t}\n'''


def patch(text: str) -> str:
    if "OAgin FTEQW lifecycle hardening" in text:
        return text
    # Remove upstream eager static loading; load after Activity super.onCreate instead.
    text2, count = re.subn(r'\n\tstatic\s*\{\s*System\.loadLibrary\("ftedroid"\);\s*(?://[^\n]*)?\n\t\}\s*', '\n', text, count=1)
    if count != 1:
        raise ValueError("Could not find the exact FTEQW static native-library loader.")
    text = text2

    # Never pass a null Intent URI to JNI. OAgin stages SAF files in private storage
    # before launch, so the Activity only needs to handle an explicit non-null URI.
    safe_intent = '''	private void handleIntent(android.content.Intent intent)
	{
		if (intent == null || intent.getDataString() == null)
			return;
		openfile(intent.getDataString());
	}'''
    handler_pattern = re.compile(
        r'\tprivate void handleIntent\(android\.content\.Intent intent\).*?\n\t}', re.S
    )
    if 'if (intent == null || intent.getDataString() == null)' not in text:
        text, handler_count = handler_pattern.subn(safe_intent, text, count=1)
        if handler_count != 1:
            raise ValueError("Could not replace the reviewed FTEQW intent handler.")

    # Add lifecycle state immediately after the last reviewed JNI declaration.
    anchor = '\tprivate static native void axis(int devid, int axisid, float value);'
    if anchor not in text:
        raise ValueError("Could not find the FTEQW JNI declaration anchor.")
    text = text.replace(anchor, anchor + FIELDS, 1)

    surface_pattern = re.compile(
        r'\tpublic void surfaceRedrawNeeded\(android\.view\.SurfaceHolder holder\).*?\n\t}\n\n//OnGlobalLayoutListener methods',
        re.S,
    )
    surface_replacement = SURFACE + '\n//OnGlobalLayoutListener methods'
    text, count = surface_pattern.subn(surface_replacement, text, count=1)
    if count != 1:
        raise ValueError("Could not replace the reviewed FTEQW SurfaceHolder callback block.")

    create_pattern = re.compile(
        r'\t@Override\s*\n\tprotected void onCreate\(android\.os\.Bundle savedInstanceState\).*?\n\t}\n\s*\n\t//random helpers',
        re.S,
    )
    text, count = create_pattern.subn(CREATE + '\n\t//random helpers', text, count=1)
    if count != 1:
        raise ValueError("Could not replace the reviewed FTEQW onCreate implementation.")

    quit_pattern = re.compile(
        r'\t//called by C code on errors / quitting\.\s*\n\tpublic void showMessageAndQuit\(String errormessage\).*?\n\t}\n\tpublic void updateScreenKeepOn',
        re.S,
    )
    text, count = quit_pattern.subn(SHOW_QUIT + '\n\tpublic void updateScreenKeepOn', text, count=1)
    if count != 1:
        raise ValueError("Could not replace the reviewed FTEQW native-quit callback.")

    # Guard all remaining cases of upstream process termination. The expected callback
    # replacement removes both current System.exit(0) sites; any other use is rejected.
    if "System.exit(" in text:
        raise ValueError("Unexpected System.exit call remains in FTEQW Android Activity.")
    if "OAgin FTEQW lifecycle hardening" not in text:
        text = "// OAgin FTEQW lifecycle hardening: UI-process isolation, surface pause/resume and native shutdown.\n" + text
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("activity", type=Path)
    args = parser.parse_args()
    path = args.activity
    original = path.read_text(encoding="utf-8")
    updated = patch(original)
    path.write_text(updated, encoding="utf-8", newline="\n")
    print(f"PASS: hardened FTEQW Activity lifecycle in {path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        raise SystemExit(f"ERROR: {error}")
