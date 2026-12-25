package com.oagin.quake4;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

/** Regression tests for the centered 16:9 SurfaceView inside the full SDL window. */
public final class Quake4TouchCoordinatesTest {
    private static final int WINDOW_WIDTH = 2388;
    private static final int SURFACE_WIDTH = 1920;
    private static final int SURFACE_LEFT = 234;

    @Test
    public void mapsLeftEdgeToTheCenteredWindowViewportOrigin() {
        float normalized = Quake4TouchCoordinates.normalize(0f, SURFACE_LEFT, WINDOW_WIDTH);
        assertEquals(234f, normalized * WINDOW_WIDTH, 0.51f);
    }

    @Test
    public void mapsCenterToTheActualWindowCenter() {
        float normalized = Quake4TouchCoordinates.normalize(SURFACE_WIDTH / 2f,
                SURFACE_LEFT, WINDOW_WIDTH);
        assertEquals(1194f, normalized * WINDOW_WIDTH, 0.51f);
    }

    @Test
    public void mapsRightEdgeToTheCenteredWindowViewportEnd() {
        float normalized = Quake4TouchCoordinates.normalize(SURFACE_WIDTH - 1f,
                SURFACE_LEFT, WINDOW_WIDTH);
        assertEquals(2154f, normalized * WINDOW_WIDTH, 0.51f);
    }

    @Test
    public void preservesZeroOffsetForAnOrdinaryMatchingWindowAndSurface() {
        assertEquals(0f, Quake4TouchCoordinates.normalize(0f, 0, 1920), 0.00001f);
        assertEquals(1f, Quake4TouchCoordinates.normalize(1919f, 0, 1920), 0.00001f);
    }

    @Test
    public void clampsPointsToTheNativeWindowBounds() {
        assertEquals(0f, Quake4TouchCoordinates.normalize(-500f, 0, 1920), 0.00001f);
        assertEquals(1f, Quake4TouchCoordinates.normalize(5000f, 0, 1920), 0.00001f);
    }

    @Test
    public void returnsSafeCenterForInvalidWindowExtentsOrCoordinates() {
        assertEquals(0.5f, Quake4TouchCoordinates.normalize(10f, 0, 1), 0.00001f);
        assertEquals(0.5f, Quake4TouchCoordinates.normalize(Float.NaN, 0, 1920), 0.00001f);
    }
}
