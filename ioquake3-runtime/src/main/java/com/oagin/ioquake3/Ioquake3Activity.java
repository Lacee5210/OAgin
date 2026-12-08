package com.oagin.ioquake3;

import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.oagin.ioquake3.sdl.SDLActivity;

import java.io.File;
import java.util.HashSet;
import java.util.Set;

/** SDL host for ioquake3. The renderer is built into the native engine and uses GLES2. */
public final class Ioquake3Activity extends SDLActivity {
    public static final String EXTRA_ARGUMENTS = "com.oagin.ioquake3.extra.ARGUMENTS";
    private final Set<Integer> pressedKeys = new HashSet<>();
    private boolean mouse1Pressed;

    @Override protected String[] getLibraries() { return new String[] {"Q3SL", "ioquake3"}; }

    @Override protected String getMainSharedObject() {
        File extracted = new File(getApplicationInfo().nativeLibraryDir, "libioquake3.so");
        return extracted.isFile() ? extracted.getAbsolutePath() : "libioquake3.so";
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 48) return new String[0];
        String[] safe = supplied.clone();
        for (String arg : safe) {
            if (arg == null || arg.length() > 4096 || arg.indexOf('\0') >= 0) return new String[0];
        }
        return safe;
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        attachTouchControls();
    }

    @Override protected void onPause() { releasePressedInputs(); super.onPause(); }
    @Override protected void onDestroy() { releasePressedInputs(); super.onDestroy(); }

    private void attachTouchControls() {
        if (mLayout == null) return;
        FrameLayout overlay = new FrameLayout(this);
        overlay.setClipChildren(false);
        overlay.setClipToPadding(false);
        overlay.setClickable(false);

        // ioquake3's Android input bridge feeds mouse motion into the Quake input queue.
        // A dedicated right-side drag pad turns touchscreen movement into relative look.
        View lookPad = new View(this);
        lookPad.setContentDescription("Drag to look around");
        lookPad.setBackgroundColor(0x07000000);
        lookPad.setOnTouchListener(new View.OnTouchListener() {
            private float lastX;
            private float lastY;
            @Override public boolean onTouch(View view, MotionEvent event) {
                int action = event.getActionMasked();
                if (action == MotionEvent.ACTION_DOWN) {
                    lastX = event.getX();
                    lastY = event.getY();
                    return true;
                }
                if (action == MotionEvent.ACTION_MOVE) {
                    float dx = event.getX() - lastX;
                    float dy = event.getY() - lastY;
                    lastX = event.getX();
                    lastY = event.getY();
                    if (dx != 0 || dy != 0) {
                        onNativeMouse(0, MotionEvent.ACTION_MOVE, dx * 1.15f, dy * 1.15f, true);
                    }
                    return true;
                }
                return action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL;
            }
        });
        FrameLayout.LayoutParams lookBounds = new FrameLayout.LayoutParams(
                getResources().getDisplayMetrics().widthPixels / 2,
                (int) (getResources().getDisplayMetrics().heightPixels * 0.66f),
                Gravity.TOP | Gravity.END);
        overlay.addView(lookPad, lookBounds);

        LinearLayout movement = new LinearLayout(this);
        movement.setOrientation(LinearLayout.VERTICAL);
        movement.setGravity(Gravity.CENTER);
        movement.setPadding(dp(6), dp(4), dp(6), dp(4));
        movement.setBackgroundColor(0x22000000);
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        addKeyButton(row, "W", 'w');
        addKeyButton(row, "A", 'a');
        addKeyButton(row, "S", 's');
        addKeyButton(row, "D", 'd');
        movement.addView(row);
        LinearLayout row2 = new LinearLayout(this);
        row2.setGravity(Gravity.CENTER);
        addKeyButton(row2, "RUN", 1073742049); // SDL_SCANCODE_LSHIFT keycode
        addKeyButton(row2, "CROUCH", 'c');
        addKeyButton(row2, "JUMP", 32);
        movement.addView(row2);

        LinearLayout actions = new LinearLayout(this);
        actions.setGravity(Gravity.CENTER);
        actions.setPadding(dp(6), dp(4), dp(6), dp(4));
        actions.setBackgroundColor(0x22000000);
        addMouseButton(actions, "FIRE", 1);
        addKeyButton(actions, "USE", 'e');
        addKeyButton(actions, "WEAPON", '1');
        addKeyButton(actions, "SCORE", 9);
        addKeyButton(actions, "MENU", 27);

        FrameLayout.LayoutParams left = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.START);
        left.leftMargin = dp(8); left.bottomMargin = dp(10);
        FrameLayout.LayoutParams right = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.END);
        right.rightMargin = dp(8); right.bottomMargin = dp(10);
        overlay.addView(movement, left); overlay.addView(actions, right);
        mLayout.addView(overlay, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private void addKeyButton(LinearLayout parent, String label, int keyCode) {
        Button button = new Button(this);
        button.setText(label); button.setTextSize(10); button.setAllCaps(false);
        button.setAlpha(0.78f); button.setMinWidth(dp(46)); button.setMinHeight(dp(44));
        button.setPadding(dp(3), 0, dp(3), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(54), dp(46));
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

    private void addMouseButton(LinearLayout parent, String label, int buttonCode) {
        Button button = new Button(this);
        button.setText(label); button.setTextSize(10); button.setAllCaps(false);
        button.setAlpha(0.78f); button.setMinWidth(dp(46)); button.setMinHeight(dp(44));
        button.setPadding(dp(3), 0, dp(3), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(58), dp(46));
        params.setMargins(dp(2), dp(2), dp(2), dp(2)); parent.addView(button, params);
        button.setOnTouchListener((view, event) -> {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                if (buttonCode == 1 && !mouse1Pressed) {
                    mouse1Pressed = true;
                    onNativeMouse(buttonCode, 1, 0, 0, true);
                }
                view.setPressed(true); return true;
            }
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                if (buttonCode == 1 && mouse1Pressed) {
                    mouse1Pressed = false;
                    onNativeMouse(buttonCode, 0, 0, 0, true);
                }
                view.setPressed(false); return true;
            }
            return true;
        });
    }

    private void releasePressedInputs() {
        for (Integer key : new HashSet<>(pressedKeys)) onNativeKeyUp(key);
        pressedKeys.clear();
        if (mouse1Pressed) {
            mouse1Pressed = false;
            onNativeMouse(1, 0, 0, 0, true);
        }
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
}
