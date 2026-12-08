package com.oagin.openjk;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;

import com.oagin.openjk.sdl.SDLActivity;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/** Lightweight transparent touch overlay; all game input is forwarded through SDL's Android API. */
final class OpenJkTouchControls extends View {
    private static final int ROLE_LOOK = 1;
    private static final int ROLE_STICK = 2;
    private static final int ROLE_FIRE = 3;
    private static final int ROLE_JUMP = 4;
    private static final int ROLE_USE = 5;
    private static final int ROLE_CROUCH = 6;
    private static final int ROLE_FORCE = 7;
    private static final int ROLE_IGNORED = 8;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Map<Integer, Integer> pointerRoles = new HashMap<>();
    private final Map<Integer, float[]> lastPoints = new HashMap<>();
    private final Map<Integer, float[]> startPoints = new HashMap<>();
    private final Map<Integer, Set<Integer>> keyPointerOwners = new HashMap<>();
    private int primaryMousePressCount;
    private int stickPointerId = -1;
    private float density;
    private float stickX;
    private float stickY;
    private float stickRadius;
    private float buttonRadius;

    OpenJkTouchControls(Context context) {
        super(context);
        density = getResources().getDisplayMetrics().density;
        stickRadius = 58f * density;
        buttonRadius = 26f * density;
        setFocusable(false);
        setClickable(true);
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        float width = getWidth();
        float height = getHeight();
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(2f * density);
        paint.setColor(0x66ffffff);
        canvas.drawCircle(105f * density, height - 112f * density, stickRadius, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0x44999999);
        canvas.drawCircle(stickX == 0 && stickY == 0 ? 105f * density : stickX,
                stickX == 0 && stickY == 0 ? height - 112f * density : stickY,
                25f * density, paint);

        drawButton(canvas, width - 90f * density, height - 102f * density, "FIRE");
        drawButton(canvas, width - 175f * density, height - 72f * density, "JUMP");
        drawButton(canvas, width - 250f * density, height - 108f * density, "USE");
        drawButton(canvas, width - 170f * density, height - 178f * density, "CROUCH");
        drawButton(canvas, width - 82f * density, height - 205f * density, "FORCE");
    }

    private void drawButton(Canvas canvas, float x, float y, String label) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0x44777777);
        canvas.drawCircle(x, y, buttonRadius * 1.35f, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(2f * density);
        paint.setColor(0x88ffffff);
        canvas.drawCircle(x, y, buttonRadius * 1.35f, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0xffeeeeee);
        paint.setTextSize(9f * density);
        paint.setTextAlign(Paint.Align.CENTER);
        canvas.drawText(label, x, y + 3f * density, paint);
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        final int action = event.getActionMasked();
        final int actionIndex = event.getActionIndex();
        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
            int id = event.getPointerId(actionIndex);
            float x = event.getX(actionIndex);
            float y = event.getY(actionIndex);
            int role = classify(x, y);
            // Only one pointer owns the virtual movement stick. Ignore additional
            // touches in that region so they cannot fight over WASD or create menu taps.
            if (role == ROLE_STICK) {
                if (stickPointerId == -1) stickPointerId = id;
                else role = ROLE_IGNORED;
            }
            pointerRoles.put(id, role);
            lastPoints.put(id, new float[] {x, y});
            startPoints.put(id, new float[] {x, y});
            if (role == ROLE_FIRE) mouseButton(true, x, y);
            else if (role == ROLE_JUMP) setPointerKey(id, KeyEvent.KEYCODE_SPACE, true);
            else if (role == ROLE_USE) setPointerKey(id, KeyEvent.KEYCODE_F, true);
            else if (role == ROLE_CROUCH) setPointerKey(id, KeyEvent.KEYCODE_C, true);
            else if (role == ROLE_FORCE) setPointerKey(id, KeyEvent.KEYCODE_Q, true);
            else if (role == ROLE_STICK) updateStick(id, x, y);
            invalidate();
            return true;
        }

        if (action == MotionEvent.ACTION_MOVE) {
            for (int i = 0; i < event.getPointerCount(); i++) {
                int id = event.getPointerId(i);
                Integer role = pointerRoles.get(id);
                if (role == null) continue;
                float x = event.getX(i);
                float y = event.getY(i);
                float[] previous = lastPoints.get(id);
                if (role == ROLE_LOOK && previous != null) {
                    float dx = x - previous[0];
                    float dy = y - previous[1];
                    if (Math.abs(dx) + Math.abs(dy) > 0.5f * density) {
                        SDLActivity.onNativeMouse(primaryMousePressCount > 0 ? 1 : 0,
                                MotionEvent.ACTION_MOVE, dx, dy, true);
                    }
                } else if (role == ROLE_STICK) {
                    updateStick(id, x, y);
                }
                lastPoints.put(id, new float[] {x, y});
            }
            invalidate();
            return true;
        }

        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP
                || action == MotionEvent.ACTION_CANCEL) {
            if (action == MotionEvent.ACTION_CANCEL) {
                releaseAll();
            } else {
                int id = event.getPointerId(actionIndex);
                Integer role = pointerRoles.remove(id);
                float x = event.getX(actionIndex);
                float y = event.getY(actionIndex);
                float[] start = startPoints.remove(id);
                lastPoints.remove(id);
                if (role != null) {
                    if (role == ROLE_FIRE) mouseButton(false, x, y);
                    else if (role == ROLE_JUMP) setPointerKey(id, KeyEvent.KEYCODE_SPACE, false);
                    else if (role == ROLE_USE) setPointerKey(id, KeyEvent.KEYCODE_F, false);
                    else if (role == ROLE_CROUCH) setPointerKey(id, KeyEvent.KEYCODE_C, false);
                    else if (role == ROLE_FORCE) setPointerKey(id, KeyEvent.KEYCODE_Q, false);
                    else if (role == ROLE_STICK) {
                        releasePointerKeys(id);
                        if (id == stickPointerId) stickPointerId = -1;
                        stickX = 0;
                        stickY = 0;
                    }
                }
                if (role == ROLE_LOOK && start != null
                        && Math.hypot(x - start[0], y - start[1]) < 18f * density) {
                    // Tap-to-select for menus, independent from the explicit FIRE control.
                    mouseButton(true, x, y);
                    mouseButton(false, x, y);
                }
            }
            invalidate();
            return true;
        }
        return true;
    }

    private int classify(float x, float y) {
        float width = getWidth();
        float height = getHeight();
        if (x < width * 0.40f && y > height * 0.52f) return ROLE_STICK;
        if (near(x, y, width - 90f * density, height - 102f * density)) return ROLE_FIRE;
        if (near(x, y, width - 175f * density, height - 72f * density)) return ROLE_JUMP;
        if (near(x, y, width - 250f * density, height - 108f * density)) return ROLE_USE;
        if (near(x, y, width - 170f * density, height - 178f * density)) return ROLE_CROUCH;
        if (near(x, y, width - 82f * density, height - 205f * density)) return ROLE_FORCE;
        return ROLE_LOOK;
    }

    private boolean near(float x, float y, float cx, float cy) {
        float radius = buttonRadius * 1.6f;
        return Math.hypot(x - cx, y - cy) <= radius;
    }

    private void updateStick(int pointerId, float x, float y) {
        float cx = 105f * density;
        float cy = getHeight() - 112f * density;
        float dx = x - cx;
        float dy = y - cy;
        double length = Math.hypot(dx, dy);
        if (length > stickRadius) {
            dx = (float) (dx * stickRadius / length);
            dy = (float) (dy * stickRadius / length);
        }
        stickX = cx + dx;
        stickY = cy + dy;
        setPointerKey(pointerId, KeyEvent.KEYCODE_W, dy < -stickRadius * 0.25f);
        setPointerKey(pointerId, KeyEvent.KEYCODE_S, dy > stickRadius * 0.25f);
        setPointerKey(pointerId, KeyEvent.KEYCODE_A, dx < -stickRadius * 0.25f);
        setPointerKey(pointerId, KeyEvent.KEYCODE_D, dx > stickRadius * 0.25f);
    }

    /** Tracks which finger owns each SDL key so one finger cannot release another's key. */
    private void setPointerKey(int pointerId, int keyCode, boolean down) {
        Set<Integer> owners = keyPointerOwners.get(keyCode);
        if (down) {
            if (owners == null) {
                owners = new HashSet<>();
                keyPointerOwners.put(keyCode, owners);
            }
            if (owners.add(pointerId) && owners.size() == 1) {
                SDLActivity.onNativeKeyDown(keyCode);
            }
        } else if (owners != null && owners.remove(pointerId) && owners.isEmpty()) {
            keyPointerOwners.remove(keyCode);
            SDLActivity.onNativeKeyUp(keyCode);
        }
    }

    private void releasePointerKeys(int pointerId) {
        for (Map.Entry<Integer, Set<Integer>> entry : new HashMap<>(keyPointerOwners).entrySet()) {
            Set<Integer> owners = keyPointerOwners.get(entry.getKey());
            if (owners != null && owners.remove(pointerId) && owners.isEmpty()) {
                keyPointerOwners.remove(entry.getKey());
                SDLActivity.onNativeKeyUp(entry.getKey());
            }
        }
    }

    private void mouseButton(boolean down, float x, float y) {
        // SDL expects the new mouse-button state mask, not a button identifier. Count
        // simultaneous FIRE/menu pointer owners so one finger cannot release another.
        if (down) {
            primaryMousePressCount++;
            if (primaryMousePressCount == 1) {
                SDLActivity.onNativeMouse(1, MotionEvent.ACTION_DOWN, x, y, false);
            }
        } else if (primaryMousePressCount > 0) {
            primaryMousePressCount--;
            if (primaryMousePressCount == 0) {
                SDLActivity.onNativeMouse(0, MotionEvent.ACTION_UP, x, y, false);
            }
        }
    }

    void releaseAll() {
        // The native input loop must see one release for every logically held key/button.
        for (Integer keyCode : new HashSet<>(keyPointerOwners.keySet())) {
            SDLActivity.onNativeKeyUp(keyCode);
        }
        keyPointerOwners.clear();
        if (primaryMousePressCount > 0) {
            primaryMousePressCount = 0;
            SDLActivity.onNativeMouse(0, MotionEvent.ACTION_UP, 0f, 0f, false);
        }
        pointerRoles.clear();
        lastPoints.clear();
        startPoints.clear();
        stickPointerId = -1;
        stickX = 0;
        stickY = 0;
    }
}
