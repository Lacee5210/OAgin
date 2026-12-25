package com.oagin.quake4;

/**
 * Normalizes Android SurfaceView-local pixels for SDL3 finger events.
 *
 * SDL3's Android backend creates its input window from the native SurfaceView.
 * The Activity may be wider than that SurfaceView (for example, a centered
 * 1920x1080 game surface in a 2388x1080 display), but SDL finger coordinates
 * are normalized against the SDL window, not the outer Activity/root view.
 * Do not add the SurfaceView's screen offset or divide by the display width.
 */
public final class Quake4TouchCoordinates {
    private Quake4TouchCoordinates() { }

    public static float normalize(float localCoordinate, int surfaceExtent) {
        if (surfaceExtent <= 1 || Float.isNaN(localCoordinate)
                || Float.isInfinite(localCoordinate)) {
            return 0.5f;
        }
        double value = (double) localCoordinate / (double) (surfaceExtent - 1);
        if (Double.isNaN(value) || Double.isInfinite(value)) {
            return 0.5f;
        }
        return (float) Math.max(0.0d, Math.min(1.0d, value));
    }
}
