package com.oagin.touchcontrols;

import android.content.Context;
import android.graphics.Color;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

/**
 * Gives the game surface and touch HUD the complete available Android window.
 *
 * The child contains both SDL's SurfaceView and OAgin's touch HUD, so the
 * renderer and every virtual control use exactly the same measured bounds.
 * The native game aspect is preserved; no fixed 16:9 crop, letterbox or
 * non-uniform texture scaling is introduced on ultrawide displays.
 */
public final class OaginGameViewport extends FrameLayout {
    private final View content;
    private int viewportWidth;
    private int viewportHeight;

    public OaginGameViewport(Context context, View content) {
        super(context);
        if (content == null) {
            throw new IllegalArgumentException("Game viewport content must not be null.");
        }
        this.content = content;
        setBackgroundColor(Color.BLACK);
        setClipChildren(true);
        setClipToPadding(true);
        addView(content, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
    }

    public int getViewportWidth() {
        return viewportWidth;
    }

    public int getViewportHeight() {
        return viewportHeight;
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int measuredWidth = getDefaultSize(getSuggestedMinimumWidth(), widthMeasureSpec);
        int measuredHeight = getDefaultSize(getSuggestedMinimumHeight(), heightMeasureSpec);
        int availableWidth = Math.max(0, measuredWidth - getPaddingLeft() - getPaddingRight());
        int availableHeight = Math.max(0, measuredHeight - getPaddingTop() - getPaddingBottom());

        OaginViewportGeometry.Size size = OaginViewportGeometry.fitToDisplay(availableWidth, availableHeight);
        viewportWidth = size.width;
        viewportHeight = size.height;
        setMeasuredDimension(measuredWidth, measuredHeight);

        int childWidthSpec = MeasureSpec.makeMeasureSpec(viewportWidth, MeasureSpec.EXACTLY);
        int childHeightSpec = MeasureSpec.makeMeasureSpec(viewportHeight, MeasureSpec.EXACTLY);
        content.measure(childWidthSpec, childHeightSpec);
    }

    @Override
    protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
        int childLeft = getPaddingLeft();
        int childTop = getPaddingTop();
        content.layout(childLeft, childTop, childLeft + viewportWidth, childTop + viewportHeight);
    }
}
