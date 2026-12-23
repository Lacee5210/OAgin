package com.oagin.touchcontrols;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;

public final class TouchButtonHitTestTest {
    private static int choose(float touchX, float fireX, float fireRadius,
                              float aimX, float aimRadius) {
        int selected = -1;
        float nearestDistanceSquared = Float.MAX_VALUE;
        float[] centers = {fireX, aimX};
        float[] radii = {fireRadius, aimRadius};
        for (int i = 0; i < centers.length; i++) {
            float dx = touchX - centers[i];
            float distanceSquared = dx * dx;
            float radiusSquared = radii[i] * radii[i];
            if (TouchButtonHitTest.shouldSelect(
                    distanceSquared, radiusSquared, nearestDistanceSquared)) {
                selected = i;
                nearestDistanceSquared = distanceSquared;
            }
        }
        return selected;
    }

    @Test
    public void overlappingFireAndAimHitZonesChooseNearestButton() {
        // Both regions contain this point; the old reverse-order first-match
        // algorithm selected AIM even though the touch is closer to FIRE.
        assertEquals(0, choose(25f, 0f, 51f, 60f, 39f));
        assertEquals(1, choose(40f, 0f, 51f, 60f, 39f));
    }

    @Test
    public void equalDistanceKeepsStableDeclaredOrder() {
        assertEquals(0, choose(30f, 0f, 51f, 60f, 39f));
    }

    @Test
    public void touchOutsideBothHitRegionsDoesNotSelectAButton() {
        assertEquals(-1, choose(120f, 0f, 51f, 60f, 39f));
    }

    @Test
    public void rejectsInvalidNegativeSquaredDistances() {
        assertFalse(TouchButtonHitTest.shouldSelect(-1f, 10f, Float.MAX_VALUE));
    }
}
