package com.oagin.quakespasm;

import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.oagin.quakespasm.sdl.SDLActivity;

import java.io.File;
import java.util.HashSet;
import java.util.Set;

/** SDL host for QuakeSpasm; GL4ES is linked statically into the engine library. */
public final class QuakeSpasmActivity extends SDLActivity {
    public static final String EXTRA_ARGUMENTS = "com.oagin.quakespasm.extra.ARGUMENTS";
    private final Set<Integer> pressedKeys = new HashSet<>();

    @Override protected String[] getLibraries() { return new String[] {"QS2S", "quakespasm"}; }

    @Override protected String getMainSharedObject() {
        File extracted = new File(getApplicationInfo().nativeLibraryDir, "libquakespasm.so");
        return extracted.isFile() ? extracted.getAbsolutePath() : "libquakespasm.so";
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 16) return new String[0];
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

    @Override protected void onPause() { releasePressedKeys(); super.onPause(); }
    @Override protected void onDestroy() { releasePressedKeys(); super.onDestroy(); }

    private void attachTouchControls() {
        if (mLayout == null) return;
        FrameLayout overlay = new FrameLayout(this);
        overlay.setClipChildren(false);
        overlay.setClipToPadding(false);
        overlay.setClickable(false);

        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        left.setGravity(Gravity.CENTER);
        left.setPadding(dp(6), dp(4), dp(6), dp(4));
        left.setBackgroundColor(0x22000000);
        LinearLayout movement = new LinearLayout(this);
        movement.setOrientation(LinearLayout.HORIZONTAL);
        movement.setGravity(Gravity.CENTER);
        addKeyButton(movement, "◀", 1073741904); // SDL_SCANCODE_LEFT
        addKeyButton(movement, "BACK", 1073741905);
        addKeyButton(movement, "FORWARD", 1073741906);
        addKeyButton(movement, "▶", 1073741903);
        left.addView(movement);

        LinearLayout right = new LinearLayout(this);
        right.setOrientation(LinearLayout.HORIZONTAL);
        right.setGravity(Gravity.CENTER);
        right.setPadding(dp(6), dp(4), dp(6), dp(4));
        right.setBackgroundColor(0x22000000);
        addKeyButton(right, "FIRE", 1073742048); // left control; Quake default +attack
        addKeyButton(right, "JUMP", 32);         // space
        addKeyButton(right, "USE", 101);         // e
        addKeyButton(right, "RUN", 1073742049);  // left shift
        addKeyButton(right, "MAP", 9);           // tab
        addKeyButton(right, "MENU", 27);         // escape

        FrameLayout.LayoutParams leftParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.START);
        leftParams.leftMargin = dp(8); leftParams.bottomMargin = dp(10);
        FrameLayout.LayoutParams rightParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.END);
        rightParams.rightMargin = dp(8); rightParams.bottomMargin = dp(10);
        overlay.addView(left, leftParams); overlay.addView(right, rightParams);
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

    private void releasePressedKeys() {
        for (Integer key : new HashSet<>(pressedKeys)) onNativeKeyUp(key);
        pressedKeys.clear();
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
}
