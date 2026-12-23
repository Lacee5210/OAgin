package com.oagin.touchcontrols;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public final class OaginTouchCoordinateMapperTest {
    @Test
    public void mapsOverlayPointIntoOffsetDoubleResolutionSurface() {
        float x = OaginTouchCoordinateMapper.mapAbsolute(
                50f, 100, 1f, 130, 1f, 400, 800);
        float y = OaginTouchCoordinateMapper.mapAbsolute(
                40f, 200, 1f, 170, 1f, 300, 600);

        assertEquals(40f, x, 0.001f);
        assertEquals(140f, y, 0.001f);
    }

    @Test
    public void accountsForViewScaleWhenMappingCursorPosition() {
        float result = OaginTouchCoordinateMapper.mapAbsolute(
                100f, 20, 1.5f, 50, 0.75f, 400, 800);
        // Screen position 170, target-local 160, then 2x surface pixels.
        assertEquals(320f, result, 0.001f);
    }

    @Test
    public void mapsRelativeDeltaThroughScaleAndSurfaceBufferRatio() {
        float result = OaginTouchCoordinateMapper.mapRelativeDelta(
                8f, 1f, 0.8f, 400, 800);
        assertEquals(20f, result, 0.001f);
    }

    @Test
    public void clampsAbsoluteCursorToSurfaceBounds() {
        float result = OaginTouchCoordinateMapper.mapAbsolute(
                1000f, 0, 1f, 0, 1f, 400, 800);
        assertEquals(799f, result, 0.001f);
        assertTrue(result < 800f);
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsZeroScale() {
        OaginTouchCoordinateMapper.mapAbsolute(10f, 0, 0f, 0, 1f, 100, 100);
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsEmptySurfaceExtent() {
        OaginTouchCoordinateMapper.mapRelativeDelta(2f, 1f, 1f, 100, 0);
    }
}
