package com.oagin.app.engine.outlast;

import org.junit.Test;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class OutlastControllerInputPolicyTest {
    private static final int SOURCE_CLASS_JOYSTICK = 0x00000010;
    private static final int SOURCE_GAMEPAD = 0x00000401;

    @Test
    public void standardLeftAndRightStickAxesActivateControllerMode() {
        assertTrue(OutlastControllerInputPolicy.hasActiveAxes(
                0.0f, -0.31f, 0.0f, 0.0f));
        assertTrue(OutlastControllerInputPolicy.hasActiveAxes(
                0.0f, 0.0f, 0.42f, -0.33f));
    }

    @Test
    public void alternateZAndRzAxesRemainSupported() {
        assertTrue(OutlastControllerInputPolicy.hasActiveAxes(0.0f, 0.0f, 0.0f, 0.0f, 0.35f));
        assertTrue(OutlastControllerInputPolicy.hasActiveAxes(0.0f, 0.0f, 0.0f, 0.0f, 0.0f, -0.4f));
    }

    @Test
    public void triggerAndHatAxesAreRecognized() {
        assertTrue(OutlastControllerInputPolicy.hasActiveAxes(0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.3f));
        assertTrue(OutlastControllerInputPolicy.hasActiveAxes(0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, -0.5f));
    }

    @Test
    public void deadZoneBoundaryAndIdleNoiseDoNotActivateControllerMode() {
        assertFalse(OutlastControllerInputPolicy.hasActiveAxes(
                0.24f, -0.249f, 0.25f, -0.25f));
        assertFalse(OutlastControllerInputPolicy.hasActiveAxes());
    }

    @Test
    public void nonFiniteAxisValuesAreIgnored() {
        assertFalse(OutlastControllerInputPolicy.hasActiveAxes(
                Float.NaN, Float.POSITIVE_INFINITY, Float.NEGATIVE_INFINITY));
        assertFalse(OutlastControllerInputPolicy.hasActiveAxes((float[]) null));
    }

    @Test
    public void joystickClassAndGamepadSourceMasksAreAccepted() {
        assertTrue(OutlastControllerInputPolicy.isControllerSource(
                0x02000000 | SOURCE_CLASS_JOYSTICK,
                SOURCE_CLASS_JOYSTICK,
                SOURCE_GAMEPAD));
        assertTrue(OutlastControllerInputPolicy.isControllerSource(
                SOURCE_GAMEPAD,
                SOURCE_CLASS_JOYSTICK,
                SOURCE_GAMEPAD));
    }

    @Test
    public void keyboardAndUnclassifiedSourcesAreRejected() {
        assertFalse(OutlastControllerInputPolicy.isControllerSource(
                0x00000101,
                SOURCE_CLASS_JOYSTICK,
                SOURCE_GAMEPAD));
        assertFalse(OutlastControllerInputPolicy.isControllerSource(
                0,
                0,
                0));
    }
}
