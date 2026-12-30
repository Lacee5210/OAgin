package com.oagin.touchcontrols;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.SurfaceView;
import android.view.View;
import android.view.ViewGroup;

import java.lang.ref.WeakReference;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Shared OAgin FPS touch HUD.
 *
 * The view owns the gesture state and visual layout. A game-specific InputSink
 * translates the resulting Android key/mouse events to the engine's input API.
 */
public class OaginTouchControlsView extends View {
    private static final Object ACTIVE_VIEW_LOCK = new Object();
    private static WeakReference<OaginTouchControlsView> activeView = new WeakReference<>(null);

    public interface InputSink {
        void keyDown(int keyCode);
        void keyUp(int keyCode);
        /** Current pressed-button bit mask for every event; SDL derives changed buttons from transitions. */
        void mouse(int buttonState, int action, float x, float y, boolean relative);
        default void movement(float x, float y) { }
        /** Optional lifecycle hook for engines with a dedicated touch-look path. */
        default void lookTouch(int action, float x, float y, float dx, float dy) { }
    }

    /** Per-engine key mapping and per-profile HUD placement/tuning. Zero disables a control. */
    public static final class Config {
        public String profileId = "fps-default";
        public int forwardKey = KeyEvent.KEYCODE_W;
        public int backwardKey = KeyEvent.KEYCODE_S;
        public int leftKey = KeyEvent.KEYCODE_A;
        public int rightKey = KeyEvent.KEYCODE_D;
        public int jumpKey = KeyEvent.KEYCODE_SPACE;
        public int crouchKey = KeyEvent.KEYCODE_C;
        public int reloadKey = KeyEvent.KEYCODE_R;
        public int useKey = KeyEvent.KEYCODE_E;
        public int sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT;
        public int menuKey = KeyEvent.KEYCODE_ESCAPE;
        /** Optional press-and-hold weapon wheel key; zero leaves this control hidden. */
        public int weaponWheelKey = 0;
        public int fireKey = 0;
        public int fireMouseMask = 1;
        public int aimMouseMask = 2;
        public String reloadLabel = "RELOAD";
        public float sensitivity = 1.25f;
        public float opacity = 0.76f;
        public float scale = 1.0f;
        public boolean sprintOnFullForward = true;
        public boolean tapToClickMenus = true;

        public float fireX = 0.885f, fireY = 0.735f;
        public float aimX = 0.715f, aimY = 0.805f;
        public float jumpX = 0.945f, jumpY = 0.525f;
        public float crouchX = 0.815f, crouchY = 0.535f;
        public float reloadX = 0.675f, reloadY = 0.565f;
        public float useX = 0.725f, useY = 0.385f;
        public float menuX = 0.075f, menuY = 0.125f;
        public float weaponWheelX = 0.90f, weaponWheelY = 0.17f;

        public Config copy() {
            Config c = new Config();
            c.profileId = profileId;
            c.forwardKey = forwardKey; c.backwardKey = backwardKey;
            c.leftKey = leftKey; c.rightKey = rightKey;
            c.jumpKey = jumpKey; c.crouchKey = crouchKey;
            c.reloadKey = reloadKey; c.useKey = useKey;
            c.sprintKey = sprintKey; c.menuKey = menuKey; c.fireKey = fireKey;
            c.weaponWheelKey = weaponWheelKey;
            c.fireMouseMask = fireMouseMask; c.aimMouseMask = aimMouseMask;
            c.reloadLabel = reloadLabel;
            c.sensitivity = sensitivity; c.opacity = opacity; c.scale = scale;
            c.sprintOnFullForward = sprintOnFullForward;
            c.tapToClickMenus = tapToClickMenus;
            c.fireX = fireX; c.fireY = fireY; c.aimX = aimX; c.aimY = aimY;
            c.jumpX = jumpX; c.jumpY = jumpY; c.crouchX = crouchX; c.crouchY = crouchY;
            c.reloadX = reloadX; c.reloadY = reloadY; c.useX = useX; c.useY = useY;
            c.menuX = menuX; c.menuY = menuY;
            c.weaponWheelX = weaponWheelX; c.weaponWheelY = weaponWheelY;
            return c;
        }
    }

    private static final int ROLE_LOOK = 1;
    private static final int ROLE_STICK = 2;
    private static final int ROLE_BUTTON = 3;
    private static final int ROLE_IGNORED = 4;
    private static final float STICK_DEAD_ZONE = 0.22f;

    private static final class ButtonDef {
        final String id;
        final String label;
        final int keyCode;
        final int mouseMask;
        final float x;
        final float y;
        final float radiusDp;

        ButtonDef(String id, String label, int keyCode, int mouseMask,
                  float x, float y, float radiusDp) {
            this.id = id; this.label = label; this.keyCode = keyCode;
            this.mouseMask = mouseMask; this.x = x; this.y = y; this.radiusDp = radiusDp;
        }
    }

    private static final class PointerState {
        int role;
        ButtonDef button;
        float startX, startY, lastX, lastY;
        PointerState(int role, float x, float y, ButtonDef button) {
            this.role = role; this.button = button;
            startX = lastX = x; startY = lastY = y;
        }
    }

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final InputSink sink;
    private final Config config;
    private final List<ButtonDef> buttons = new ArrayList<>();
    private final Map<Integer, PointerState> pointers = new HashMap<>();
    private final Map<Integer, Set<Integer>> keyOwners = new HashMap<>();
    private final MouseButtonTracker mouseButtons = new MouseButtonTracker();

    private float density;
    private float stickRadius;
    private float stickCenterX;
    private float stickCenterY;
    private float stickKnobX;
    private float stickKnobY;
    private int stickPointerId = -1;
    private boolean gameplayMode = true;
    private boolean relativeMouseMode = true;
    private boolean cursorVisible;
    private WeakReference<SurfaceView> targetSurfaceView = new WeakReference<>(null);

    private static final class SurfaceCandidate {
        SurfaceView view;
        long visibleArea;
    }

    public OaginTouchControlsView(Context context, Config source, InputSink inputSink) {
        super(context);
        if (inputSink == null) throw new IllegalArgumentException("InputSink is required.");
        sink = inputSink;
        config = source == null ? new Config() : source.copy();
        density = getResources().getDisplayMetrics().density;
        stickRadius = dp(58);
        loadTuning();
        buildButtons();
        setFocusable(false);
        setClickable(true);
        setLayerType(View.LAYER_TYPE_HARDWARE, null);
        setContentDescription("OAgin FPS touch controls. Left thumb moves, right thumb looks, action buttons are on the right.");
        synchronized (ACTIVE_VIEW_LOCK) {
            activeView = new WeakReference<>(this);
        }
    }

    private void buildButtons() {
        buttons.clear();
        addButton("FIRE", "FIRE", config.fireKey, config.fireMouseMask, config.fireX, config.fireY, 37);
        addButton("AIM", "AIM", 0, config.aimMouseMask, config.aimX, config.aimY, 28);
        addButton("JUMP", "JUMP", config.jumpKey, 0, config.jumpX, config.jumpY, 27);
        addButton("CROUCH", "CROUCH", config.crouchKey, 0, config.crouchX, config.crouchY, 26);
        addButton("RELOAD", config.reloadLabel, config.reloadKey, 0, config.reloadX, config.reloadY, 25);
        addButton("USE", "USE", config.useKey, 0, config.useX, config.useY, 25);
        addButton("WEAPON_WHEEL", "WHEEL", config.weaponWheelKey, 0,
                config.weaponWheelX, config.weaponWheelY, 24);
        addButton("MENU", "MENU", config.menuKey, 0, config.menuX, config.menuY, 21);
    }

    private void addButton(String id, String label, int key, int mouseMask,
                           float x, float y, float radiusDp) {
        if (key == 0 && mouseMask == 0) return;
        buttons.add(new ButtonDef(id, label, key, mouseMask, x, y, radiusDp));
    }

    private void loadTuning() {
        String id = config.profileId == null ? "fps-default" : config.profileId;
        String prefsName = "oagin_touch_hud_" + id.replaceAll("[^A-Za-z0-9._-]", "_");
        SharedPreferences prefs = getContext().getSharedPreferences(prefsName, Context.MODE_PRIVATE);
        config.scale = clamp(prefs.getFloat("scale", config.scale), 0.70f, 1.45f);
        config.opacity = clamp(prefs.getFloat("opacity", config.opacity), 0.25f, 1.0f);
        config.sensitivity = clamp(prefs.getFloat("sensitivity", config.sensitivity), 0.35f, 3.0f);
    }

    /** Persist HUD tuning for this game profile. Values are clamped to safe, usable ranges. */
    public void setTuning(float scale, float opacity, float sensitivity) {
        config.scale = clamp(scale, 0.70f, 1.45f);
        config.opacity = clamp(opacity, 0.25f, 1.0f);
        config.sensitivity = clamp(sensitivity, 0.35f, 3.0f);
        String id = config.profileId == null ? "fps-default" : config.profileId;
        String prefsName = "oagin_touch_hud_" + id.replaceAll("[^A-Za-z0-9._-]", "_");
        getContext().getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit()
                .putFloat("scale", config.scale)
                .putFloat("opacity", config.opacity)
                .putFloat("sensitivity", config.sensitivity)
                .apply();
        invalidate();
    }

    public Config getConfig() { return config.copy(); }

    /**
     * Explicit engine/game state. Relative mouse mode and cursor visibility are tracked
     * independently because several engines keep relative mode enabled while showing menus.
     */
    public void setGameplayMode(boolean enabled) {
        relativeMouseMode = enabled;
        updateGameplayMode();
    }

    private void setRelativeMouseMode(boolean enabled) {
        relativeMouseMode = enabled;
        updateGameplayMode();
    }

    private void setCursorVisible(boolean visible) {
        cursorVisible = visible;
        updateGameplayMode();
    }

    private void updateGameplayMode() {
        boolean enabled = relativeMouseMode && !cursorVisible;
        if (gameplayMode == enabled) return;
        if (!enabled) releaseAll();
        gameplayMode = enabled;
        invalidate();
    }

    private static OaginTouchControlsView activeView() {
        synchronized (ACTIVE_VIEW_LOCK) {
            return activeView.get();
        }
    }

    /** Release all synthetic keys/buttons when the hosting engine is paused. */
    public static void releaseActiveView() {
        OaginTouchControlsView view = activeView();
        if (view != null) view.post(view::releaseAll);
    }

    /** SDL reports relative mode separately from its cursor visibility state. */
    public static void setRelativeMouseModeForActiveView(boolean enabled) {
        OaginTouchControlsView view = activeView();
        if (view != null) view.post(() -> view.setRelativeMouseMode(enabled));
    }

    /** SDL invokes this when it selects a real system/custom cursor or its hidden cursor. */
    public static void setCursorVisibleForActiveView(boolean visible) {
        OaginTouchControlsView view = activeView();
        if (view != null) view.post(() -> view.setCursorVisible(visible));
    }

    /** Backwards-compatible entry point for older engine-specific SDL bridges. */
    public static void setGameplayModeForActiveView(boolean enabled) {
        setRelativeMouseModeForActiveView(enabled);
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        targetSurfaceView.clear();
    }

    @Override protected void onDetachedFromWindow() {
        releaseAll();
        targetSurfaceView.clear();
        synchronized (ACTIVE_VIEW_LOCK) {
            if (activeView.get() == this) activeView.clear();
        }
        super.onDetachedFromWindow();
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        if (!gameplayMode) return;
        float width = getWidth();
        float height = getHeight();
        float defaultX = width * 0.145f;
        float defaultY = height * 0.775f;
        float cx = stickPointerId == -1 ? defaultX : stickCenterX;
        float cy = stickPointerId == -1 ? defaultY : stickCenterY;
        float r = stickRadius * config.scale;

        paint.setStyle(Paint.Style.FILL);
        paint.setColor(alphaColor(46, 118, 132, 150));
        canvas.drawCircle(cx, cy, r, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(dp(2));
        paint.setColor(alphaColor(176, 230, 238, 246));
        canvas.drawCircle(cx, cy, r, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(alphaColor(100, 220, 230, 240));
        canvas.drawCircle(stickPointerId == -1 ? cx : stickKnobX,
                stickPointerId == -1 ? cy : stickKnobY, dp(25) * config.scale, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(dp(1.4f));
        paint.setColor(alphaColor(190, 245, 248, 255));
        canvas.drawCircle(stickPointerId == -1 ? cx : stickKnobX,
                stickPointerId == -1 ? cy : stickKnobY, dp(25) * config.scale, paint);

        for (ButtonDef button : buttons) drawButton(canvas, button, width, height);
    }

    private void drawButton(Canvas canvas, ButtonDef button, float width, float height) {
        float x = width * button.x;
        float y = height * button.y;
        float radius = dp(button.radiusDp) * config.scale;
        boolean pressed = isButtonPressed(button);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(pressed ? alphaColor(154, 242, 151, 59) : alphaColor(66, 104, 119, 139));
        canvas.drawCircle(x, y, radius, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(dp(2));
        paint.setColor(alphaColor(pressed ? 235 : 180, 238, 244, 250));
        canvas.drawCircle(x, y, radius, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(dp(button.label.length() > 5 ? 8.5f : 10f) * config.scale);
        paint.setColor(alphaColor(232, 255, 255, 255));
        canvas.drawText(button.label, x, y + dp(3) * config.scale, paint);
    }

    private boolean isButtonPressed(ButtonDef button) {
        for (PointerState state : pointers.values()) {
            if (state.role == ROLE_BUTTON && state.button == button) return true;
        }
        return false;
    }

    private int alphaColor(int baseAlpha, int red, int green, int blue) {
        return android.graphics.Color.argb(
                Math.max(0, Math.min(255, Math.round(baseAlpha * config.opacity))),
                red, green, blue);
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
        int index = event.getActionIndex();

        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
            int id = event.getPointerId(index);
            float x = event.getX(index);
            float y = event.getY(index);
            ButtonDef button = gameplayMode ? findButton(x, y) : null;
            int role;
            if (!gameplayMode) {
                // In menus the transparent overlay acts only as a mouse/cursor surface.
                role = ROLE_LOOK;
            } else if (button != null) {
                role = ROLE_BUTTON;
            } else if (isInStickZone(x, y) && stickPointerId == -1) {
                role = ROLE_STICK;
                stickPointerId = id;
                stickCenterX = x;
                stickCenterY = y;
                stickKnobX = x;
                stickKnobY = y;
            } else {
                // Anything outside the free left stick can still operate menus or
                // act as a camera/look surface; do not make the HUD a dead touch layer.
                role = ROLE_LOOK;
            }
            PointerState state = new PointerState(role, x, y, button);
            pointers.put(id, state);
            if (role == ROLE_LOOK) {
                float[] mapped = mapTouchToSurface(x, y, 0f, 0f);
                sink.lookTouch(MotionEvent.ACTION_DOWN, mapped[0], mapped[1], 0f, 0f);
                if (!gameplayMode) {
                    sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE,
                            mapped[0], mapped[1], false);
                }
            }
            if (role == ROLE_BUTTON) pressButton(id, button, x, y);
            else if (role == ROLE_STICK) updateStick(id, x, y);
            invalidate();
            return true;
        }

        if (action == MotionEvent.ACTION_MOVE) {
            for (int i = 0; i < event.getPointerCount(); i++) {
                int id = event.getPointerId(i);
                PointerState state = pointers.get(id);
                if (state == null) continue;
                float x = event.getX(i);
                float y = event.getY(i);
                float dx = x - state.lastX;
                float dy = y - state.lastY;
                boolean mouseButtonPointer = state.role == ROLE_BUTTON
                        && state.button != null && state.button.mouseMask != 0;
                int pointerMouseMask = mouseButtonPointer ? state.button.mouseMask : 0;
                if (OaginTouchMotionRouter.shouldDispatchRelativeLook(
                        gameplayMode, state.role == ROLE_LOOK, mouseButtonPointer,
                        pointerMouseMask, dx, dy, dp(0.35f))) {
                    // A held FIRE/AIM pointer remains a camera pointer while it moves.
                    // Preserve the full held-button mask so SDL sees movement + fire
                    // in the same event stream; keyboard-only buttons remain excluded.
                    float[] mapped = mapTouchToSurface(x, y, dx, dy);
                    sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE,
                            mapped[2] * config.sensitivity, mapped[3] * config.sensitivity, true);
                    sink.lookTouch(MotionEvent.ACTION_MOVE, mapped[0], mapped[1], mapped[2], mapped[3]);
                } else if (state.role == ROLE_LOOK && !gameplayMode
                        && (Math.abs(dx) + Math.abs(dy) > dp(0.35f))) {
                    // Menu cursor positions are transformed from HUD-local coordinates
                    // to the actual SDL surface buffer, not assumed to be 1:1.
                    float[] mapped = mapTouchToSurface(x, y, dx, dy);
                    sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE,
                            mapped[0], mapped[1], false);
                    sink.lookTouch(MotionEvent.ACTION_MOVE, mapped[0], mapped[1], mapped[2], mapped[3]);
                } else if (state.role == ROLE_STICK) {
                    updateStick(id, x, y);
                }
                state.lastX = x;
                state.lastY = y;
            }
            invalidate();
            return true;
        }

        if (action == MotionEvent.ACTION_CANCEL) {
            releaseAll();
            return true;
        }

        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP) {
            int id = event.getPointerId(index);
            PointerState state = pointers.remove(id);
            float x = event.getX(index);
            float y = event.getY(index);
            if (state != null) {
                if (state.role == ROLE_BUTTON) releaseButton(id, state.button, x, y);
                else if (state.role == ROLE_STICK) {
                    releasePointerKeys(id);
                    sink.movement(0f, 0f);
                    if (stickPointerId == id) stickPointerId = -1;
                    stickKnobX = stickKnobY = 0;
                } else if (state.role == ROLE_LOOK) {
                    float[] mapped = mapTouchToSurface(x, y, 0f, 0f);
                    sink.lookTouch(MotionEvent.ACTION_UP, mapped[0], mapped[1], 0f, 0f);
                    if (!gameplayMode && config.tapToClickMenus
                            && Math.hypot(x - state.startX, y - state.startY) < dp(18)) {
                        clickAt(x, y);
                    }
                }
            }
            invalidate();
            return true;
        }
        return true;
    }

    private boolean isInStickZone(float x, float y) {
        return x < getWidth() * 0.40f && y > getHeight() * 0.43f;
    }

    private ButtonDef findButton(float x, float y) {
        ButtonDef nearest = null;
        float nearestDistanceSquared = Float.MAX_VALUE;
        for (ButtonDef button : buttons) {
            float cx = getWidth() * button.x;
            float cy = getHeight() * button.y;
            float hitRadius = dp(button.radiusDp * 1.38f) * config.scale;
            float dx = x - cx;
            float dy = y - cy;
            float distanceSquared = dx * dx + dy * dy;
            float hitRadiusSquared = hitRadius * hitRadius;
            if (TouchButtonHitTest.shouldSelect(
                    distanceSquared, hitRadiusSquared, nearestDistanceSquared)) {
                nearest = button;
                nearestDistanceSquared = distanceSquared;
            }
        }
        return nearest;
    }

    private void updateStick(int pointerId, float x, float y) {
        float dx = x - stickCenterX;
        float dy = y - stickCenterY;
        double distance = Math.hypot(dx, dy);
        float limit = stickRadius * config.scale;
        if (distance > limit && distance > 0) {
            dx = (float) (dx * limit / distance);
            dy = (float) (dy * limit / distance);
        }
        stickKnobX = stickCenterX + dx;
        stickKnobY = stickCenterY + dy;
        float nx = dx / Math.max(1f, limit);
        float ny = dy / Math.max(1f, limit);
        sink.movement(nx, ny);
        setPointerKey(pointerId, config.forwardKey, ny < -STICK_DEAD_ZONE);
        setPointerKey(pointerId, config.backwardKey, ny > STICK_DEAD_ZONE);
        setPointerKey(pointerId, config.leftKey, nx < -STICK_DEAD_ZONE);
        setPointerKey(pointerId, config.rightKey, nx > STICK_DEAD_ZONE);
        if (config.sprintOnFullForward) {
            setPointerKey(pointerId, config.sprintKey, ny < -0.78f);
        }
    }

    private void pressButton(int pointerId, ButtonDef button, float x, float y) {
        if (button == null) return;
        if (button.keyCode != 0) setPointerKey(pointerId, button.keyCode, true);
        if (button.mouseMask != 0) {
            setPointerMouse(pointerId, button.mouseMask, true, x, y);
            float[] mapped = mapTouchToSurface(x, y, 0f, 0f);
            sink.lookTouch(MotionEvent.ACTION_DOWN, mapped[0], mapped[1], 0f, 0f);
        }
    }

    private void releaseButton(int pointerId, ButtonDef button, float x, float y) {
        if (button == null) return;
        if (button.keyCode != 0) setPointerKey(pointerId, button.keyCode, false);
        if (button.mouseMask != 0) {
            float[] mapped = mapTouchToSurface(x, y, 0f, 0f);
            sink.lookTouch(MotionEvent.ACTION_UP, mapped[0], mapped[1], 0f, 0f);
            setPointerMouse(pointerId, button.mouseMask, false, x, y);
        }
    }

    private void setPointerKey(int pointerId, int keyCode, boolean down) {
        if (keyCode == 0) return;
        Set<Integer> owners = keyOwners.get(keyCode);
        if (down) {
            if (owners == null) {
                owners = new HashSet<>();
                keyOwners.put(keyCode, owners);
            }
            if (owners.add(pointerId) && owners.size() == 1) sink.keyDown(keyCode);
        } else if (owners != null && owners.remove(pointerId) && owners.isEmpty()) {
            keyOwners.remove(keyCode);
            sink.keyUp(keyCode);
        }
    }

    private void releasePointerKeys(int pointerId) {
        for (Integer key : new HashSet<>(keyOwners.keySet())) {
            Set<Integer> owners = keyOwners.get(key);
            if (owners != null && owners.remove(pointerId) && owners.isEmpty()) {
                keyOwners.remove(key);
                sink.keyUp(key);
            }
        }
    }

    /**
     * Dispatch a synthetic mouse-button edge without moving the gameplay cursor.
     *
     * Touch coordinates on the FIRE/AIM controls belong to the HUD, not to the
     * game's mouse surface. Sending them as absolute positions while SDL is in
     * relative gameplay mode can warp the captured pointer to the button and
     * cause an unintended camera turn when firing. Relative button edges carry
     * a zero motion delta; menu clicks continue to use absolute coordinates.
     */
    private void sendMouseButtonTransition(int buttonState, int action, float x, float y) {
        boolean relative = gameplayMode;
        float eventX = relative ? 0f : x;
        float eventY = relative ? 0f : y;
        if (!relative) {
            float[] mapped = mapTouchToSurface(eventX, eventY, 0f, 0f);
            eventX = mapped[0];
            eventY = mapped[1];
        }
        sink.mouse(buttonState, action, eventX, eventY, relative);
    }

    private void setPointerMouse(int pointerId, int mask, boolean down, float x, float y) {
        mouseButtons.setPointerButton(pointerId, mask, down, (buttonState, pressed) ->
                sendMouseButtonTransition(buttonState,
                        pressed ? MotionEvent.ACTION_DOWN : MotionEvent.ACTION_UP, x, y));
    }

    private void clickAt(float x, float y) {
        if (gameplayMode || (mouseButtons.getButtonState() & 1) != 0) return;
        float[] mapped = mapTouchToSurface(x, y, 0f, 0f);
        float absoluteX = mapped[0];
        float absoluteY = mapped[1];
        // Deliver the final transformed surface position immediately before the click.
        // This avoids stale coordinates when the final MotionEvent was coalesced.
        sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_MOVE, absoluteX, absoluteY, false);
        int clickedState = mouseButtons.getButtonState() | 1;
        sink.mouse(clickedState, MotionEvent.ACTION_DOWN, absoluteX, absoluteY, false);
        sink.mouse(mouseButtons.getButtonState(), MotionEvent.ACTION_UP, absoluteX, absoluteY, false);
    }

    /** Release every synthetic key/button before pause, destroy, focus loss or cancellation. */
    public void releaseAll() {
        for (Integer key : new HashSet<>(keyOwners.keySet())) sink.keyUp(key);
        keyOwners.clear();
        mouseButtons.releaseAll((buttonState, pressed) ->
                sendMouseButtonTransition(buttonState, MotionEvent.ACTION_UP, 0f, 0f));
        for (PointerState state : pointers.values()) {
            boolean cameraPointer = state.role == ROLE_LOOK
                    || (state.role == ROLE_BUTTON && state.button != null && state.button.mouseMask != 0);
            if (cameraPointer) {
                float[] mapped = mapTouchToSurface(state.lastX, state.lastY, 0f, 0f);
                sink.lookTouch(MotionEvent.ACTION_CANCEL, mapped[0], mapped[1], 0f, 0f);
            }
        }
        pointers.clear();
        sink.movement(0f, 0f);
        stickPointerId = -1;
        stickKnobX = stickKnobY = 0;
        invalidate();
    }

    /**
     * Resolve the visible SDL SurfaceView under this HUD and map local touch coordinates
     * to the surface's actual buffer pixels. If an engine does not expose a SurfaceView,
     * retain the existing 1:1 local-coordinate contract.
     */
    private float[] mapTouchToSurface(float x, float y, float dx, float dy) {
        SurfaceView surface = resolveTargetSurface();
        if (surface == null || getWidth() <= 0 || getHeight() <= 0
                || surface.getWidth() <= 0 || surface.getHeight() <= 0) {
            return new float[]{x, y, dx, dy};
        }

        int[] sourceLocation = new int[2];
        int[] targetLocation = new int[2];
        getLocationOnScreen(sourceLocation);
        surface.getLocationOnScreen(targetLocation);

        Rect surfaceFrame = surface.getHolder().getSurfaceFrame();
        int surfaceWidth = surfaceFrame == null || surfaceFrame.width() <= 0
                ? surface.getWidth() : surfaceFrame.width();
        int surfaceHeight = surfaceFrame == null || surfaceFrame.height() <= 0
                ? surface.getHeight() : surfaceFrame.height();
        float sourceScaleX = positiveScale(getScaleX());
        float sourceScaleY = positiveScale(getScaleY());
        float targetScaleX = positiveScale(surface.getScaleX());
        float targetScaleY = positiveScale(surface.getScaleY());

        return new float[]{
                OaginTouchCoordinateMapper.mapAbsolute(x, sourceLocation[0], sourceScaleX,
                        targetLocation[0], targetScaleX, surface.getWidth(), surfaceWidth),
                OaginTouchCoordinateMapper.mapAbsolute(y, sourceLocation[1], sourceScaleY,
                        targetLocation[1], targetScaleY, surface.getHeight(), surfaceHeight),
                OaginTouchCoordinateMapper.mapRelativeDelta(dx, sourceScaleX, targetScaleX,
                        surface.getWidth(), surfaceWidth),
                OaginTouchCoordinateMapper.mapRelativeDelta(dy, sourceScaleY, targetScaleY,
                        surface.getHeight(), surfaceHeight)
        };
    }

    private static float positiveScale(float scale) {
        return scale > 0f && !Float.isNaN(scale) && !Float.isInfinite(scale) ? scale : 1f;
    }

    private SurfaceView resolveTargetSurface() {
        SurfaceView cached = targetSurfaceView.get();
        if (cached != null && cached.isAttachedToWindow()
                && cached.getRootView() == getRootView() && cached.isShown()) {
            return cached;
        }

        Rect overlayBounds = new Rect();
        if (!getGlobalVisibleRect(overlayBounds)) return null;
        SurfaceCandidate candidate = new SurfaceCandidate();
        findTargetSurface(getRootView(), overlayBounds, candidate);
        targetSurfaceView = new WeakReference<>(candidate.view);
        return candidate.view;
    }

    private void findTargetSurface(View current, Rect overlayBounds, SurfaceCandidate best) {
        if (current instanceof SurfaceView && current.isShown()) {
            Rect visibleSurface = new Rect();
            if (current.getGlobalVisibleRect(visibleSurface) && visibleSurface.intersect(overlayBounds)) {
                long area = (long) visibleSurface.width() * visibleSurface.height();
                if (area > best.visibleArea) {
                    best.visibleArea = area;
                    best.view = (SurfaceView) current;
                }
            }
        }
        if (current instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) current;
            for (int i = 0; i < group.getChildCount(); i++) {
                findTargetSurface(group.getChildAt(i), overlayBounds, best);
            }
        }
    }

    private float dp(float value) { return value * density; }

    private static float clamp(float value, float min, float max) {
        return Math.max(min, Math.min(max, value));
    }
}
