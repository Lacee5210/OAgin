package com.oagin.touchcontrols;

import android.content.Context;
import android.graphics.Color;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

/**
 * Centers a fixed 16:9 game viewport inside the available Android window.
 *
 * The child contains both SDL's SurfaceView and Oagin's touch HUD, so the
 * native renderer and every virtual control use exactly the same bounds.
 * The surrounding FrameLayout remains full-screen and paints the side/top
 * bars black instead of scaling the game surface to an ultra-wide display.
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

        OaginViewportGeometry.Size size = OaginViewportGeometry.fit(availableWidth, availableHeight);
        viewportWidth = size.width;
        viewportHeight = size.height;
        setMeasuredDimension(measuredWidth, measuredHeight);

        int childWidthSpec = MeasureSpec.makeMeasureSpec(viewportWidth, MeasureSpec.EXACTLY);
        int childHeightSpec = MeasureSpec.makeMeasureSpec(viewportHeight, MeasureSpec.EXACTLY);
        content.measure(childWidthSpec, childHeightSpec);
    }

    @Override
    protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
        int availableWidth = Math.max(0, right - left - getPaddingLeft() - getPaddingRight());
        int availableHeight = Math.max(0, bottom - top - getPaddingTop() - getPaddingBottom());
        int childLeft = getPaddingLeft() + Math.max(0, (availableWidth - viewportWidth) / 2);
        int childTop = getPaddingTop() + Math.max(0, (availableHeight - viewportHeight) / 2);
        content.layout(childLeft, childTop, childLeft + viewportWidth, childTop + viewportHeight);
    }
}
