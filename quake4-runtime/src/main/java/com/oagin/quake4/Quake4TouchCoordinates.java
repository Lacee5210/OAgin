package com.oagin.quake4;

/**
 * Maps SurfaceView-local pixels into SDL's logical Android window coordinates.
 *
 * OAgin centers Quake 4's 16:9 SurfaceView inside an ultrawide Activity window.
 * SDL3's finger events are normalized against the whole Activity window, not
 * just the smaller SurfaceView. The SurfaceView's screen-origin offset must
 * therefore be included before the coordinate is normalized.
 */
public final class Quake4TouchCoordinates {
    private Quake4TouchCoordinates() { }

    public static float normalize(float localCoordinate, int screenOffset, int logicalWindowExtent) {
        if (logicalWindowExtent <= 1 || Float.isNaN(localCoordinate)
                || Float.isInfinite(localCoordinate)) {
            return 0.5f;
        }
        double value = ((double) localCoordinate + (double) screenOffset)
                / (double) (logicalWindowExtent - 1);
        if (Double.isNaN(value) || Double.isInfinite(value)) {
            return 0.5f;
        }
        return (float) Math.max(0.0d, Math.min(1.0d, value));
    }
}
