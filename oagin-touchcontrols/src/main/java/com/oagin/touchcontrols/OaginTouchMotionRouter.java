package com.oagin.touchcontrols;

/** Decides whether a pointer gesture should be forwarded as relative camera movement. */
public final class OaginTouchMotionRouter {
    private OaginTouchMotionRouter() { }

    /**
     * Routes movement from the free look area and from a held mouse-action button
     * such as FIRE/AIM. Keyboard-only action buttons never become camera pointers.
     */
    public static boolean shouldDispatchRelativeLook(
            boolean gameplayMode,
            boolean lookPointer,
            boolean mouseButtonPointer,
            int mouseButtonMask,
            float dx,
            float dy,
            float deadZone) {
        if (!gameplayMode) return false;
        if (!lookPointer && !(mouseButtonPointer && mouseButtonMask != 0)) return false;
        if (Float.isNaN(dx) || Float.isInfinite(dx)
                || Float.isNaN(dy) || Float.isInfinite(dy)
                || Float.isNaN(deadZone) || Float.isInfinite(deadZone)) {
            return false;
        }
        return Math.abs(dx) + Math.abs(dy) > Math.max(0f, deadZone);
    }
}
