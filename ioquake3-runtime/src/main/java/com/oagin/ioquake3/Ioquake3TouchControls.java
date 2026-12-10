package com.oagin.ioquake3;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.MotionEvent;
import android.view.View;

import com.oagin.ioquake3.sdl.SDLActivity;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * Quake-style multitouch layout: virtual movement stick on the left,
 * free-look drag area on the right, and individually mapped action buttons.
 * All inputs are delivered through SDL's native Android input bridge.
 */
final class Ioquake3TouchControls extends View {
    private static final int ROLE_LOOK = 1;
    private static final int ROLE_STICK = 2;
    private static final int ROLE_FIRE = 3;
    private static final int ROLE_JUMP = 4;
    private static final int ROLE_USE = 5;
    private static final int ROLE_CROUCH = 6;
    private static final int ROLE_NEXT_WEAPON = 7;
    private static final int ROLE_SCORE = 8;
    private static final int ROLE_MENU = 9;
    private static final int ROLE_IGNORED = 10;

    private static final int KEY_FORWARD = 'w';
    private static final int KEY_BACK = 's';
    private static final int KEY_LEFT = 'a';
    private static final int KEY_RIGHT = 'd';
    private static final int KEY_RUN = 1073742049; // SDLK_LSHIFT
    private static final int KEY_JUMP = 32;
    private static final int KEY_USE = 'e';
    private static final int KEY_CROUCH = 'c';
    private static final int KEY_NEXT_WEAPON = ']';
    private static final int KEY_SCORE = 9; // TAB
    private static final int KEY_MENU = 27; // ESC

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Map<Integer, Integer> pointerRoles = new HashMap<>();
    private final Map<Integer, float[]> lastPoints = new HashMap<>();
    private final Map<Integer, float[]> startPoints = new HashMap<>();
    private final Map<Integer, Set<Integer>> keyPointerOwners = new HashMap<>();
    private final float density;
    private final float stickRadius;
    private final float buttonRadius;

    private int stickPointerId = -1;
    private int primaryMousePressCount;
    private float stickX;
    private float stickY;

    Ioquake3TouchControls(Context context) {
        super(context);
        density = getResources().getDisplayMetrics().density;
        stickRadius = 54f * density;
        buttonRadius = 19f * density;
        setFocusable(false);
        setClickable(true);
        setBackgroundColor(0x00000000);
        setContentDescription("OpenArena touch controls. Move with the left virtual stick and drag the right side to look.");
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        float width = getWidth();
        float height = getHeight();
        if (width <= 0 || height <= 0) return;

        float baseX = stickBaseX();
        float baseY = stickBaseY();

        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0x226f7d8c);
        canvas.drawCircle(baseX, baseY, stickRadius, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(2f * density);
        paint.setColor(0x88ffffff);
        canvas.drawCircle(baseX, baseY, stickRadius, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0x667f8994);
        float knobX = stickPointerId == -1 ? baseX : stickX;
        float knobY = stickPointerId == -1 ? baseY : stickY;
        canvas.drawCircle(knobX, knobY, 24f * density, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setColor(0xbbe8edf2);
        canvas.drawCircle(knobX, knobY, 24f * density, paint);

        drawButton(canvas, fireX(), fireY(), "FIRE", true);
        drawButton(canvas, jumpX(), jumpY(), "JUMP", false);
        drawButton(canvas, useX(), useY(), "USE", false);
        drawButton(canvas, crouchX(), crouchY(), "CROUCH", false);
        drawButton(canvas, nextWeaponX(), nextWeaponY(), "NEXT", false);
        drawButton(canvas, scoreX(), scoreY(), "SCORE", false);
        drawButton(canvas, menuX(), menuY(), "MENU", false);
    }

    private void drawButton(Canvas canvas, float x, float y, String label, boolean primary) {
        float radius = buttonRadius * (primary ? 1.42f : 1.18f);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(primary ? 0x667c573e : 0x555f6975);
        canvas.drawCircle(x, y, radius, paint);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(2f * density);
        paint.setColor(0xaaffffff);
        canvas.drawCircle(x, y, radius, paint);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0xfff4f5f6);
        paint.setTextSize((primary ? 10f : 8.5f) * density);
        paint.setTextAlign(Paint.Align.CENTER);
        canvas.drawText(label, x, y + 3f * density, paint);
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
        int actionIndex = event.getActionIndex();

        if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) {
            int id = event.getPointerId(actionIndex);
            float x = event.getX(actionIndex);
            float y = event.getY(actionIndex);
            int role = classify(x, y);

            if (role == ROLE_STICK) {
                if (stickPointerId == -1) stickPointerId = id;
                else role = ROLE_IGNORED;
            }

            pointerRoles.put(id, role);
            lastPoints.put(id, new float[] {x, y});
            startPoints.put(id, new float[] {x, y});

            if (role == ROLE_FIRE) mouseButton(true, x, y);
            else if (role == ROLE_JUMP) setPointerKey(id, KEY_JUMP, true);
            else if (role == ROLE_USE) setPointerKey(id, KEY_USE, true);
            else if (role == ROLE_CROUCH) setPointerKey(id, KEY_CROUCH, true);
            else if (role == ROLE_NEXT_WEAPON) setPointerKey(id, KEY_NEXT_WEAPON, true);
            else if (role == ROLE_SCORE) setPointerKey(id, KEY_SCORE, true);
            else if (role == ROLE_MENU) setPointerKey(id, KEY_MENU, true);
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
                                MotionEvent.ACTION_MOVE, dx * 1.35f, dy * 1.35f, true);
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
                    else if (role == ROLE_JUMP) setPointerKey(id, KEY_JUMP, false);
                    else if (role == ROLE_USE) setPointerKey(id, KEY_USE, false);
                    else if (role == ROLE_CROUCH) setPointerKey(id, KEY_CROUCH, false);
                    else if (role == ROLE_NEXT_WEAPON) setPointerKey(id, KEY_NEXT_WEAPON, false);
                    else if (role == ROLE_SCORE) setPointerKey(id, KEY_SCORE, false);
                    else if (role == ROLE_MENU) setPointerKey(id, KEY_MENU, false);
                    else if (role == ROLE_STICK) {
                        releasePointerKeys(id);
                        if (id == stickPointerId) stickPointerId = -1;
                        stickX = 0;
                        stickY = 0;
                    }
                }

                // Tapping the look surface selects menu items; dragging it only turns the view.
                if (role == ROLE_LOOK && start != null
                        && Math.hypot(x - start[0], y - start[1]) < 18f * density) {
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
        if (near(x, y, fireX(), fireY(), true)) return ROLE_FIRE;
        if (near(x, y, jumpX(), jumpY(), false)) return ROLE_JUMP;
        if (near(x, y, useX(), useY(), false)) return ROLE_USE;
        if (near(x, y, crouchX(), crouchY(), false)) return ROLE_CROUCH;
        if (near(x, y, nextWeaponX(), nextWeaponY(), false)) return ROLE_NEXT_WEAPON;
        if (near(x, y, scoreX(), scoreY(), false)) return ROLE_SCORE;
        if (near(x, y, menuX(), menuY(), false)) return ROLE_MENU;
        if (x < getWidth() * 0.42f && y > getHeight() * 0.45f) return ROLE_STICK;
        return ROLE_LOOK;
    }

    private boolean near(float x, float y, float cx, float cy, boolean primary) {
        float radius = buttonRadius * (primary ? 1.65f : 1.42f);
        return Math.hypot(x - cx, y - cy) <= radius;
    }

    private void updateStick(int pointerId, float x, float y) {
        float dx = x - stickBaseX();
        float dy = y - stickBaseY();
        double length = Math.hypot(dx, dy);
        if (length > stickRadius) {
            dx = (float) (dx * stickRadius / length);
            dy = (float) (dy * stickRadius / length);
            length = stickRadius;
        }
        stickX = stickBaseX() + dx;
        stickY = stickBaseY() + dy;

        float threshold = stickRadius * 0.24f;
        setPointerKey(pointerId, KEY_FORWARD, dy < -threshold);
        setPointerKey(pointerId, KEY_BACK, dy > threshold);
        setPointerKey(pointerId, KEY_LEFT, dx < -threshold);
        setPointerKey(pointerId, KEY_RIGHT, dx > threshold);
        setPointerKey(pointerId, KEY_RUN, length > stickRadius * 0.83f);
    }

    /** Each pointer owns its keys so lifting one finger cannot release another finger's input. */
    private void setPointerKey(int pointerId, int keyCode, boolean down) {
        Set<Integer> owners = keyPointerOwners.get(keyCode);
        if (down) {
            if (owners == null) {
                owners = new HashSet<>();
                keyPointerOwners.put(keyCode, owners);
            }
            if (owners.add(pointerId) && owners.size() == 1) SDLActivity.onNativeKeyDown(keyCode);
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

    /** SDL's first mouse argument is the new button-state mask: 1=pressed, 0=released. */
    private void mouseButton(boolean down, float x, float y) {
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

    private float stickBaseX() { return Math.min(104f * density, getWidth() * 0.22f); }
    private float stickBaseY() { return Math.max(getHeight() * 0.58f, getHeight() - 112f * density); }

    // Compact two-row action cluster: relative coordinates keep every button visible
    // on short landscape phone screens as well as tablets.
    private float fireX() { return getWidth() - 56f * density; }
    private float fireY() { return clampButtonY(getHeight() - 54f * density); }
    private float jumpX() { return getWidth() - 126f * density; }
    private float jumpY() { return clampButtonY(getHeight() - 57f * density); }
    private float useX() { return getWidth() - 200f * density; }
    private float useY() { return clampButtonY(getHeight() - 57f * density); }
    private float crouchX() { return getWidth() - 126f * density; }
    private float crouchY() { return clampButtonY(getHeight() - 125f * density); }
    private float nextWeaponX() { return getWidth() - 56f * density; }
    private float nextWeaponY() { return clampButtonY(getHeight() - 128f * density); }
    private float scoreX() { return getWidth() - 200f * density; }
    private float scoreY() { return clampButtonY(getHeight() - 128f * density); }
    private float menuX() { return getWidth() - 56f * density; }
    private float menuY() { return clampButtonY(getHeight() - 195f * density); }

    private float clampButtonY(float y) {
        return Math.max(buttonRadius * 1.8f, Math.min(getHeight() - buttonRadius * 1.8f, y));
    }

    void releaseAll() {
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
        invalidate();
    }
}
