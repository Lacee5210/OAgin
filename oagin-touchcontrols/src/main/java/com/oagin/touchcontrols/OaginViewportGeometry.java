package com.oagin.touchcontrols;

/**
 * Geometry helpers for the Android game viewport.
 *
 * fitToDisplay preserves the complete measured Activity window so engines
 * which calculate FOV from their drawable receive the device's real aspect.
 * fit remains available for callers that explicitly need a contained ratio.
 */
public final class OaginViewportGeometry {
    public static final float DEFAULT_GAME_ASPECT_RATIO = 16.0f / 9.0f;

    private OaginViewportGeometry() { }

    /** Use the complete measured Activity window without cropping or stretching. */
    public static Size fitToDisplay(int availableWidth, int availableHeight) {
        validateDimensions(availableWidth, availableHeight);
        if (availableWidth == 0 || availableHeight == 0) {
            return new Size(0, 0);
        }
        return new Size(availableWidth, availableHeight);
    }

    /** Legacy helper for layouts that explicitly request a contained aspect ratio. */
    public static Size fit(int availableWidth, int availableHeight) {
        return fit(availableWidth, availableHeight, DEFAULT_GAME_ASPECT_RATIO);
    }

    public static Size fit(int availableWidth, int availableHeight, float aspectRatio) {
        validateDimensions(availableWidth, availableHeight);
        if (!(aspectRatio > 0.0f) || Float.isInfinite(aspectRatio) || Float.isNaN(aspectRatio)) {
            throw new IllegalArgumentException("Game aspect ratio must be a finite positive value.");
        }
        if (availableWidth == 0 || availableHeight == 0) {
            return new Size(0, 0);
        }

        float availableAspect = (float) availableWidth / (float) availableHeight;
        final int width;
        final int height;
        if (availableAspect > aspectRatio) {
            height = availableHeight;
            width = Math.min(availableWidth, Math.round(availableHeight * aspectRatio));
        } else {
            width = availableWidth;
            height = Math.min(availableHeight, Math.round(availableWidth / aspectRatio));
        }
        return new Size(width, height);
    }

    private static void validateDimensions(int width, int height) {
        if (width < 0 || height < 0) {
            throw new IllegalArgumentException("Available viewport dimensions cannot be negative.");
        }
    }

    public static final class Size {
        public final int width;
        public final int height;

        public Size(int width, int height) {
            this.width = width;
            this.height = height;
        }
    }
}
