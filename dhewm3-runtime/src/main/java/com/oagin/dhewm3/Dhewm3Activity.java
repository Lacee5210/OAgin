package com.oagin.dhewm3;

import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.oagin.dhewm3.sdl.SDLActivity;

import java.io.File;
import java.util.HashSet;
import java.util.Set;

/** SDL host for dhewm3. Networking is compiled out; this Activity exposes offline play only. */
public final class Dhewm3Activity extends SDLActivity {
    private final Set<Integer> pressedKeys = new HashSet<>();
    private boolean attackPressed;

    private boolean isRoe() {
        return getIntent() != null && "doom3-roe".equals(getIntent().getStringExtra(Dhewm3GameContract.EXTRA_GAME_ID));
    }

    @Override protected String[] getLibraries() {
        return new String[] {"D3SL", isRoe() ? "dhewm3roe" : "dhewm3"};
    }

    @Override protected String getMainSharedObject() {
        String library = isRoe() ? "libdhewm3roe.so" : "libdhewm3.so";
        File extracted = new File(getApplicationInfo().nativeLibraryDir, library);
        return extracted.isFile() ? extracted.getAbsolutePath() : library;
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(Dhewm3GameContract.EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 32) return new String[0];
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

    @Override protected void onPause() { releaseInputs(); super.onPause(); }
    @Override protected void onDestroy() { releaseInputs(); super.onDestroy(); }

    private void attachTouchControls() {
        if (mLayout == null) return;
        FrameLayout overlay = new FrameLayout(this);
        overlay.setClipChildren(false);
        overlay.setClipToPadding(false);
        overlay.setClickable(false);

        View lookPad = new View(this);
        lookPad.setContentDescription("Drag to look around");
        lookPad.setBackgroundColor(0x07000000);
        lookPad.setOnTouchListener(new View.OnTouchListener() {
            private float lastX;
            private float lastY;
            @Override public boolean onTouch(View view, MotionEvent event) {
                int action = event.getActionMasked();
                if (action == MotionEvent.ACTION_DOWN) {
                    lastX = event.getX(); lastY = event.getY(); return true;
                }
                if (action == MotionEvent.ACTION_MOVE) {
                    float dx = event.getX() - lastX;
                    float dy = event.getY() - lastY;
                    lastX = event.getX(); lastY = event.getY();
                    if (dx != 0 || dy != 0) onNativeMouse(0, MotionEvent.ACTION_MOVE, dx * 1.1f, dy * 1.1f, true);
                    return true;
                }
                return action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL;
            }
        });
        FrameLayout.LayoutParams lookBounds = new FrameLayout.LayoutParams(
                getResources().getDisplayMetrics().widthPixels / 2,
                (int) (getResources().getDisplayMetrics().heightPixels * 0.68f), Gravity.TOP | Gravity.END);
        overlay.addView(lookPad, lookBounds);

        LinearLayout movement = new LinearLayout(this);
        movement.setOrientation(LinearLayout.VERTICAL);
        movement.setGravity(Gravity.CENTER);
        movement.setPadding(dp(5), dp(4), dp(5), dp(4));
        movement.setBackgroundColor(0x22000000);
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        addKeyButton(row, "W", 'w'); addKeyButton(row, "A", 'a');
        addKeyButton(row, "S", 's'); addKeyButton(row, "D", 'd');
        movement.addView(row);
        LinearLayout row2 = new LinearLayout(this);
        row2.setGravity(Gravity.CENTER);
        addKeyButton(row2, "RUN", 1073742049); // SDL_SCANCODE_LSHIFT keycode
        addKeyButton(row2, "CROUCH", 'c'); addKeyButton(row2, "JUMP", 32);
        movement.addView(row2);

        LinearLayout actions = new LinearLayout(this);
        actions.setGravity(Gravity.CENTER);
        actions.setPadding(dp(5), dp(4), dp(5), dp(4));
        actions.setBackgroundColor(0x22000000);
        addAttackButton(actions);
        addKeyButton(actions, "USE", 'e');
        addKeyButton(actions, "RELOAD", 'r');
        addKeyButton(actions, "PDA", 'p');
        addKeyButton(actions, "MENU", 27);

        FrameLayout.LayoutParams left = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.START);
        left.leftMargin = dp(8); left.bottomMargin = dp(10);
        FrameLayout.LayoutParams right = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM | Gravity.END);
        right.rightMargin = dp(8); right.bottomMargin = dp(10);
        overlay.addView(movement, left); overlay.addView(actions, right);
        mLayout.addView(overlay, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private int dp(float value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    private void addKeyButton(LinearLayout parent, String label, int keyCode) {
        Button button = new Button(this);
        button.setText(label); button.setTextSize(10); button.setAllCaps(false);
        button.setAlpha(0.78f); button.setMinWidth(dp(42)); button.setMinHeight(dp(42));
        button.setPadding(dp(2), 0, dp(2), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(50), dp(44));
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

    private void addAttackButton(LinearLayout parent) {
        Button button = new Button(this);
        button.setText("FIRE"); button.setTextSize(10); button.setAllCaps(false); button.setAlpha(0.82f);
        button.setMinWidth(dp(52)); button.setMinHeight(dp(44));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(56), dp(44));
        params.setMargins(dp(2), dp(2), dp(2), dp(2)); parent.addView(button, params);
        button.setOnTouchListener((view, event) -> {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN && !attackPressed) {
                attackPressed = true; onNativeMouse(1, MotionEvent.ACTION_DOWN, 0, 0, false);
                view.setPressed(true); return true;
            }
            if ((action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) && attackPressed) {
                attackPressed = false; onNativeMouse(1, MotionEvent.ACTION_UP, 0, 0, false);
                view.setPressed(false); return true;
            }
            return true;
        });
    }

    private void releaseInputs() {
        for (Integer key : new HashSet<>(pressedKeys)) onNativeKeyUp(key);
        pressedKeys.clear();
        if (attackPressed) {
            attackPressed = false;
            onNativeMouse(1, MotionEvent.ACTION_UP, 0, 0, false);
        }
    }

    /** Constants duplicated here to keep the Android runtime module independent from the app module. */
    private static final class Dhewm3GameContract {
        static final String EXTRA_GAME_ID = "com.oagin.dhewm3.extra.GAME_ID";
        static final String EXTRA_ARGUMENTS = "com.oagin.dhewm3.extra.ARGUMENTS";
    }
}
