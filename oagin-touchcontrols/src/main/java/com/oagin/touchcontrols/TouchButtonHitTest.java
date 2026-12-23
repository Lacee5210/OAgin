package com.oagin.touchcontrols;

/** Pure-Java nearest-hit selection for overlapping on-screen action-button targets. */
final class TouchButtonHitTest {
    private TouchButtonHitTest() { }

    /**
     * Returns true when a candidate is inside its hit radius and closer than the
     * best candidate already selected. Strict comparison gives stable tie priority
     * to the first button in the declared order (FIRE before AIM).
     */
    static boolean shouldSelect(float distanceSquared, float hitRadiusSquared,
                                float bestDistanceSquared) {
        return distanceSquared >= 0f
                && hitRadiusSquared >= 0f
                && distanceSquared <= hitRadiusSquared
                && distanceSquared < bestDistanceSquared;
    }
}
