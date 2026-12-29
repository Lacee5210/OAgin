#!/usr/bin/env python3
"""Harden the upstream FTEQW Android Activity for OAgin lifecycle and process isolation.

The patch is intentionally tied to the reviewed upstream Activity structure. It
fails closed if upstream changes the native callbacks or lifecycle anchors.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path


FIELDS = '''
	private boolean nativeStarted;
	private boolean nativeShutdown;
	private boolean activityResumed;
	private boolean surfaceReady;
	private boolean nativeStartupAttempted;
	private boolean landscapeWaitLogged;
	private android.view.SurfaceHolder currentSurfaceHolder;
	private int currentSurfaceWidth;
	private int currentSurfaceHeight;
	private String pendingRuntimeDirectory;
	private String pendingNativeLibraryDirectory;
	private android.content.Intent pendingLaunchIntent;
''';

CREATE = '''	@Override
	protected void onCreate(android.os.Bundle savedInstanceState)
	{
		super.onCreate(savedInstanceState);
		getWindow().setSoftInputMode(
				WindowManager.LayoutParams.SOFT_INPUT_STATE_UNSPECIFIED
				| WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
		mNativeContentView = new NativeContentView(this);
		mNativeContentView.mActivity = this;
		// Use a dedicated SurfaceView so Android can composite Activity Views above
		// the game surface; Window.takeSurface() disables that View rendering path.
		mNativeContentView.setZOrderOnTop(false);
		mNativeContentView.getHolder().setFormat(android.graphics.PixelFormat.RGB_565);
		mNativeContentView.getHolder().addCallback(this);
		android.util.Log.i("FTEDroid", "FTEQW_RENDER_SURFACE_HOST host=SurfaceView zOrderOnTop=false");
		setContentView(mNativeContentView);
		mNativeContentView.requestFocus();
		mNativeContentView.getViewTreeObserver().addOnGlobalLayoutListener(this);

		pendingLaunchIntent = getIntent();
		String runtimeDirectory = pendingLaunchIntent == null ? null
				: pendingLaunchIntent.getStringExtra("oagin.fteqw.runtime_directory");
		pendingNativeLibraryDirectory = getNativeLibraryDirectory();
		try
		{
			if (runtimeDirectory == null || runtimeDirectory.trim().isEmpty())
				throw new IllegalStateException("OAgin did not provide a private FTEQW runtime directory.");
			java.io.File runtimeRoot = new java.io.File(runtimeDirectory).getCanonicalFile();
			java.io.File privateRoot = getFilesDir().getCanonicalFile();
			String privatePrefix = privateRoot.getPath() + java.io.File.separator;
			if (!runtimeRoot.getPath().startsWith(privatePrefix) || !runtimeRoot.isDirectory())
				throw new SecurityException("FTEQW runtime data must remain inside OAgin private storage.");
			pendingRuntimeDirectory = runtimeRoot.getAbsolutePath();
			android.util.Log.i("FTEDroid", "FTEQW_NATIVE_START_DEFERRED: waiting for stable landscape Surface");
		}
		catch (java.io.IOException | RuntimeException failure)
		{
			android.util.Log.e("FTEDroid", "Could not prepare the FTEQW Android runtime", failure);
			android.widget.Toast.makeText(this, "FTEQW could not start: " + failure.getMessage(), android.widget.Toast.LENGTH_LONG).show();
			finish();
		}
	}

	private void maybeStartNativeOnLandscapeSurface(android.view.SurfaceHolder holder, int width, int height, String source)
	{
		if (nativeStarted && !nativeShutdown)
		{
			attachSurfaceIfReady(holder);
			return;
		}
		if (nativeShutdown || nativeStartupAttempted || !activityResumed || isFinishing()) return;
		android.view.Surface surface = holder == null ? null : holder.getSurface();
		if (surface == null || !surface.isValid()) return;
		int orientation = getResources().getConfiguration().orientation;
		if (width <= height || orientation != android.content.res.Configuration.ORIENTATION_LANDSCAPE)
		{
			if (!landscapeWaitLogged)
			{
				landscapeWaitLogged = true;
				android.util.Log.i("FTEDroid", "FTEQW_WAITING_FOR_LANDSCAPE_SURFACE source=" + source
						+ " width=" + width + " height=" + height + " orientation=" + orientation);
			}
			return;
		}
		nativeStartupAttempted = true;
		try
		{
			if (pendingNativeLibraryDirectory == null || pendingNativeLibraryDirectory.trim().isEmpty())
				throw new IllegalStateException("FTEQW native library directory is unavailable.");
			java.io.File nativeLibrary = new java.io.File(
					pendingNativeLibraryDirectory, System.mapLibraryName("ftedroid"));
			if (!nativeLibrary.isFile() || nativeLibrary.length() <= 0)
				throw new IllegalStateException("FTEQW native library is missing from the installed APK.");
			android.util.Log.i("FTEDroid", "FTEQW_LANDSCAPE_SURFACE_READY source=" + source
					+ " width=" + width + " height=" + height + " orientation=" + orientation);
			System.loadLibrary("ftedroid");
			if (!startup(pendingRuntimeDirectory, pendingNativeLibraryDirectory))
				throw new IllegalStateException("FTEQW native engine initialization failed.");
			nativeStarted = true;
			handleIntent(pendingLaunchIntent);
			attachSurfaceIfReady(holder);
		}
		catch (RuntimeException | LinkageError failure)
		{
			android.util.Log.e("FTEDroid", "Could not start the FTEQW Android runtime", failure);
			android.widget.Toast.makeText(this, "FTEQW could not start: " + failure.getMessage(), android.widget.Toast.LENGTH_LONG).show();
			finish();
		}
	}

	private void attachSurfaceIfReady(android.view.SurfaceHolder holder)
	{
		if (!nativeStarted || !activityResumed || holder == null) return;
		android.view.Surface surface = holder.getSurface();
		if (surface == null || !surface.isValid()) return;
		surfacechange(surfaceReady, true, holder, surface);
		surfaceReady = true;
	}

	private void detachSurface()
	{
		if (nativeStarted && surfaceReady)
		{
			surfacechange(true, false, null, null);
			surfaceReady = false;
		}
	}

	@Override
	protected void onResume()
	{
		super.onResume();
		activityResumed = true;
		maybeStartNativeOnLandscapeSurface(currentSurfaceHolder, currentSurfaceWidth, currentSurfaceHeight, "activity-resume");
	}

	@Override
	protected void onPause()
	{
		activityResumed = false;
		detachSurface();
		super.onPause();
	}

	@Override
	protected void onDestroy()
	{
		activityResumed = false;
		detachSurface();
		if (nativeStarted && !nativeShutdown)
		{
			nativeShutdown = true;
			// Native shutdown joins the engine thread; keep that wait off Android's UI thread.
			Thread shutdownThread = new Thread(() -> {
				try { shutdown(); }
				catch (RuntimeException | LinkageError error) {
					android.util.Log.e("FTEDroid", "FTEQW native shutdown failed", error);
				}
			}, "FTEQW-native-shutdown");
			shutdownThread.start();
		}
		super.onDestroy();
	}
''';

SURFACE = '''	public void surfaceRedrawNeeded(android.view.SurfaceHolder holder)
	{
	}
	public void surfaceCreated(android.view.SurfaceHolder holder)
	{
		currentSurfaceHolder = holder;
	}
	public void surfaceChanged(android.view.SurfaceHolder holder, int format, int width, int height)
	{
		currentSurfaceHolder = holder;
		currentSurfaceWidth = width;
		currentSurfaceHeight = height;
		maybeStartNativeOnLandscapeSurface(holder, width, height, "surface-changed");
	}
	public void surfaceDestroyed(android.view.SurfaceHolder holder)
	{
		if (currentSurfaceHolder == holder) currentSurfaceHolder = null;
		detachSurface();
	}
''';

SHOW_QUIT = '''\t// Called by native code on errors / normal engine exit. Never terminate the OAgin process.\n\tpublic void showMessageAndQuit(String errormessage)\n\t{\n\t\tfinal String message = errormessage == null ? "" : errormessage.trim();\n\t\trunOnUiThread(() -> {\n\t\t\tif (isFinishing()) return;\n\t\t\tif (message.isEmpty())\n\t\t\t{\n\t\t\t\tfinish();\n\t\t\t\treturn;\n\t\t\t}\n\t\t\tnew android.app.AlertDialog.Builder(this)\n\t\t\t\t\t.setTitle("FTEQW error")\n\t\t\t\t\t.setMessage(message)\n\t\t\t\t\t.setCancelable(false)\n\t\t\t\t\t.setPositiveButton(android.R.string.ok, (dialog, which) -> finish())\n\t\t\t\t\t.show();\n\t\t});\n\t}\n'''


def patch(text: str) -> str:
    if "OAgin FTEQW lifecycle hardening" in text:
        return text
    # The renderer must own a dedicated SurfaceView, not the Activity window surface.
    # Window.takeSurface() stops the normal View hierarchy from drawing into the
    # Activity surface, which leaves the OAgin touch HUD invisible despite receiving input.
    view_anchor = "static class NativeContentView extends android.view.View"
    view_replacement = "static class NativeContentView extends android.view.SurfaceView"
    if view_anchor in text:
        text, view_count = text.replace(view_anchor, view_replacement, 1), 1
    elif view_replacement in text:
        view_count = 1
    else:
        raise ValueError("Could not find the reviewed FTEQW NativeContentView declaration.")
    if "getWindow().takeSurface(this)" in text and "OAgin FTEQW lifecycle hardening" in text:
        raise ValueError("Refusing to re-harden an already OAgin-patched Activity with a window-owned Surface.")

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
