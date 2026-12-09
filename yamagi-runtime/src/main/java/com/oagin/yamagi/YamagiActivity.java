package com.oagin.yamagi;

import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.oagin.yamagi.sdl.SDLActivity;

import java.io.File;
import java.util.HashSet;
import java.util.Set;

/** Isolated SDL host for the Yamagi Quake II GLES3 runtime. */
public final class YamagiActivity extends SDLActivity {
    private final Set<Integer> pressedKeys = new HashSet<>();
    private boolean mouse1Pressed;
    private int lookPointerId = -1;
    private float lastLookX;
    private float lastLookY;

    @Override protected String[] getLibraries() {
        return new String[] {"YQ2S", "ref_gles3", "game", "yquake2"};
    }

    @Override protected String getMainSharedObject() {
        return new File(getApplicationInfo().nativeLibraryDir, "libyquake2.so").getAbsolutePath();
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra("com.oagin.yamagi.extra.ARGUMENTS");
        String dataPath = getIntent().getStringExtra("com.oagin.yamagi.extra.DATA_DIRECTORY");
        String userPath = getIntent().getStringExtra("com.oagin.yamagi.extra.USER_DIRECTORY");
        if (supplied == null || supplied.length > 20 || !isPrivateDirectory(dataPath) || !isPrivateDirectory(userPath)) return new String[0];
        String[] result = new String[supplied.length + 4];
        for (int i = 0; i < supplied.length; i++) {
            String arg = supplied[i];
            if (arg == null || arg.length() > 4096 || arg.indexOf('\0') >= 0) return new String[0];
            result[i] = arg;
        }
        result[supplied.length] = "-oagin-libdir";
        result[supplied.length + 1] = getApplicationInfo().nativeLibraryDir;
        result[supplied.length + 2] = "-oagin-homedir";
        result[supplied.length + 3] = userPath;
        return result;
    }

    private boolean isPrivateDirectory(String path) {
        if (path == null || path.isEmpty()) return false;
        try {
            File root = getFilesDir().getCanonicalFile();
            File candidate = new File(path).getCanonicalFile();
            return candidate.getPath().startsWith(root.getPath() + File.separator) && candidate.isDirectory();
        } catch (Exception e) { return false; }
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        attachTouchControls();
    }

    @Override protected void onPause() { releasePressedKeys(); super.onPause(); }
    @Override protected void onDestroy() { releasePressedKeys(); super.onDestroy(); }

    private void attachTouchControls() {
        if (mLayout == null) return;
        FrameLayout overlay = new FrameLayout(this);
        overlay.setClipChildren(false);
        overlay.setClipToPadding(false);
        overlay.setClickable(false);
        View lookArea = new View(this);
        lookArea.setOnTouchListener((view, event) -> handleLookTouch(view, event));
        overlay.addView(lookArea, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        left.setGravity(Gravity.CENTER);
        left.setPadding(dp(5), dp(4), dp(5), dp(4));
        left.setBackgroundColor(0x26000000);
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        addKeyButton(row, "◀", 1073741904);  // SDL left
        addKeyButton(row, "BACK", 115);       // s
        addKeyButton(row, "FORWARD", 119);    // w
        addKeyButton(row, "▶", 1073741903);   // SDL right
        left.addView(row);

        LinearLayout right = new LinearLayout(this);
        right.setGravity(Gravity.CENTER);
        right.setPadding(dp(5), dp(4), dp(5), dp(4));
        right.setBackgroundColor(0x26000000);
        addMouseButton(right, "FIRE", 1);
        addKeyButton(right, "JUMP", 32);
        addKeyButton(right, "USE", 101);
        addKeyButton(right, "RUN", 1073742049);
        addKeyButton(right, "MENU", 27);

        FrameLayout.LayoutParams leftParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.START);
        leftParams.leftMargin = dp(8); leftParams.bottomMargin = dp(10);
        FrameLayout.LayoutParams rightParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.END);
        rightParams.rightMargin = dp(8); rightParams.bottomMargin = dp(10);
        overlay.addView(left, leftParams); overlay.addView(right, rightParams);
        mLayout.addView(overlay, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private boolean handleLookTouch(View view, MotionEvent event) {
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            float x = event.getX();
            float y = event.getY();
            // Keep the movement pad and bottom action buttons available to their own views.
            if (x < view.getWidth() * 0.40f || y > view.getHeight() * 0.62f) return false;
            lookPointerId = event.getPointerId(0);
            lastLookX = x;
            lastLookY = y;
            return true;
        }
        if (lookPointerId < 0) return false;
        if (action == MotionEvent.ACTION_MOVE) {
            int index = event.findPointerIndex(lookPointerId);
            if (index < 0) return true;
            float x = event.getX(index);
            float y = event.getY(index);
            float dx = x - lastLookX;
            float dy = y - lastLookY;
            lastLookX = x;
            lastLookY = y;
            if (dx != 0 || dy != 0) onNativeMouse(0, MotionEvent.ACTION_MOVE, dx * 1.25f, dy * 1.25f, true);
            return true;
        }
        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL
                || action == MotionEvent.ACTION_POINTER_UP && event.getPointerId(event.getActionIndex()) == lookPointerId) {
            lookPointerId = -1;
            return true;
        }
        return true;
    }

    private void addMouseButton(LinearLayout parent, String label, int buttonCode) {
        Button button = new Button(this);
        button.setText(label); button.setTextSize(10); button.setAllCaps(false);
        button.setAlpha(0.80f); button.setMinWidth(dp(44)); button.setMinHeight(dp(42));
        button.setPadding(dp(2), 0, dp(2), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(58), dp(44));
        params.setMargins(dp(2), dp(2), dp(2), dp(2)); parent.addView(button, params);
        button.setOnTouchListener((view, event) -> {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                if (buttonCode == 1 && !mouse1Pressed) {
                    mouse1Pressed = true;
                    onNativeMouse(buttonCode, MotionEvent.ACTION_DOWN, 0, 0, false);
                }
                view.setPressed(true); return true;
            }
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                if (buttonCode == 1 && mouse1Pressed) {
                    mouse1Pressed = false;
                    onNativeMouse(buttonCode, MotionEvent.ACTION_UP, 0, 0, false);
                }
                view.setPressed(false); return true;
            }
            return true;
        });
    }

    private void addKeyButton(LinearLayout parent, String label, int keyCode) {
        Button button = new Button(this);
        button.setText(label); button.setTextSize(10); button.setAllCaps(false);
        button.setAlpha(0.80f); button.setMinWidth(dp(44)); button.setMinHeight(dp(42));
        button.setPadding(dp(2), 0, dp(2), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(52), dp(44));
        params.setMargins(dp(2), dp(2), dp(2), dp(2)); parent.addView(button, params);
        button.setOnTouchListener((view, event) -> {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                if (pressedKeys.add(keyCode)) onNativeKeyDown(keyCode);
                view.setPressed(true); return true;
            }
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                if (pressedKeys.remove(keyCode)) onNativeKeyUp(keyCode);
                view.setPressed(false); return true;
            }
            return true;
        });
    }

    private void releasePressedKeys() {
        for (Integer key : new HashSet<>(pressedKeys)) onNativeKeyUp(key);
        pressedKeys.clear();
        lookPointerId = -1;
        if (mouse1Pressed) {
            mouse1Pressed = false;
            onNativeMouse(1, MotionEvent.ACTION_UP, 0, 0, false);
        }
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
}
