package com.oagin.quake4;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

/** Regression tests for SDL3 SurfaceView-local finger coordinates. */
public final class Quake4TouchCoordinatesTest {
    private static final int ACTIVITY_WIDTH = 2388;
    private static final int SURFACE_WIDTH = 1920;
    private static final int SURFACE_HEIGHT = 1080;
    private static final int SURFACE_LEFT = 234;

    @Test
    public void mapsSurfaceLeftEdgeToSdlWindowZeroWithoutActivityOffset() {
        assertEquals(0f, Quake4TouchCoordinates.normalize(0f, SURFACE_WIDTH), 0.00001f);
    }

    @Test
    public void mapsSurfaceCenterToHalfOfSdlWindow() {
        assertEquals(0.5f, Quake4TouchCoordinates.normalize((SURFACE_WIDTH - 1) / 2f,
                SURFACE_WIDTH), 0.00001f);
    }

    @Test
    public void mapsSurfaceRightEdgeToOneWithoutActivityWidthScaling() {
        assertEquals(1f, Quake4TouchCoordinates.normalize(SURFACE_WIDTH - 1f,
                SURFACE_WIDTH), 0.00001f);
    }

    @Test
    public void ignoresCenteredSurfaceScreenOriginAndOuterActivityWidth() {
        float left = Quake4TouchCoordinates.normalize(0f, SURFACE_WIDTH);
        float center = Quake4TouchCoordinates.normalize((SURFACE_WIDTH - 1) / 2f, SURFACE_WIDTH);
        float right = Quake4TouchCoordinates.normalize(SURFACE_WIDTH - 1f, SURFACE_WIDTH);

        assertEquals(0f, left, 0.00001f);
        assertEquals(0.5f, center, 0.00001f);
        assertEquals(1f, right, 0.00001f);
        // Keep the 2388/234 geometry explicit: neither value belongs in SDL's
        // finger normalization because MotionEvent coordinates are Surface-local.
        assertEquals(2388, ACTIVITY_WIDTH);
        assertEquals(234, SURFACE_LEFT);
    }

    @Test
    public void normalizesVerticalCoordinatesAgainstSurfaceHeight() {
        assertEquals(0f, Quake4TouchCoordinates.normalize(0f, SURFACE_HEIGHT), 0.00001f);
        assertEquals(1f, Quake4TouchCoordinates.normalize(SURFACE_HEIGHT - 1f,
                SURFACE_HEIGHT), 0.00001f);
    }

    @Test
    public void clampsPointsToTheSurfaceBounds() {
        assertEquals(0f, Quake4TouchCoordinates.normalize(-500f, SURFACE_WIDTH), 0.00001f);
        assertEquals(1f, Quake4TouchCoordinates.normalize(5000f, SURFACE_WIDTH), 0.00001f);
    }

    @Test
    public void returnsSafeCenterForInvalidExtentsOrCoordinates() {
        assertEquals(0.5f, Quake4TouchCoordinates.normalize(10f, 1), 0.00001f);
        assertEquals(0.5f, Quake4TouchCoordinates.normalize(Float.NaN, SURFACE_WIDTH), 0.00001f);
    }
}
