package com.oagin.serioussam;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;

import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;

/** OAgin host Activity; game data and writable state stay in app-private storage. */
public final class SeriousSamActivity extends Activity {
    public static final String EXTRA_HOME_DIRECTORY = "com.oagin.serioussam.extra.HOME_DIRECTORY";
    private static final int AXIS_MOVE_LR = 1;
    private static final int AXIS_MOVE_FB = 2;

    private SeriousSamSurface surface;
    private TextView stateView;
    private OaginTouchControlsView touchControls;
    private boolean engineInitialized;
    private volatile boolean nativeEngineExited;
    private boolean nativeQuitRequested;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
        NativeEvents.attach(this);

        String suppliedHome = getIntent().getStringExtra(EXTRA_HOME_DIRECTORY);
        try {
            File home = validatePrivateHome(suppliedHome);
            FrameLayout root = new FrameLayout(this);
            surface = new SeriousSamSurface(this, this);
            root.addView(surface, new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

            stateView = new TextView(this);
            stateView.setTextColor(0xffffffff);
            stateView.setTextSize(12);
            stateView.setPadding(12, 8, 12, 8);
            stateView.setText("Serious Sam · Loading");
            FrameLayout.LayoutParams statusParams = new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT,
                    Gravity.TOP | Gravity.CENTER_HORIZONTAL);
            root.addView(stateView, statusParams);

            touchControls = createTouchControls();
            touchControls.setGameplayMode(false);
            root.addView(touchControls, new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
            setContentView(root);
            surface.initialize(home.getAbsolutePath(), getApplicationInfo().nativeLibraryDir);
            engineInitialized = true;
        } catch (Exception error) {
            showRuntimeMessage(error.getMessage() == null ? "Could not initialize Serious Sam." : error.getMessage());
            finish();
        }
    }

    private OaginTouchControlsView createTouchControls() {
        OaginTouchControlsView.Config config = new OaginTouchControlsView.Config();
        config.profileId = "serious-sam";
        config.jumpKey = KeyEvent.KEYCODE_SPACE;
        config.crouchKey = KeyEvent.KEYCODE_C;
        config.reloadKey = KeyEvent.KEYCODE_R;
        config.useKey = KeyEvent.KEYCODE_E;
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        config.menuKey = KeyEvent.KEYCODE_ESCAPE;
        config.fireMouseMask = 1;
        config.aimMouseMask = 2;
        config.sensitivity = 1.0f;
        config.tapToClickMenus = false;

        return new OaginTouchControlsView(this, config, new OaginTouchControlsView.InputSink() {
            private int currentMouseButtons;

            @Override public void keyDown(int keyCode) { nDispatchKeyEvent(keyCode, 1); }
            @Override public void keyUp(int keyCode) { nDispatchKeyEvent(keyCode, 0); }

            @Override public void mouse(int buttonState, int action, float x, float y, boolean relative) {
                if (action == MotionEvent.ACTION_MOVE && relative) return;
                if (action != MotionEvent.ACTION_DOWN && action != MotionEvent.ACTION_UP
                        && action != MotionEvent.ACTION_CANCEL) return;
                int changed = currentMouseButtons ^ buttonState;
                if ((changed & 1) != 0) nDispatchKeyEvent(KeyEvent.KEYCODE_BUTTON_R1, (buttonState & 1) != 0 ? 1 : 0);
                if ((changed & 2) != 0) nDispatchKeyEvent(KeyEvent.KEYCODE_BUTTON_L1, (buttonState & 2) != 0 ? 1 : 0);
                currentMouseButtons = buttonState;
            }

            @Override public void movement(float x, float y) {
                if (!engineInitialized || nativeEngineExited) return;
                setAxisValue(AXIS_MOVE_LR, x);
                setAxisValue(AXIS_MOVE_FB, -y);
            }

            @Override public void lookTouch(int action, float x, float y, float dx, float dy) {
                int touchX = Math.max(0, Math.round(x));
                int touchY = Math.max(0, Math.round(y));
                if (action == MotionEvent.ACTION_DOWN) executeShell("TouchDown(" + touchX + ", " + touchY + ");");
                else if (action == MotionEvent.ACTION_MOVE) executeShell("TouchMove(" + touchX + ", " + touchY + ");");
                else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                    executeShell("TouchUp(" + touchX + ", " + touchY + ");");
                }
            }
        });
    }

    private File validatePrivateHome(String supplied) throws Exception {
        if (supplied == null || supplied.trim().isEmpty()) throw new IllegalArgumentException("Serious Sam private data directory was not supplied.");
        File filesRoot = getFilesDir().getCanonicalFile();
        File home = new File(supplied).getCanonicalFile();
        if (!home.getPath().startsWith(filesRoot.getPath() + File.separator)) {
            throw new SecurityException("Serious Sam data path must remain inside OAgin private storage.");
        }
        if (!home.isDirectory()) throw new IllegalArgumentException("Serious Sam profile data directory is missing.");
        return home;
    }

    private int dp(int value) { return (int) (value * getResources().getDisplayMetrics().density + 0.5f); }

    @Override protected void onResume() {
        super.onResume();
        if (surface != null && engineInitialized) surface.startEngine();
    }

    @Override protected void onPause() {
        if (touchControls != null) touchControls.releaseAll();
        if (surface != null) surface.stopEngine();
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (touchControls != null) touchControls.releaseAll();
        requestEngineQuit();
        NativeEvents.detach(this);
        super.onDestroy();
    }

    private void requestEngineQuit() {
        if (!engineInitialized || nativeEngineExited || nativeQuitRequested) {
            if (!engineInitialized && !nativeEngineExited) finish();
            return;
        }
        nativeQuitRequested = true;
        surface.requestQuit();
    }

    void markNativeEngineExited() { nativeEngineExited = true; }

    @Override public void onBackPressed() { requestEngineQuit(); }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (event.getKeyCode() == KeyEvent.KEYCODE_BACK) {
            if (event.getAction() == KeyEvent.ACTION_UP) requestEngineQuit();
            return true;
        }
        if (event.getAction() == KeyEvent.ACTION_DOWN || event.getAction() == KeyEvent.ACTION_UP) {
            nDispatchKeyEvent(event.getKeyCode(), event.getAction() == KeyEvent.ACTION_DOWN ? 1 : 0);
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    void executeShell(String command) { if (engineInitialized && !nativeEngineExited) nShellExecute(command); }
    void confirmEditText(String text) { nConfirmEditText(text == null ? "" : text); }
    void cancelEditText() { nCancelEditText(); }

    void onNativeStateChanged(int state, int bombs) {
        runOnUiThread(() -> {
            if (stateView != null) stateView.setText("Serious Sam · " + stateName(state) + " · Bombs: " + bombs);
            if (touchControls != null) touchControls.setGameplayMode(state == 6);
        });
    }

    void showRuntimeMessage(String message) {
        runOnUiThread(() -> Toast.makeText(this, message, Toast.LENGTH_LONG).show());
    }

    private String stateName(int state) {
        switch (state) {
            case 0: return "Loading";
            case 1: return "Intro";
            case 2: return "Menu";
            case 3: return "Demo";
            case 4: return "Console";
            case 5: return "Computer";
            case 6: return "Playing";
            case 7: return "Quit";
            default: return "State " + state;
        }
    }

    private native void setAxisValue(int axis, float value);
    private native void shiftAxisValue(int axis, float value);
    private native void nDispatchKeyEvent(int keyCode, int pressed);
    private native void nShellExecute(String command);
    private native void nConfirmEditText(String text);
    private native void nCancelEditText();
}
