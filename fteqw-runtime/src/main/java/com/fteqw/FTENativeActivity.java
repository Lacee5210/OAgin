// OAgin FTEQW lifecycle hardening: UI-process isolation, surface pause/resume and native shutdown.
// OAgin integration patch (2026-11-20): runtime path hand-off and null-safe launch intent. Not submitted upstream.
package com.fteqw;
import android.os.Handler;
import android.os.Looper;
import android.view.inputmethod.InputMethodManager;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.InputDevice;
import android.view.WindowManager;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import com.oagin.touchcontrols.OaginTouchControlsView;

public class FTENativeActivity extends android.app.Activity implements android.view.SurfaceHolder.Callback2, android.view.ViewTreeObserver.OnGlobalLayoutListener
{
	//Native functions and stuff
	private native boolean startup(String externalDataPath, String libraryPath);
	private native void openfile(String url);
	private native void surfacechange(boolean teardown, boolean restart, android.view.SurfaceHolder holder, android.view.Surface surface);
	private native void shutdown();

	private static native void keypress(int devid, boolean down, int androidkey, int unicode);
	private static native void mousepress(int devid, int buttonbits);
	private static native void motion(int devid, int action, float x, float y, float z, float size);
	private static native boolean wantrelative();
	private static native void axis(int devid, int axisid, float value);
	private boolean nativeStarted;
	private boolean nativeShutdown;
	private boolean activityResumed;
	private boolean surfaceReady;
	private android.view.SurfaceHolder currentSurfaceHolder;
	private String pendingGameId = "";
	private String pendingRuntimeDirectory;
	private String pendingNativeLibraryDirectory;
	private android.content.Intent pendingLaunchIntent;
	private int currentSurfaceWidth;
	private int currentSurfaceHeight;
	private boolean nativeStartupAttempted;
	private boolean landscapeWaitLogged;

//	private static native void oncreate(String bindir, String basedir, byte[] savedstate);
static class NativeContentView extends android.view.SurfaceView
	{
		FTENativeActivity mActivity;
		public NativeContentView(android.content.Context context)
		{
			super(context);
		}
		public NativeContentView(android.content.Context context, android.util.AttributeSet attrs)
		{
			super(context, attrs);
		}
	}
	private NativeContentView mNativeContentView;
	private OaginTouchControlsView touchControls;
	private final Handler touchModeHandler = new Handler(Looper.getMainLooper());
	private boolean touchModeStateKnown;
	private boolean touchHudLayoutLogged;
	private boolean lastTouchGameplayMode;
	private final Runnable touchModeSync = new Runnable() {
		@Override public void run() {
			if (!nativeStarted || nativeShutdown || !activityResumed || touchControls == null) return;
			try {
				boolean gameplay = wantrelative();
				touchControls.setGameplayMode(gameplay);
				if (!touchModeStateKnown || lastTouchGameplayMode != gameplay) {
					touchModeStateKnown = true;
					lastTouchGameplayMode = gameplay;
					FteqwDiagnostics.info(FTENativeActivity.this, "FTEQW_TOUCH_HUD_MODE",
							"gameplay=" + gameplay + " surfaceReady=" + surfaceReady);
				}
			} catch (UnsatisfiedLinkError error) {
				android.util.Log.w("FTEDroid", "FTEQW relative-mouse state is temporarily unavailable", error);
			}
			touchModeHandler.postDelayed(this, 150L);
		}
	};

	// onResume can happen before the final landscape Surface exists. In that case
	// nativeStarted is still false and there is no polling callback to restart later.
	// Start (or restart) the native gameplay-state poll after the deferred startup.
	private void startTouchModeSync(String source) {
		if (!nativeStarted || nativeShutdown || !activityResumed || touchControls == null) return;
		touchModeHandler.removeCallbacks(touchModeSync);
		FteqwDiagnostics.info(this, "FTEQW_TOUCH_HUD_SYNC_STARTED",
				"source=" + source + " surfaceReady=" + surfaceReady);
		touchModeHandler.post(touchModeSync);
	}

//SurfaceHolder.Callback2 methods
	public void surfaceRedrawNeeded(android.view.SurfaceHolder holder)
	{
	}
	public void surfaceCreated(android.view.SurfaceHolder holder)
	{
		currentSurfaceHolder = holder;
		FteqwDiagnostics.info(this, "FTEQW_SURFACE_CREATED", "pid=" + android.os.Process.myPid());
	}
	public void surfaceChanged(android.view.SurfaceHolder holder, int format, int width, int height)
	{
		currentSurfaceHolder = holder;
		currentSurfaceWidth = width;
		currentSurfaceHeight = height;
		android.graphics.Rect frame = holder.getSurfaceFrame();
		int rotation = getWindowManager().getDefaultDisplay().getRotation();
		int configOrientation = getResources().getConfiguration().orientation;
		FteqwDiagnostics.info(this, "FTEQW_SURFACE_CHANGED", "width=" + width + " height=" + height
				+ " frame=" + (frame == null ? "unknown" : frame.width() + "x" + frame.height())
				+ " format=" + format + " displayRotation=" + rotation
				+ " configOrientation=" + configOrientation
				+ " requestedOrientation=" + getRequestedOrientation()
				+ " nativeStarted=" + nativeStarted + " resumed=" + activityResumed);
		maybeStartNativeOnLandscapeSurface(holder, width, height, "surface-changed");
	}
	public void surfaceDestroyed(android.view.SurfaceHolder holder)
	{
		if (currentSurfaceHolder == holder) currentSurfaceHolder = null;
		FteqwDiagnostics.info(this, "FTEQW_SURFACE_DESTROYED", "nativeStarted=" + nativeStarted + " surfaceReady=" + surfaceReady);
		detachSurface();
	}

//OnGlobalLayoutListener methods
    public void onGlobalLayout()
	{
/*		mNativeContentView.getLocationInWindow(mLocation);
		int w = mNativeContentView.getWidth();
		int h = mNativeContentView.getHeight();
		if (mLocation[0] != mLastContentX || mLocation[1] != mLastContentY || w != mLastContentWidth || h != mLastContentHeight)
		{
			mLastContentX = mLocation[0];
			mLastContentY = mLocation[1];
			mLastContentWidth = w;
			mLastContentHeight = h;
			if (!mDestroyed) {
				onContentRectChangedNative(mNativeHandle, mLastContentX,
						mLastContentY, mLastContentWidth, mLastContentHeight);
			}
		}
*/	}

//Activity methods
	@Override
	protected void onCreate(android.os.Bundle savedInstanceState)
	{
		super.onCreate(savedInstanceState);
		forceLandscapeOrientation("activity-create", "manifest");
		FteqwDiagnostics.info(this, "FTEQW_ACTIVITY_CREATE_BEGIN", "pid=" + android.os.Process.myPid() + " taskId=" + getTaskId());
		getWindow().setSoftInputMode(
				WindowManager.LayoutParams.SOFT_INPUT_STATE_UNSPECIFIED
				| WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
		mNativeContentView = new NativeContentView(this);
		mNativeContentView.mActivity = this;
		// Use a dedicated SurfaceView so Android can composite the OAgin HUD in
		// the normal View hierarchy above the native game surface.
		mNativeContentView.setZOrderOnTop(false);
		mNativeContentView.getHolder().setFormat(android.graphics.PixelFormat.RGB_565);
		mNativeContentView.getHolder().addCallback(this);
		FrameLayout contentRoot = new FrameLayout(this);
		contentRoot.addView(mNativeContentView, new FrameLayout.LayoutParams(
				ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
		touchControls = createTouchControls();
		touchControls.setVisibility(android.view.View.VISIBLE);
		touchControls.setAlpha(1.0f);
		touchControls.setGameplayMode(false);
		contentRoot.addView(touchControls, new FrameLayout.LayoutParams(
				ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
		touchControls.bringToFront();
		setContentView(contentRoot);
		FteqwDiagnostics.info(this, "FTEQW_RENDER_SURFACE_HOST",
				"host=SurfaceView zOrderOnTop=false hudLayer=ViewHierarchyAboveSurface");
		touchControls.addOnLayoutChangeListener((view, left, top, right, bottom,
				oldLeft, oldTop, oldRight, oldBottom) -> {
			if (!touchHudLayoutLogged && right > left && bottom > top) {
				touchHudLayoutLogged = true;
				FteqwDiagnostics.info(this, "FTEQW_TOUCH_HUD_LAYOUT",
						"bounds=" + (right - left) + "x" + (bottom - top)
						+ " attached=" + view.isAttachedToWindow()
						+ " shown=" + view.isShown() + " alpha=" + view.getAlpha());
			}
		});
		mNativeContentView.requestFocus();
		mNativeContentView.getViewTreeObserver().addOnGlobalLayoutListener(this);

		pendingLaunchIntent = getIntent();
		pendingGameId = pendingLaunchIntent == null ? "" : pendingLaunchIntent.getStringExtra("oagin.fteqw.game_id");
		if (pendingGameId == null) pendingGameId = "";
		String runtimeDirectory = pendingLaunchIntent == null ? null
				: pendingLaunchIntent.getStringExtra("oagin.fteqw.runtime_directory");
		pendingNativeLibraryDirectory = getNativeLibraryDirectory();
		java.io.File nativeLibrary = pendingNativeLibraryDirectory == null ? null
				: new java.io.File(pendingNativeLibraryDirectory, System.mapLibraryName("ftedroid"));
		FteqwDiagnostics.info(this, "OAGIN_FTEQW_ACTIVITY_START", "gameId=" + pendingGameId
				+ " runtimeDirectoryPresent=" + (runtimeDirectory != null)
				+ " nativeLibraryDirectory=" + pendingNativeLibraryDirectory
				+ " nativeLibraryExists=" + (nativeLibrary != null && nativeLibrary.isFile())
				+ " nativeLibraryBytes=" + (nativeLibrary != null && nativeLibrary.isFile() ? nativeLibrary.length() : -1));
		try
		{
			if (runtimeDirectory == null || runtimeDirectory.trim().isEmpty())
				throw new IllegalStateException("OAgin did not provide a private FTEQW runtime directory.");
			java.io.File runtimeRoot = new java.io.File(runtimeDirectory).getCanonicalFile();
			java.io.File privateRoot = getFilesDir().getCanonicalFile();
			String privatePrefix = privateRoot.getPath() + java.io.File.separator;
			if (!runtimeRoot.getPath().startsWith(privatePrefix) || !runtimeRoot.isDirectory())
				throw new SecurityException("FTEQW runtime data must be inside OAgin private storage.");
			pendingRuntimeDirectory = runtimeRoot.getAbsolutePath();
			FteqwDiagnostics.info(this, "FTEQW_NATIVE_START_DEFERRED",
					"gameId=" + pendingGameId + " reason=waiting-for-stable-landscape-surface");
			FteqwDiagnostics.info(this, "FTEQW_ACTIVITY_CREATE_COMPLETE",
					"gameId=" + pendingGameId + " nativeStarted=false nativeStartDeferred=true");
		}
		catch (java.io.IOException | RuntimeException failure)
		{
			FteqwDiagnostics.error(this, "FTEQW_STARTUP_FAILED", "gameId=" + pendingGameId, failure);
			android.widget.Toast.makeText(this, "FTEQW could not start: " + failure.getMessage(), android.widget.Toast.LENGTH_LONG).show();
			finish();
		}
	}

	private void maybeStartNativeOnLandscapeSurface(android.view.SurfaceHolder holder,
			int width, int height, String source)
	{
		if (nativeStarted && !nativeShutdown)
		{
			attachSurfaceIfReady(holder);
			return;
		}
		if (nativeShutdown || nativeStartupAttempted || !activityResumed || isFinishing()) return;
		android.view.Surface surface = holder == null ? null : holder.getSurface();
		if (surface == null || !surface.isValid()) return;

		int configOrientation = getResources().getConfiguration().orientation;
		if (width <= height
				|| configOrientation != android.content.res.Configuration.ORIENTATION_LANDSCAPE)
		{
			if (!landscapeWaitLogged)
			{
				landscapeWaitLogged = true;
				FteqwDiagnostics.info(this, "FTEQW_WAITING_FOR_LANDSCAPE_SURFACE",
						"source=" + source + " width=" + width + " height=" + height
						+ " configOrientation=" + configOrientation
						+ " requestedOrientation=" + getRequestedOrientation());
			}
			return;
		}

		nativeStartupAttempted = true;
		landscapeWaitLogged = false;
		try
		{
			if (pendingNativeLibraryDirectory == null || pendingNativeLibraryDirectory.trim().isEmpty())
				throw new IllegalStateException("FTEQW native library directory is unavailable.");
			java.io.File nativeLibrary = new java.io.File(
					pendingNativeLibraryDirectory, System.mapLibraryName("ftedroid"));
			if (!nativeLibrary.isFile() || nativeLibrary.length() <= 0)
				throw new IllegalStateException("FTEQW native library is missing from the installed APK.");

			FteqwDiagnostics.info(this, "FTEQW_LANDSCAPE_SURFACE_READY",
					"source=" + source + " width=" + width + " height=" + height
					+ " configOrientation=" + configOrientation
					+ " displayRotation=" + getWindowManager().getDefaultDisplay().getRotation());
			FteqwDiagnostics.info(this, "OAGIN_FTEQW_LIBRARY_LOAD_BEGIN",
					"gameId=" + pendingGameId + " library=ftedroid after-landscape-surface");
			System.loadLibrary("ftedroid");
			FteqwDiagnostics.info(this, "OAGIN_FTEQW_LIBRARY_LOADED", "gameId=" + pendingGameId);
			FteqwDiagnostics.info(this, "OAGIN_FTEQW_NATIVE_START_BEGIN",
					"gameId=" + pendingGameId + " dataRoot=" + pendingRuntimeDirectory
					+ " libraryDirectory=" + pendingNativeLibraryDirectory
					+ " surface=" + width + "x" + height);
			boolean started = startup(pendingRuntimeDirectory, pendingNativeLibraryDirectory);
			FteqwDiagnostics.info(this, "OAGIN_FTEQW_NATIVE_START_RESULT",
					"gameId=" + pendingGameId + " started=" + started);
			if (!started) throw new IllegalStateException("FTEQW native engine initialization failed.");
			nativeStarted = true;
			FteqwDiagnostics.info(this, "OAGIN_FTEQW_NATIVE_READY",
					"gameId=" + pendingGameId + " initialSurface=" + width + "x" + height);
			handleIntent(pendingLaunchIntent);
			attachSurfaceIfReady(holder);
			startTouchModeSync("native-start-success");
			FteqwDiagnostics.info(this, "FTEQW_NATIVE_SURFACE_ATTACHED",
					"gameId=" + pendingGameId + " width=" + width + " height=" + height);
		}
		catch (RuntimeException | LinkageError failure)
		{
			FteqwDiagnostics.error(this, "FTEQW_STARTUP_FAILED", "gameId=" + pendingGameId, failure);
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
		FteqwDiagnostics.info(this, "FTEQW_ACTIVITY_RESUMED", "nativeStarted=" + nativeStarted + " surfaceReady=" + surfaceReady
				+ " surface=" + currentSurfaceWidth + "x" + currentSurfaceHeight);
		maybeStartNativeOnLandscapeSurface(currentSurfaceHolder, currentSurfaceWidth, currentSurfaceHeight, "activity-resume");
		startTouchModeSync("activity-resume");
	}

	@Override
	protected void onPause()
	{
		touchModeHandler.removeCallbacks(touchModeSync);
		FteqwDiagnostics.info(this, "FTEQW_ACTIVITY_PAUSED", "nativeStarted=" + nativeStarted + " surfaceReady=" + surfaceReady);
		touchModeStateKnown = false;
		if (touchControls != null) {
			touchControls.setGameplayMode(false);
			touchControls.releaseAll();
		}
		activityResumed = false;
		detachSurface();
		super.onPause();
	}

	@Override
	protected void onDestroy()
	{
		touchModeHandler.removeCallbacks(touchModeSync);
		FteqwDiagnostics.info(this, "FTEQW_ACTIVITY_DESTROYED", "nativeStarted=" + nativeStarted + " nativeShutdown=" + nativeShutdown);
		if (touchControls != null) touchControls.releaseAll();
		touchControls = null;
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

	//random helpers
	private void handleIntent(android.content.Intent intent)
	{
		// OAgin stages external SAF documents before launch; a normal launch has no VIEW URI.
		// Avoid passing a null jstring to JNI and avoid Java String identity comparisons.
		if (intent == null || intent.getDataString() == null)
			return;
		openfile(intent.getDataString());
	}
	private static String getAbsolutePath(java.io.File file)
	{
		return (file != null) ? file.getAbsolutePath() : null;
	}
	public String getNativeLibraryDirectory()
	{
		android.content.Context context = getApplicationContext();
		int sdk_level = android.os.Build.VERSION.SDK_INT;
		if (sdk_level >= android.os.Build.VERSION_CODES.GINGERBREAD)
		{
			try
			{
				String secondary = (String) android.content.pm.ApplicationInfo.class.getField("nativeLibraryDir").get(context.getApplicationInfo());
				return secondary;
			}
			catch (Exception e)
			{
				e.printStackTrace();
			}
			return null;
		}
		if (sdk_level >= android.os.Build.VERSION_CODES.DONUT)
			return context.getApplicationInfo().dataDir + "/lib";
		return "/data/data/" + context.getPackageName() + "/lib";
	}

	// Called by native code on errors / normal engine exit. Never terminate the OAgin process.
	public void showMessageAndQuit(String errormessage)
	{
		final String message = errormessage == null ? "" : errormessage.trim();
		FteqwDiagnostics.error(this, "OAGIN_FTEQW_NATIVE_MESSAGE", message, null);
		runOnUiThread(() -> {
			if (isFinishing()) return;
			if (message.isEmpty())
			{
				finish();
				return;
			}
			new android.app.AlertDialog.Builder(this)
					.setTitle("FTEQW error")
					.setMessage(message)
					.setCancelable(false)
					.setPositiveButton(android.R.string.ok, (dialog, which) -> finish())
					.show();
		});
	}

	public void updateScreenKeepOn(final boolean keepon)
	{
		final android.app.Activity act = this;
		runOnUiThread(new Runnable()
		{
			public void run()
			{
				if (keepon)
					act.getWindow().setFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON, WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
				else
					act.getWindow().setFlags(0, WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
			}
		});
	}


	//called by C code to set orientation.
	private void forceLandscapeOrientation(String requested, String source)
	{
		final int enforced = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE;
		int rotation = getWindowManager().getDefaultDisplay().getRotation();
		int current = getRequestedOrientation();
		FteqwDiagnostics.info(this, "FTEQW_ORIENTATION_ENFORCED",
				"source=" + source + " nativeRequested=" + requested
						+ " previousRequestedOrientation=" + current
						+ " enforcedOrientation=" + enforced
						+ " displayRotation=" + rotation
						+ " configOrientation=" + getResources().getConfiguration().orientation);
		if (current != enforced) setRequestedOrientation(enforced);
	}

	// Quake's Android video/input coordinate system is landscape-only in OAgin.
	// Older archived FTE configs may contain sys_orientation=portrait; allowing
	// that CVar to rotate only the Activity can leave the EGL/game viewport sideways.
	public void updateOrientation(String orientation)
	{
		final String requested = orientation == null ? "unknown" : orientation.trim();
		runOnUiThread(() -> forceLandscapeOrientation(requested, "native-sys_orientation"));
	}



	//keyboard stuff, called from C.
	public void showKeyboard(int softkeyflags)
	{	//needed because the ndk's ANativeActivity_showSoftInput is defective
		final android.app.Activity act = this;
		final int flags = softkeyflags;
		runOnUiThread(new Runnable()
		{
			public void run()
			{
				if (flags != 0)
				{
					InputMethodManager imm = (InputMethodManager)getSystemService(android.content.Context.INPUT_METHOD_SERVICE);
					imm.showSoftInput(act.getWindow().getDecorView(), InputMethodManager.SHOW_FORCED);
				}
				else
				{
					InputMethodManager imm = (InputMethodManager)getSystemService(android.content.Context.INPUT_METHOD_SERVICE);
					imm.hideSoftInputFromWindow(act.getWindow().getDecorView().getWindowToken(), 0);
				}
			}
		});
	}

	@Override
	public boolean dispatchKeyEvent(KeyEvent event)
	{	//needed because AKeyEvent_getUnicode is missing completely.
		int act = event.getAction();
		if (!nativeStarted || nativeShutdown) return super.dispatchKeyEvent(event);
		if (act == KeyEvent.ACTION_DOWN)
		{
			int metastate = event.getMetaState();
			int unichar = event.getUnicodeChar(metastate);
			if (unichar == 0)
				unichar = event.getUnicodeChar();
			if (unichar == 0)
				unichar = event.getDisplayLabel();

			keypress(event.getDeviceId(), true, event.getKeyCode(), unichar);
			return true;
		}
		else if (act == KeyEvent.ACTION_UP)
		{
			keypress(event.getDeviceId(), false, event.getKeyCode(), 0);
			return true;
		}
		else
			android.util.Log.i("FTEDroid", "other type of event");
		//ignore ACTION_MULTIPLE or whatever it is, apparently its deprecated anyway.

		return super.dispatchKeyEvent(event);
	}

	private static boolean canrelative;
	private static int AXIS_RELATIVE_X;//MotionEvent 24
	private static int AXIS_RELATIVE_Y;//MotionEvent 24
	private static java.lang.reflect.Method MotionEvent_getAxisValueP; //MotionEvent 12
	private static int SOURCE_MOUSE = 0x00002002;	//InputDevice 9
	//private static int SOURCE_STYLUS = 0x00004002;	//InputDevice 14
	//private static int SOURCE_STYLUS = 0x00004002;	//InputDevice 14
	private static int SOURCE_MOUSE_RELATIVE = 0x00020004;	//InputDevice 26
	private static boolean canbuttons;
	private static java.lang.reflect.Method MotionEvent_getButtonState; //MotionEvent 14

	private static boolean canjoystick;
	private static java.lang.reflect.Method MotionEvent_getAxisValueJ;
	private static java.lang.reflect.Method InputDevice_getMotionRange;
	private static int SOURCE_JOYSTICK = 0x01000010; //InputDevice 12
	private static int SOURCE_GAMEPAD = 0x00000401; //InputDevice 12
	private static int AXIS_X;
	private static int AXIS_Y;
	private static int AXIS_LTRIGGER;
	private static int AXIS_Z;
	private static int AXIS_RZ;
	private static int AXIS_RTRIGGER;
	static
	{
		//if (android.os.Build.VERSION.SDK_INT >= 12)
		try
		{
			MotionEvent_getAxisValueP = MotionEvent.class.getMethod("getAxisValue", int.class, int.class); //api12
			java.lang.reflect.Field relX = MotionEvent.class.getField("AXIS_RELATIVE_X");	//api24ish
			java.lang.reflect.Field relY = MotionEvent.class.getField("AXIS_RELATIVE_Y");	//api24ish
			AXIS_RELATIVE_X = (Integer)relX.get(null);
			AXIS_RELATIVE_Y = (Integer)relY.get(null);
//			SOURCE_MOUSE = (Integer)InputDevice.class.getField("SOURCE_MOUSE").get(null);
//			SOURCE_MOUSE_RELATIVE = (Integer)InputDevice.class.getField("SOURCE_MOUSE_RELATIVE").get(null);
			canrelative = true;	//yay, no exceptions.
			android.util.Log.i("FTEDroid", "relative mouse supported");

			MotionEvent_getButtonState = MotionEvent.class.getMethod("getButtonState");		//api14ish
			canbuttons = true;
			android.util.Log.i("FTEDroid", "mouse buttons supported");
		} catch(Exception e) {
			canrelative = false;
			android.util.Log.i("FTEDroid", "relative mouse not supported");
		}
		try
		{
			MotionEvent_getAxisValueJ = MotionEvent.class.getMethod("getAxisValue", int.class); //api12
			InputDevice_getMotionRange = InputDevice.class.getMethod("getMotionRange", int.class); //api12
			AXIS_X = (Integer)MotionEvent.class.getField("AXIS_X").get(null);
			AXIS_Y = (Integer)MotionEvent.class.getField("AXIS_Y").get(null);
			AXIS_LTRIGGER = (Integer)MotionEvent.class.getField("AXIS_LTRIGGER").get(null);
			AXIS_Z = (Integer)MotionEvent.class.getField("AXIS_Z").get(null);
			AXIS_RZ = (Integer)MotionEvent.class.getField("AXIS_RZ").get(null);
			AXIS_RTRIGGER = (Integer)MotionEvent.class.getField("AXIS_RTRIGGER").get(null);
//			SOURCE_JOYSTICK = (Integer)InputDevice.class.getField("SOURCE_JOYSTICK").get(null);
//			SOURCE_GAMEPAD = (Integer)InputDevice.class.getField("SOURCE_GAMEPAD").get(null);
			canjoystick = true;
			android.util.Log.i("FTEDroid", "gamepad supported");
		} catch(Exception e) {
			canjoystick = false;
			android.util.Log.i("FTEDroid", "gamepad not supported");
		}
	}
	private static void handleJoystickAxis(MotionEvent event, InputDevice dev, int aaxis, int qaxis)
	{
		try
		{
			final InputDevice.MotionRange range = (InputDevice.MotionRange)InputDevice_getMotionRange.invoke(dev, aaxis, event.getSource());
			if (range != null)
			{
				final float flat = range.getFlat();
				float v = (Float)MotionEvent_getAxisValueJ.invoke(event, aaxis, 0);
				if (Math.abs(v) < flat)
					v = 0;	//read as 0 if its within the deadzone.
				axis(event.getDeviceId(), qaxis, v);
			}
		}
		catch(Exception e)
		{
		}
	}

	private OaginTouchControlsView createTouchControls()
	{
		OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
		config.profileId = "fteqw";
		config.forwardKey = KeyEvent.KEYCODE_W;
		config.backwardKey = KeyEvent.KEYCODE_S;
		config.leftKey = KeyEvent.KEYCODE_A;
		config.rightKey = KeyEvent.KEYCODE_D;
		config.jumpKey = KeyEvent.KEYCODE_SPACE;
		config.crouchKey = KeyEvent.KEYCODE_C;
		config.reloadKey = KeyEvent.KEYCODE_R;
		config.useKey = KeyEvent.KEYCODE_E;
		config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
		config.menuKey = KeyEvent.KEYCODE_ESCAPE;
		config.fireMouseMask = 1;
		config.aimMouseMask = 2;
		config.sensitivity = 1.2f;
		return new OaginTouchControlsView(this, config, new OaginTouchControlsView.InputSink() {
			@Override public void keyDown(int keyCode) {
				if (nativeStarted && !nativeShutdown) keypress(0, true, keyCode, unicodeForKeyCode(keyCode));
			}
			@Override public void keyUp(int keyCode) {
				if (nativeStarted && !nativeShutdown) keypress(0, false, keyCode, 0);
			}
			private int currentMouseButtons;
			@Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
				// The HUD can emit an initial release/reset during Activity creation, before JNI startup.
				if (!nativeStarted || nativeShutdown) return;
				boolean gameplay = wantrelative();
				if (gameplay) {
					if (relative && action == MotionEvent.ACTION_MOVE) {
						motion(0, 1, x, y, 0, 0);
						return;
					}
					if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_UP
							|| action == MotionEvent.ACTION_CANCEL) {
						currentMouseButtons = buttonState;
						mousepress(0, currentMouseButtons);
					}
				} else {
					if (action == MotionEvent.ACTION_MOVE && !relative) {
						motion(0, 0, x, y, 0, 0);
					} else if (action == MotionEvent.ACTION_DOWN) {
						motion(0, 2, x, y, 0, 0);
					} else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
						motion(0, 3, x, y, 0, 0);
					}
				}
			}
			@Override public void movement(float x, float y) {
				// OaginTouchControlsView.releaseAll() calls movement(0, 0) when
				// setGameplayMode(false) runs during onCreate. Never cross JNI until
				// startup() has returned true.
				if (!nativeStarted || nativeShutdown) return;
				axis(0, 0, x);
				axis(0, 1, y);
			}
		}) {
			private boolean gameplayVisible;
			private boolean gameplayDrawLogged;

			@Override public void setGameplayMode(boolean enabled) {
				if (enabled && !gameplayVisible) gameplayDrawLogged = false;
				gameplayVisible = enabled;
				super.setGameplayMode(enabled);
			}

			@Override protected void onDraw(android.graphics.Canvas canvas) {
				super.onDraw(canvas);
				if (gameplayVisible && !gameplayDrawLogged && isShown()
						&& getWidth() > 0 && getHeight() > 0) {
					gameplayDrawLogged = true;
					FteqwDiagnostics.info(FTENativeActivity.this, "FTEQW_TOUCH_HUD_DRAWN",
							"bounds=" + getWidth() + "x" + getHeight()
							+ " shown=" + isShown() + " alpha=" + getAlpha());
				}
			}
		};
	}

	private static int unicodeForKeyCode(int keyCode)
	{
		if (keyCode >= KeyEvent.KEYCODE_A && keyCode <= KeyEvent.KEYCODE_Z) {
			return 'a' + keyCode - KeyEvent.KEYCODE_A;
		}
		if (keyCode >= KeyEvent.KEYCODE_0 && keyCode <= KeyEvent.KEYCODE_9) {
			return '0' + keyCode - KeyEvent.KEYCODE_0;
		}
		if (keyCode == KeyEvent.KEYCODE_SPACE) return ' ';
		return 0;
	}

	private boolean motionEvent(MotionEvent event)
	{
		if (!nativeStarted || nativeShutdown) return false;
		int id;
		float x, y, size;
		final int act = event.getAction();
		final int src = event.getSource();

		//handle gamepad axis
		if ((event.getSource() & (SOURCE_GAMEPAD|SOURCE_JOYSTICK))!=0 && event.getAction() == MotionEvent.ACTION_MOVE)
		{
			InputDevice dev = event.getDevice();
			handleJoystickAxis(event, dev, AXIS_X, 0);
			handleJoystickAxis(event, dev, AXIS_Y, 1);
			handleJoystickAxis(event, dev, AXIS_LTRIGGER, 2);
			
			handleJoystickAxis(event, dev, AXIS_Z, 3);
			handleJoystickAxis(event, dev, AXIS_RZ, 4);
			handleJoystickAxis(event, dev, AXIS_RTRIGGER, 5);

			return true;
		}

		final int pointerCount = event.getPointerCount();
		int i;
		for (i = 0; i < pointerCount; i++)
		{
			if (canrelative && src == SOURCE_MOUSE && wantrelative())
			{
				try
				{
					x = (Float)MotionEvent_getAxisValueP.invoke(event, AXIS_RELATIVE_X, i);
					y = (Float)MotionEvent_getAxisValueP.invoke(event, AXIS_RELATIVE_Y, i);
					motion(event.getPointerId(i), 1, x, y, 0, event.getSize(i));
				}
				catch(Exception e)
				{
					android.util.Log.i("FTEDroid", "exception using relative mouse");
					canrelative=false;
				}
			}
			else
			{
				motion(event.getPointerId(i), 0, event.getX(i), event.getY(i), 0, event.getSize(i));
			}
		}

		switch(act & event.ACTION_MASK)
		{
		case MotionEvent.ACTION_DOWN:
		case MotionEvent.ACTION_POINTER_DOWN:
			id = ((act&event.ACTION_POINTER_ID_MASK) >> event.ACTION_POINTER_ID_SHIFT);
			x = event.getX(id);
			y = event.getY(id);
			size = event.getSize(id);
			id = event.getPointerId(id);
			if (canbuttons && src == SOURCE_MOUSE)
			{
				try {mousepress(id, (Integer)MotionEvent_getButtonState.invoke(event));}
				catch(Exception e){}
			}
			else
				motion(id, 2, x, y, 0, size);
			break;
		case MotionEvent.ACTION_UP:
		case MotionEvent.ACTION_POINTER_UP:
			id = ((act&event.ACTION_POINTER_ID_MASK) >> event.ACTION_POINTER_ID_SHIFT);
			x = event.getX(id);
			y = event.getY(id);
			size = event.getSize(id);
			id = event.getPointerId(id);
			if (canbuttons && event.getSource() == SOURCE_MOUSE)
			{
				try {mousepress(id, (Integer)MotionEvent_getButtonState.invoke(event));}
				catch(Exception e){}
			}
			else
				motion(id, 3, x, y, 0, size);
			break;
		case MotionEvent.ACTION_MOVE:
			break;
		default:
			return false;
		}
		return true;
	}

	@Override
	public boolean dispatchTouchEvent(MotionEvent event)
	{
		// The shared HUD consumes direct touchscreen input; hardware mouse/pen
		// events continue through the upstream FTEQW input path unchanged.
		if (touchControls != null
				&& (event.getSource() & InputDevice.SOURCE_TOUCHSCREEN) == InputDevice.SOURCE_TOUCHSCREEN
				&& touchControls.dispatchTouchEvent(event)) {
			return true;
		}
		return motionEvent(event);
	}
//	@Override
	public boolean dispatchGenericMotionEvent(MotionEvent event)
	{	//works even when mouse is not pressed
		return motionEvent(event);
	}


	//launching stuff
	private static native int unicodeKeyPress(int unicode);
	@Override
	protected void onNewIntent(android.content.Intent intent)
	{
		handleIntent(intent);
		super.onNewIntent(intent);
	}
}

