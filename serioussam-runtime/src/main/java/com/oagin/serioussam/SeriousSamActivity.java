package com.oagin.serioussam;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;

/** Minimal OAgin host Activity; game data and writable state stay in app-private storage. */
public final class SeriousSamActivity extends Activity {
    public static final String EXTRA_HOME_DIRECTORY = "com.oagin.serioussam.extra.HOME_DIRECTORY";
    private static final int AXIS_MOVE_LR = 1;
    private static final int AXIS_MOVE_FB = 2;

    private SeriousSamSurface surface;
    private TextView stateView;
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
                    FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.CENTER_HORIZONTAL);
            root.addView(stateView, statusParams);
            addControls(root);
            setContentView(root);
            surface.initialize(home.getAbsolutePath(), getApplicationInfo().nativeLibraryDir);
            engineInitialized = true;
        } catch (Exception error) {
            showRuntimeMessage(error.getMessage() == null ? "Could not initialize Serious Sam." : error.getMessage());
            finish();
        }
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

    private void addControls(FrameLayout root) {
        addButton(root, "◀", Gravity.BOTTOM | Gravity.LEFT, 18, 18, 0, 0, () -> setAxisValue(AXIS_MOVE_LR, -1), () -> setAxisValue(AXIS_MOVE_LR, 0));
        addButton(root, "▶", Gravity.BOTTOM | Gravity.LEFT, 88, 18, 0, 0, () -> setAxisValue(AXIS_MOVE_LR, 1), () -> setAxisValue(AXIS_MOVE_LR, 0));
        addButton(root, "▲", Gravity.BOTTOM | Gravity.LEFT, 53, 88, 0, 0, () -> setAxisValue(AXIS_MOVE_FB, 1), () -> setAxisValue(AXIS_MOVE_FB, 0));
        addButton(root, "▼", Gravity.BOTTOM | Gravity.LEFT, 53, 18, 0, 0, () -> setAxisValue(AXIS_MOVE_FB, -1), () -> setAxisValue(AXIS_MOVE_FB, 0));
        addButton(root, "FIRE", Gravity.BOTTOM | Gravity.RIGHT, 18, 18, KeyEvent.KEYCODE_BUTTON_R1, 0, null, null);
        addButton(root, "USE", Gravity.BOTTOM | Gravity.RIGHT, 94, 78, KeyEvent.KEYCODE_BUTTON_R2, 0, null, null);
        addButton(root, "BOMB", Gravity.BOTTOM | Gravity.RIGHT, 18, 100, KeyEvent.KEYCODE_BUTTON_Y, 0, null, null);
    }

    private void addButton(FrameLayout root, String label, int gravity, int x, int y,
                           int keyCode, int unused, Runnable downAxis, Runnable upAxis) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        button.setAlpha(0.62f);
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(64, 64, gravity);
        if ((gravity & Gravity.RIGHT) == Gravity.RIGHT) {
            params.rightMargin = dp(x);
        } else {
            params.leftMargin = dp(x);
        }
        params.bottomMargin = dp(y);
        root.addView(button, params);
        button.setOnTouchListener((view, event) -> {
            int action = event.getActionMasked();
            if (downAxis != null) {
                if (action == MotionEvent.ACTION_DOWN) downAxis.run();
                else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) upAxis.run();
            } else if (keyCode != 0) {
                if (action == MotionEvent.ACTION_DOWN) nDispatchKeyEvent(keyCode, 1);
                else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) nDispatchKeyEvent(keyCode, 0);
            }
            return true;
        });
    }

    private int dp(int value) { return (int) (value * getResources().getDisplayMetrics().density + 0.5f); }

    @Override protected void onResume() {
        super.onResume();
        if (surface != null && engineInitialized) surface.startEngine();
    }

    @Override protected void onPause() {
        if (surface != null) surface.stopEngine();
        super.onPause();
    }

    @Override protected void onDestroy() {
        // Do not abandon the native engine thread when Android destroys the Activity
        // without a normal Back-key path (for example, task recreation).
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

    void markNativeEngineExited() {
        nativeEngineExited = true;
    }

    @Override public void onBackPressed() {
        requestEngineQuit();
    }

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

    void executeShell(String command) { if (engineInitialized) nShellExecute(command); }
    void confirmEditText(String text) { nConfirmEditText(text == null ? "" : text); }
    void cancelEditText() { nCancelEditText(); }

    void onNativeStateChanged(int state, int bombs) {
        runOnUiThread(() -> {
            if (stateView != null) stateView.setText("Serious Sam · " + stateName(state) + " · Bombs: " + bombs);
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
