package com.oagin.touchcontrols;

import org.junit.Test;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class OaginTouchMotionRouterTest {
    @Test
    public void heldFirePointerCanMoveTheCamera() {
        assertTrue(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                true, false, true, 1, 8f, -3f, 0.35f));
    }

    @Test
    public void heldAimPointerCanMoveTheCamera() {
        assertTrue(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                true, false, true, 2, -4f, 9f, 0.35f));
    }

    @Test
    public void independentLookPointerStillMovesTheCamera() {
        assertTrue(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                true, true, false, 0, 3f, 2f, 0.35f));
    }

    @Test
    public void keyboardOnlyButtonDragDoesNotMoveTheCamera() {
        assertFalse(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                true, false, true, 0, 8f, 3f, 0.35f));
    }

    @Test
    public void menuCursorMovementIsNeverRelativeCameraMovement() {
        assertFalse(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                false, true, false, 0, 8f, 3f, 0.35f));
        assertFalse(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                false, false, true, 1, 8f, 3f, 0.35f));
    }

    @Test
    public void subDeadZoneMovementIsIgnored() {
        assertFalse(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                true, false, true, 1, 0.1f, 0.1f, 0.35f));
    }

    @Test
    public void nonFiniteMovementIsRejected() {
        assertFalse(OaginTouchMotionRouter.shouldDispatchRelativeLook(
                true, false, true, 1, Float.NaN, 2f, 0.35f));
    }
}
