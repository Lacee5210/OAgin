package com.oagin.uhexen2;

import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.oagin.uhexen2.sdl.SDLActivity;

import java.io.File;
import java.util.HashSet;
import java.util.Set;

/** SDL host for the Hammer of Thyrion Hexen II software-renderer client. */
public final class UHexen2Activity extends SDLActivity {
    public static final String EXTRA_ARGUMENTS = "com.oagin.uhexen2.extra.ARGUMENTS";
    private final Set<Integer> pressedKeys = new HashSet<>();

    @Override protected String[] getLibraries() {
        return new String[] {"H2SL", "uhexen2"};
    }

    /** Resolve the engine by its unique SONAME when APK libraries are not extracted. */
    @Override protected String getMainSharedObject() {
        File extracted = new File(getApplicationInfo().nativeLibraryDir, "libuhexen2.so");
        return extracted.isFile() ? extracted.getAbsolutePath() : "libuhexen2.so";
    }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 32) return new String[0];
        String[] safe = supplied.clone();
        for (String value : safe) {
            if (value == null || value.length() > 4096 || value.indexOf('\0') >= 0) return new String[0];
        }
        return safe;
    }

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        attachTouchControls();
    }

    @Override protected void onPause() {
        releaseAllPressedKeys();
        super.onPause();
    }

    @Override protected void onDestroy() {
        releaseAllPressedKeys();
        super.onDestroy();
    }

    private void attachTouchControls() {
        if (mLayout == null) return;
        FrameLayout overlay = new FrameLayout(this);
        overlay.setClipChildren(false);
        overlay.setClipToPadding(false);
        overlay.setClickable(false);

        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(8), dp(4), dp(8), dp(6));
        panel.setBackgroundColor(0x22000000);

        LinearLayout movement = new LinearLayout(this);
        movement.setOrientation(LinearLayout.HORIZONTAL);
        movement.setGravity(Gravity.CENTER);
        addKeyButton(movement, "◀", 1073741904); // SDLK_LEFT
        addKeyButton(movement, "BACK", 1073741905); // SDLK_DOWN
        addKeyButton(movement, "FORWARD", 1073741906); // SDLK_UP
        addKeyButton(movement, "▶", 1073741903); // SDLK_RIGHT
        panel.addView(movement);

        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        actions.setGravity(Gravity.CENTER);
        addKeyButton(actions, "ATTACK", 1073742048); // SDLK_LCTRL
        addKeyButton(actions, "JUMP", 47);            // SDLK_SLASH: upstream default binds '/' to +jump
        addKeyButton(actions, "USE", 13);             // SDLK_RETURN: upstream default binds ENTER to invuse
        addKeyButton(actions, "CROUCH", 32);          // SDLK_SPACE: upstream default binds SPACE to +crouch
        addKeyButton(actions, "RUN", 1073742049);     // SDLK_LSHIFT
        addKeyButton(actions, "MENU", 27);            // SDLK_ESCAPE
        panel.addView(actions);

        FrameLayout.LayoutParams panelParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        panelParams.bottomMargin = dp(10);
        overlay.addView(panel, panelParams);
        mLayout.addView(overlay, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private void addKeyButton(LinearLayout parent, String label, int keyCode) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextSize(10);
        button.setAllCaps(false);
        button.setAlpha(0.78f);
        button.setMinWidth(dp(50));
        button.setMinHeight(dp(44));
        button.setPadding(dp(4), 0, dp(4), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(58), dp(46));
        params.setMargins(dp(2), dp(2), dp(2), dp(2));
        parent.addView(button, params);
        button.setOnTouchListener((view, event) -> {
            int action = event.getActionMasked();
            if (action == MotionEvent.ACTION_DOWN) {
                if (pressedKeys.add(keyCode)) onNativeKeyDown(keyCode);
                view.setPressed(true);
                return true;
            }
            if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                if (pressedKeys.remove(keyCode)) onNativeKeyUp(keyCode);
                view.setPressed(false);
                return true;
            }
            return true;
        });
    }

    private void releaseAllPressedKeys() {
        for (Integer key : new HashSet<>(pressedKeys)) onNativeKeyUp(key);
        pressedKeys.clear();
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
