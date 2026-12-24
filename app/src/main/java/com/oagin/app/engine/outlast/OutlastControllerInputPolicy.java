package com.oagin.app.engine.outlast;

/**
 * Pure controller-input policy used by the Outlast Android host.
 *
 * Kept independent of Android MotionEvent so dead-zone and source-mask
 * behavior can be covered by ordinary local JVM tests.
 */
public final class OutlastControllerInputPolicy {
    public static final float AXIS_DEAD_ZONE = 0.25f;

    private OutlastControllerInputPolicy() { }

    public static boolean isControllerSource(
            int source,
            int joystickClassMask,
            int gamepadSourceMask) {
        boolean joystick = joystickClassMask != 0
                && (source & joystickClassMask) == joystickClassMask;
        boolean gamepad = gamepadSourceMask != 0
                && (source & gamepadSourceMask) == gamepadSourceMask;
        return joystick || gamepad;
    }

    public static boolean hasActiveAxes(float... axes) {
        if (axes == null) return false;
        for (float axis : axes) {
            if (Float.isFinite(axis) && Math.abs(axis) > AXIS_DEAD_ZONE) {
                return true;
            }
        }
        return false;
    }
}
