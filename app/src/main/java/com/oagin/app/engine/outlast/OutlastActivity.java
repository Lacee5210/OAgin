package com.oagin.app.engine.outlast;

import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.RelativeLayout;
import android.widget.TextView;

import com.oagin.outlast.sdl.SDLActivity;
import com.oagin.app.cores.EngineCoreInstaller;
import com.oagin.app.cores.EngineCoreLoader;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.IOException;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** OAgin-isolated SDL host for the independently installed Outlast Linux ARM64 Core. */
public class OutlastActivity extends SDLActivity {
    // SDL2 scancodes matching Outlast's default keyboard bindings
    private static final int SC_W = 26;
    private static final int SC_A = 4;
    private static final int SC_S = 22;
    private static final int SC_D = 7;
    private static final int SC_E = 8;
    private static final int SC_F = 9;
    private static final int SC_R = 21;
    private static final int SC_SPACE = 44;
    private static final int SC_LSHIFT = 225;
    private static final int SC_LCTRL = 224;
    private static final int SC_ESC = 41;

    static native void nativeSetAssetManager(android.content.res.AssetManager mgr);
    static native void nativeInjectKey(int scancode, boolean down);
    static native void nativeInjectMouseRel(int dx, int dy);
    static native void nativeInjectMouseButton(int button, boolean down);

    private File gameRoot;
    private File userRoot;
    private String mainLibraryPath;

    private int renderW = 1280;
    private int renderH = 720;
    private String aspectMode = "auto";
    private int layoutW = 0, layoutH = 0;
    private boolean skipMovies = false;
    private boolean showTouch = true;
    private boolean touchOverlayVisible = false;
    private static volatile java.lang.ref.WeakReference<OutlastActivity> activeActivity =
            new java.lang.ref.WeakReference<>(null);
    private boolean sdlRelativeMouseMode = true;
    private boolean sdlCursorVisible;
    private RelativeLayout touchOverlayRoot;
    private View stickKnob;

    private final boolean[] stickKeys = new boolean[4]; // W, A, S, D
    private final Set<Integer> pressedOverlayKeys = new HashSet<>();
    private final Set<Integer> pressedOverlayMouseButtons = new HashSet<>();

    @Override protected String[] getLibraries() {
        // EngineCoreLoader loads both the private, namespaced SDL2 library and the engine entry point.
        return new String[0];
    }

    @Override public void loadLibraries() {
        try {
            EngineCoreInstaller.InstalledCore core = EngineCoreLoader.load(
                    getApplicationContext(), OutlastRuntimeSpec.ENGINE_ID);
            JSONArray libraries = core.metadata.optJSONArray("libraries");
            if (libraries == null) throw new IOException("Outlast Core has no installed library inventory.");
            File payload = new File(core.versionDirectory, "payload").getCanonicalFile();
            for (int i = 0; i < libraries.length(); i++) {
                JSONObject item = libraries.optJSONObject(i);
                if (item == null || !"liboutlast.so".equals(item.optString("name", ""))) continue;
                String relative = item.optString("path", "");
                if (relative.isEmpty() || relative.startsWith("/") || relative.indexOf('\\') >= 0
                        || relative.contains("../") || relative.equals("..")) {
                    throw new IOException("Outlast Core entry-point path is invalid.");
                }
                File library = new File(payload, relative).getCanonicalFile();
                if (!library.getPath().startsWith(payload.getPath() + File.separator)
                        || !library.isFile() || library.length() <= 0L) {
                    throw new IOException("Outlast Core entry point is missing or unsafe.");
                }
                mainLibraryPath = library.getAbsolutePath();
                break;
            }
            if (mainLibraryPath == null) throw new IOException("Outlast Core is missing liboutlast.so.");
        } catch (Exception error) {
            UnsatisfiedLinkError failure = new UnsatisfiedLinkError(
                    "Could not load the installed Outlast Core: " + error.getMessage());
            failure.initCause(error);
            throw failure;
        }
    }

    @Override protected String getMainSharedObject() {
        if (mainLibraryPath == null) throw new IllegalStateException("Outlast Core entry point has not been loaded.");
        return mainLibraryPath;
    }

    @Override protected String[] getArguments() {
        List<String> args = new ArrayList<>();
        if (gameRoot == null || userRoot == null) throw new IllegalStateException("Outlast game/user directories are missing.");
        args.add(gameRoot.getAbsolutePath());
        args.add(userRoot.getAbsolutePath());
        args.add("-resx=" + renderW);
        args.add("-resy=" + renderH);
        if (skipMovies) args.add("-nostartupmovies");
        return args.toArray(new String[0]);
    }

    private int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        activeActivity = new java.lang.ref.WeakReference<>(this);
        android.content.Intent launch = getIntent();
        if (launch == null) throw new IllegalStateException("Outlast launch request is missing.");
        String suppliedGameRoot = launch.getStringExtra(OutlastRuntimeSpec.EXTRA_GAME_ROOT);
        String suppliedUserRoot = launch.getStringExtra(OutlastRuntimeSpec.EXTRA_USER_ROOT);
        if (suppliedGameRoot == null || suppliedUserRoot == null) {
            throw new IllegalStateException("Outlast launch request has no game/user directory.");
        }
        gameRoot = new File(suppliedGameRoot);
        userRoot = new File(suppliedUserRoot);
        if (!gameRoot.isDirectory() || !new File(gameRoot, "Binaries/Linux/OLGame.x86_64").isFile()
                || !new File(gameRoot, "Engine").isDirectory() || !new File(gameRoot, "OLGame").isDirectory()) {
            throw new IllegalStateException("A complete Outlast Linux installation is required; the Windows executable is not supported.");
        }
        if (!userRoot.exists() && !userRoot.mkdirs()) {
            throw new IllegalStateException("Could not create Outlast save/config directory.");
        }
        int resMode = launch.getIntExtra(OutlastRuntimeSpec.EXTRA_RESOLUTION, 0);
        skipMovies = launch.getBooleanExtra(OutlastRuntimeSpec.EXTRA_SKIP_MOVIES, false);
        showTouch = launch.getBooleanExtra(OutlastRuntimeSpec.EXTRA_TOUCH_OVERLAY, true);
        aspectMode = launch.getStringExtra(OutlastRuntimeSpec.EXTRA_ASPECT_MODE);
        if (aspectMode == null || aspectMode.isEmpty()) aspectMode = "auto";

        android.util.DisplayMetrics dm = new android.util.DisplayMetrics();
        getWindowManager().getDefaultDisplay().getRealMetrics(dm);
        int dispW = Math.max(dm.widthPixels, dm.heightPixels), dispH = Math.min(dm.widthPixels, dm.heightPixels);
        if (dispW <= 0 || dispH <= 0) { dispW = 1280; dispH = 720; }
        double targetAspect;
        if ("4:3".equals(aspectMode)) targetAspect = 4.0 / 3.0;
        else if ("16:10".equals(aspectMode)) targetAspect = 16.0 / 10.0;
        else if ("16:9".equals(aspectMode)) targetAspect = 16.0 / 9.0;
        else targetAspect = (double) dispW / (double) dispH;

        int th;
        if (resMode == 2) th = 1080;
        else if (resMode == 1) th = 900;
        else if (resMode == 3) th = dispH;
        else if (resMode == 4) th = 540;
        else th = 720;
        renderW = Math.max(320, ((int) Math.round(th * targetAspect)) & ~1);
        renderH = Math.max(240, th & ~1);

        super.onCreate(savedInstanceState);

        nativeSetAssetManager(getAssets());
        nativeSetenv("OL_WIDTH", String.valueOf(renderW));
        nativeSetenv("OL_HEIGHT", String.valueOf(renderH));
        if (mLayout != null) {
            mLayout.setBackgroundColor(Color.BLACK);
            mLayout.addOnLayoutChangeListener((v, l, t, r, bot, ol, ot, or, ob) -> {
                int cw = r - l, ch = bot - t;
                if (cw > 0 && ch > 0 && (cw != layoutW || ch != layoutH)) {
                    layoutW = cw; layoutH = ch;
                    applySurfaceLayout(cw, ch);
                }
            });
        }
        applySurfaceLayout(dispW, dispH);

        if (showTouch) {
            installTouchOverlay();
            updateTouchOverlayForSdlState();
        }
    }

    private void applySurfaceLayout(int cw, int ch) {
        if (mSurface == null || renderW <= 0 || renderH <= 0) return;
        RelativeLayout.LayoutParams lp;
        if ("stretch".equals(aspectMode) || cw <= 0 || ch <= 0) {
            lp = new RelativeLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        } else {
            double target = (double) renderW / (double) renderH;
            double screen = (double) cw / (double) ch;
            int vw, vh;
            if (Math.abs(target - screen) < 0.008) {
                vw = cw; vh = ch;
            } else if (screen > target) {
                vh = ch; vw = Math.max(1, (int) Math.round(ch * target));
            } else {
                vw = cw; vh = Math.max(1, (int) Math.round(cw / target));
            }
            lp = new RelativeLayout.LayoutParams(vw, vh);
        }
        lp.addRule(RelativeLayout.CENTER_IN_PARENT, RelativeLayout.TRUE);
        mSurface.setLayoutParams(lp);
        mSurface.getHolder().setFixedSize(renderW, renderH);
        Log.i("Outlast", "render surface " + renderW + "x" + renderH + " aspect=" + aspectMode
                + " container=" + cw + "x" + ch + " view=" + lp.width + "x" + lp.height);
    }

    private void installTouchOverlay() {
        if (mLayout == null) return;

        touchOverlayRoot = new RelativeLayout(this);
        RelativeLayout.LayoutParams rootLp = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);

        // Right-side look pad (behind action buttons)
        View lookPad = new View(this);
        RelativeLayout.LayoutParams lookLp = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        lookPad.setOnTouchListener(new View.OnTouchListener() {
            float lastX, lastY;
            int activeId = MotionEvent.INVALID_POINTER_ID;
            @Override public boolean onTouch(View v, MotionEvent ev) {
                int act = ev.getActionMasked();
                int idx = ev.getActionIndex();
                int id = ev.getPointerId(idx);
                if (act == MotionEvent.ACTION_DOWN || act == MotionEvent.ACTION_POINTER_DOWN) {
                    if (activeId == MotionEvent.INVALID_POINTER_ID && ev.getX(idx) > v.getWidth() * 0.42f) {
                        activeId = id;
                        lastX = ev.getX(idx);
                        lastY = ev.getY(idx);
                        return true;
                    }
                    return false;
                } else if (act == MotionEvent.ACTION_MOVE && activeId != MotionEvent.INVALID_POINTER_ID) {
                    int p = ev.findPointerIndex(activeId);
                    if (p >= 0) {
                        float x = ev.getX(p), y = ev.getY(p);
                        int dx = Math.round((x - lastX) * 1.35f);
                        int dy = Math.round((y - lastY) * 1.35f);
                        lastX = x; lastY = y;
                        if (dx != 0 || dy != 0) safeMouseRel(dx, dy);
                    }
                    return true;
                } else if (act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_POINTER_UP
                        || act == MotionEvent.ACTION_CANCEL) {
                    if (id == activeId || act == MotionEvent.ACTION_CANCEL) {
                        activeId = MotionEvent.INVALID_POINTER_ID;
                    }
                    return true;
                }
                return false;
            }
        });
        touchOverlayRoot.addView(lookPad, lookLp);

        // Left virtual thumbstick -> WASD
        int padSz = dp(136);
        FrameLayout stick = new FrameLayout(this);
        GradientDrawable ring = new GradientDrawable();
        ring.setShape(GradientDrawable.OVAL);
        ring.setColor(Color.argb(65, 20, 34, 24));
        ring.setStroke(dp(2), Color.argb(120, 142, 255, 130));
        stick.setBackground(ring);

        final View knob = new View(this);
        stickKnob = knob;
        int knobSz = dp(48);
        GradientDrawable kd = new GradientDrawable();
        kd.setShape(GradientDrawable.OVAL);
        kd.setColor(Color.argb(135, 142, 255, 130));
        knob.setBackground(kd);
        FrameLayout.LayoutParams klp = new FrameLayout.LayoutParams(knobSz, knobSz, Gravity.CENTER);
        stick.addView(knob, klp);

        stick.setOnTouchListener((v, ev) -> {
            int act = ev.getActionMasked();
            float cx = v.getWidth() * 0.5f, cy = v.getHeight() * 0.5f;
            float maxR = Math.max(1f, (v.getWidth() - knobSz) * 0.5f);
            if (act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_CANCEL) {
                knob.setTranslationX(0f);
                knob.setTranslationY(0f);
                updateStick(0f, 0f);
                return true;
            }
            float dx = ev.getX() - cx, dy = ev.getY() - cy;
            float dist = (float) Math.hypot(dx, dy);
            if (dist > maxR) { dx = dx * maxR / dist; dy = dy * maxR / dist; }
            knob.setTranslationX(dx);
            knob.setTranslationY(dy);
            updateStick(dx / maxR, dy / maxR);
            return true;
        });

        RelativeLayout.LayoutParams slp = new RelativeLayout.LayoutParams(padSz, padSz);
        slp.addRule(RelativeLayout.ALIGN_PARENT_LEFT);
        slp.addRule(RelativeLayout.ALIGN_PARENT_BOTTOM);
        slp.leftMargin = dp(24);
        slp.bottomMargin = dp(24);
        touchOverlayRoot.addView(stick, slp);

        // Top-right MENU / BAT / NV row
        LinearLayout topRow = new LinearLayout(this);
        topRow.setOrientation(LinearLayout.HORIZONTAL);
        topRow.addView(makeKeyBtn("BAT", SC_R, false));
        topRow.addView(makeKeyBtn("NV", SC_F, false));
        topRow.addView(makeMouseBtn("CAM", 3)); // Right click = camcorder raise
        topRow.addView(makeKeyBtn("MENU", SC_ESC, false));
        RelativeLayout.LayoutParams tlp = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tlp.addRule(RelativeLayout.ALIGN_PARENT_RIGHT);
        tlp.addRule(RelativeLayout.ALIGN_PARENT_TOP);
        tlp.topMargin = dp(12);
        tlp.rightMargin = dp(12);
        touchOverlayRoot.addView(topRow, tlp);

        // Bottom-right FPS action cluster: RUN, CR, USE, JMP
        LinearLayout botCol = new LinearLayout(this);
        botCol.setOrientation(LinearLayout.VERTICAL);
        LinearLayout r1 = new LinearLayout(this);
        r1.setOrientation(LinearLayout.HORIZONTAL);
        r1.addView(makeKeyBtn("RUN", SC_LSHIFT, false));
        r1.addView(makeKeyBtn("USE", SC_E, false));
        LinearLayout r2 = new LinearLayout(this);
        r2.setOrientation(LinearLayout.HORIZONTAL);
        r2.addView(makeKeyBtn("CR", SC_LCTRL, false));
        r2.addView(makeKeyBtn("JMP", SC_SPACE, false));
        botCol.addView(r1);
        botCol.addView(r2);

        RelativeLayout.LayoutParams blp = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        blp.addRule(RelativeLayout.ALIGN_PARENT_RIGHT);
        blp.addRule(RelativeLayout.ALIGN_PARENT_BOTTOM);
        blp.rightMargin = dp(16);
        blp.bottomMargin = dp(18);
        touchOverlayRoot.addView(botCol, blp);

        mLayout.addView(touchOverlayRoot, rootLp);
        touchOverlayVisible = true;
    }

    private void setTouchOverlayVisible(boolean visible) {
        if (!showTouch || touchOverlayRoot == null || touchOverlayVisible == visible) return;
        touchOverlayVisible = visible;
        if (!visible) {
            updateStick(0f, 0f);
            // Hiding the overlay can cancel child touch delivery. Release every
            // synthetic control here so a menu/controller transition cannot stick input.
            for (Integer scancode : new HashSet<>(pressedOverlayKeys)) {
                safeKey(scancode, false);
            }
            pressedOverlayKeys.clear();
            for (Integer button : new HashSet<>(pressedOverlayMouseButtons)) {
                safeMouseBtn(button, false);
            }
            pressedOverlayMouseButtons.clear();
            if (stickKnob != null) {
                stickKnob.setTranslationX(0f);
                stickKnob.setTranslationY(0f);
            }
            touchOverlayRoot.animate().cancel();
            touchOverlayRoot.setVisibility(View.GONE);
            touchOverlayRoot.setAlpha(0f);
        } else {
            touchOverlayRoot.setVisibility(View.VISIBLE);
            touchOverlayRoot.animate().cancel();
            touchOverlayRoot.animate().alpha(1f).setDuration(150).start();
        }
    }

    private void updateTouchOverlayForSdlState() {
        setTouchOverlayVisible(showTouch && sdlRelativeMouseMode && !sdlCursorVisible);
    }

    /** Called by the SDL Java bridge; menu cursor visibility takes precedence over touch HUD. */
    public static void setSdlRelativeMouseMode(boolean enabled) {
        OutlastActivity activity = activeActivity.get();
        if (activity == null) return;
        activity.runOnUiThread(() -> {
            if (activity.isFinishing()) return;
            activity.sdlRelativeMouseMode = enabled;
            activity.updateTouchOverlayForSdlState();
        });
    }

    public static void setSdlCursorVisible(boolean visible) {
        OutlastActivity activity = activeActivity.get();
        if (activity == null) return;
        activity.runOnUiThread(() -> {
            if (activity.isFinishing()) return;
            activity.sdlCursorVisible = visible;
            activity.updateTouchOverlayForSdlState();
        });
    }

    @Override protected void onDestroy() {
        setTouchOverlayVisible(false);
        if (activeActivity.get() == this) activeActivity.clear();
        super.onDestroy();
    }

    private static boolean isControllerKeyEvent(KeyEvent ev) {
        int kc = ev.getKeyCode();
        if (kc == KeyEvent.KEYCODE_VOLUME_UP || kc == KeyEvent.KEYCODE_VOLUME_DOWN
                || kc == KeyEvent.KEYCODE_VOLUME_MUTE || kc == KeyEvent.KEYCODE_POWER) {
            return false;
        }
        if (KeyEvent.isGamepadButton(kc)) return true;
        int src = ev.getSource();
        if ((src & (InputDevice.SOURCE_GAMEPAD | InputDevice.SOURCE_JOYSTICK)) != 0) return true;
        if ((src & InputDevice.SOURCE_DPAD) != 0
                && (kc == KeyEvent.KEYCODE_DPAD_UP || kc == KeyEvent.KEYCODE_DPAD_DOWN
                || kc == KeyEvent.KEYCODE_DPAD_LEFT || kc == KeyEvent.KEYCODE_DPAD_RIGHT
                || kc == KeyEvent.KEYCODE_DPAD_CENTER)) {
            return true;
        }
        return false;
    }

    private static boolean hasActiveJoystickAxis(MotionEvent ev) {
        final float dz = 0.25f;
        return Math.abs(ev.getAxisValue(MotionEvent.AXIS_X)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_Y)) > dz
                // Standard Android right-stick axes are RX/RY. Z/RZ remain
                // supported for controllers that expose the older mapping.
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_RX)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_RY)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_Z)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_RZ)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_LTRIGGER)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_RTRIGGER)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_BRAKE)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_GAS)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_HAT_X)) > dz
                || Math.abs(ev.getAxisValue(MotionEvent.AXIS_HAT_Y)) > dz;
    }

    private static boolean isControllerMotionEvent(MotionEvent ev) {
        final int source = ev.getSource();
        return (source & InputDevice.SOURCE_CLASS_JOYSTICK) == InputDevice.SOURCE_CLASS_JOYSTICK
                || (source & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD;
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (touchOverlayVisible && isControllerKeyEvent(event)) {
            setTouchOverlayVisible(false);
        }
        return super.dispatchKeyEvent(event);
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent event) {
        if (touchOverlayVisible
                && isControllerMotionEvent(event)
                && event.getAction() == MotionEvent.ACTION_MOVE
                && hasActiveJoystickAxis(event)) {
            setTouchOverlayVisible(false);
        }
        return super.dispatchGenericMotionEvent(event);
    }

    @Override public boolean dispatchTouchEvent(MotionEvent ev) {
        if (showTouch && !touchOverlayVisible && sdlRelativeMouseMode && !sdlCursorVisible
                && ev.getActionMasked() == MotionEvent.ACTION_DOWN
                && (ev.getSource() & InputDevice.SOURCE_TOUCHSCREEN) != 0) {
            setTouchOverlayVisible(true);
        }
        return super.dispatchTouchEvent(ev);
    }

    private void updateStick(float nx, float ny) {
        boolean w = ny < -0.28f, s = ny > 0.28f, a = nx < -0.28f, d = nx > 0.28f;
        setStickKey(0, SC_W, w);
        setStickKey(1, SC_A, a);
        setStickKey(2, SC_S, s);
        setStickKey(3, SC_D, d);
    }

    private void setStickKey(int idx, int sc, boolean down) {
        if (stickKeys[idx] != down) {
            stickKeys[idx] = down;
            safeKey(sc, down);
        }
    }

    private TextView makeKeyBtn(String label, final int scancode, boolean toggle) {
        TextView tv = makeBtnView(label);
        tv.setOnTouchListener((v, ev) -> {
            int a = ev.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN) {
                v.setAlpha(1.0f);
                if (pressedOverlayKeys.add(scancode)) safeKey(scancode, true);
                return true;
            } else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL) {
                v.setAlpha(0.72f);
                if (pressedOverlayKeys.remove(scancode)) safeKey(scancode, false);
                return true;
            }
            return false;
        });
        return tv;
    }

    private TextView makeMouseBtn(String label, final int sdlButton) {
        TextView tv = makeBtnView(label);
        tv.setOnTouchListener((v, ev) -> {
            int a = ev.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN) {
                v.setAlpha(1.0f);
                if (pressedOverlayMouseButtons.add(sdlButton)) safeMouseBtn(sdlButton, true);
                return true;
            } else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL) {
                v.setAlpha(0.72f);
                if (pressedOverlayMouseButtons.remove(sdlButton)) safeMouseBtn(sdlButton, false);
                return true;
            }
            return false;
        });
        return tv;
    }

    private TextView makeBtnView(String label) {
        TextView tv = new TextView(this);
        tv.setText(label);
        tv.setTextColor(Color.rgb(210, 255, 205));
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        tv.setTypeface(Typeface.DEFAULT_BOLD);
        tv.setGravity(Gravity.CENTER);
        tv.setAlpha(0.72f);
        GradientDrawable d = new GradientDrawable();
        d.setColor(Color.argb(140, 18, 30, 22));
        d.setCornerRadius(dp(12));
        d.setStroke(dp(1), Color.argb(130, 142, 255, 130));
        tv.setBackground(d);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(56), dp(42));
        lp.setMargins(dp(4), dp(4), dp(4), dp(4));
        tv.setLayoutParams(lp);
        return tv;
    }

    private void safeKey(int sc, boolean down)      { try { nativeInjectKey(sc, down); } catch (Throwable ignored) {} }
    private void safeMouseRel(int dx, int dy)       { try { nativeInjectMouseRel(dx, dy); } catch (Throwable ignored) {} }
    private void safeMouseBtn(int btn, boolean dn)  { try { nativeInjectMouseButton(btn, dn); } catch (Throwable ignored) {} }
}
