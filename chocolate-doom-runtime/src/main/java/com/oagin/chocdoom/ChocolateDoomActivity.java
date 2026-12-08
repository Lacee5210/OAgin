package com.oagin.chocdoom;

import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import com.oagin.chocdoom.sdl.SDLActivity;

import java.io.File;

import java.util.HashSet;
import java.util.Set;

/** SDL entry Activity shared by the four Chocolate Doom game frontends. */
public final class ChocolateDoomActivity extends SDLActivity {
    public static final String EXTRA_ENGINE = "com.oagin.chocdoom.extra.ENGINE";
    public static final String EXTRA_ARGUMENTS = "com.oagin.chocdoom.extra.ARGUMENTS";

    private static final String[] VALID_ENGINES = {"cdoom", "cheretic", "chexen", "cstrife"};
    private final Set<Integer> pressedKeys = new HashSet<>();

    @Override
    protected String[] getLibraries() {
        String engine = getIntent() == null ? "" : getIntent().getStringExtra(EXTRA_ENGINE);
        if (!isAllowedEngine(engine)) engine = "cdoom";
        return new String[] {"CDSL", engine};
    }

    /**
     * SDLActivity normally passes nativeLibraryDir/lib<engine>.so to dlopen.
     * With uncompressed libraries stored directly in the APK that extracted
     * path may not exist. All libraries are already loaded by System.loadLibrary,
     * so the Android linker can resolve the selected engine through its SONAME.
     */
    @Override
    protected String getMainSharedObject() {
        String[] libraries = getLibraries();
        if (libraries.length < 2) {
            throw new IllegalStateException("Chocolate Doom SDL host has no game frontend library.");
        }
        String soname = System.mapLibraryName(libraries[libraries.length - 1]);
        File extracted = new File(getApplicationInfo().nativeLibraryDir, soname);
        return extracted.isFile() ? extracted.getAbsolutePath() : soname;
    }

    @Override
    protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String[] supplied = getIntent().getStringArrayExtra(EXTRA_ARGUMENTS);
        if (supplied == null || supplied.length > 96) return new String[0];
        String[] safe = supplied.clone();
        for (String value : safe) {
            if (value == null || value.length() > 4096 || value.indexOf('\0') >= 0) {
                return new String[0];
            }
        }
        return safe;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        attachTouchControls();
    }

    @Override
    protected void onPause() {
        releaseAllPressedKeys();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        releaseAllPressedKeys();
        super.onDestroy();
    }

    private static boolean isAllowedEngine(String name) {
        if (name == null) return false;
        for (String candidate : VALID_ENGINES) if (candidate.equals(name)) return true;
        return false;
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
        panel.setPadding(8, 4, 8, 6);
        panel.setBackgroundColor(0x22000000);

        LinearLayout movement = new LinearLayout(this);
        movement.setOrientation(LinearLayout.HORIZONTAL);
        movement.setGravity(Gravity.CENTER);
        addKeyButton(movement, "◀", 1073741904); // SDLK_LEFT
        addKeyButton(movement, "▼", 1073741905); // SDLK_DOWN
        addKeyButton(movement, "▲", 1073741906); // SDLK_UP
        addKeyButton(movement, "▶", 1073741903); // SDLK_RIGHT
        panel.addView(movement);

        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        actions.setGravity(Gravity.CENTER);
        addKeyButton(actions, "FIRE", 1073742048); // SDLK_LCTRL
        addKeyButton(actions, "USE", 32);          // SDLK_SPACE
        addKeyButton(actions, "RUN", 1073742049);  // SDLK_LSHIFT
        addKeyButton(actions, "MAP", 9);           // SDLK_TAB
        addKeyButton(actions, "MENU", 27);         // SDLK_ESCAPE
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
        button.setTextSize(11);
        button.setAllCaps(false);
        button.setAlpha(0.78f);
        button.setMinWidth(dp(54));
        button.setMinHeight(dp(46));
        button.setPadding(dp(5), 0, dp(5), 0);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(60), dp(48));
        params.setMargins(dp(3), dp(2), dp(3), dp(2));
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
