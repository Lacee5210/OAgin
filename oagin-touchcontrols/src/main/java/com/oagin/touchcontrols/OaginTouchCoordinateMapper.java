package com.oagin.touchcontrols;

/**
 * Maps touch-overlay coordinates and deltas into the actual SDL SurfaceView buffer.
 *
 * The overlay and render surface are normally siblings with matching bounds. Keeping
 * the transform explicit also covers letterboxed, scaled or offset surfaces where
 * view-local coordinates are not identical to native surface pixels.
 */
public final class OaginTouchCoordinateMapper {
    private OaginTouchCoordinateMapper() { }

    public static float mapAbsolute(
            float localPosition,
            int sourceScreenOrigin,
            float sourceScale,
            int targetScreenOrigin,
            float targetScale,
            int targetViewExtent,
            int targetSurfaceExtent) {
        requireFinite(localPosition, "localPosition");
        requirePositive(sourceScale, "sourceScale");
        requirePositive(targetScale, "targetScale");
        requirePositiveExtent(targetViewExtent, "targetViewExtent");
        requirePositiveExtent(targetSurfaceExtent, "targetSurfaceExtent");

        double screenPosition = sourceScreenOrigin + (double) localPosition * sourceScale;
        double targetViewPosition = (screenPosition - targetScreenOrigin) / targetScale;
        double surfacePosition = targetViewPosition * targetSurfaceExtent / targetViewExtent;
        return (float) Math.max(0d, Math.min(targetSurfaceExtent - 1d, surfacePosition));
    }

    public static float mapRelativeDelta(
            float localDelta,
            float sourceScale,
            float targetScale,
            int targetViewExtent,
            int targetSurfaceExtent) {
        requireFinite(localDelta, "localDelta");
        requirePositive(sourceScale, "sourceScale");
        requirePositive(targetScale, "targetScale");
        requirePositiveExtent(targetViewExtent, "targetViewExtent");
        requirePositiveExtent(targetSurfaceExtent, "targetSurfaceExtent");

        return (float) ((double) localDelta * sourceScale / targetScale
                * targetSurfaceExtent / targetViewExtent);
    }

    private static void requireFinite(float value, String name) {
        if (Float.isNaN(value) || Float.isInfinite(value)) {
            throw new IllegalArgumentException(name + " must be finite.");
        }
    }

    private static void requirePositive(float value, String name) {
        requireFinite(value, name);
        if (value <= 0f) throw new IllegalArgumentException(name + " must be positive.");
    }

    private static void requirePositiveExtent(int value, String name) {
        if (value <= 0) throw new IllegalArgumentException(name + " must be positive.");
    }
}
