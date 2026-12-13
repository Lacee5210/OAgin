package com.oagin.touchcontrols;

/**
 * Pure aspect-ratio geometry used by Oagin's game viewport.
 *
 * The viewport uses "contain" semantics: it never crops content and never
 * stretches the game's render surface. Unused space is centered around it.
 */
public final class OaginViewportGeometry {
    public static final float DEFAULT_GAME_ASPECT_RATIO = 16.0f / 9.0f;

    private OaginViewportGeometry() { }

    public static Size fit(int availableWidth, int availableHeight) {
        return fit(availableWidth, availableHeight, DEFAULT_GAME_ASPECT_RATIO);
    }

    public static Size fit(int availableWidth, int availableHeight, float aspectRatio) {
        if (availableWidth < 0 || availableHeight < 0) {
            throw new IllegalArgumentException("Available viewport dimensions cannot be negative.");
        }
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

    public static final class Size {
        public final int width;
        public final int height;

        public Size(int width, int height) {
            this.width = width;
            this.height = height;
        }
    }
}
