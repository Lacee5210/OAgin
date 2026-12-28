package com.oagin.touchcontrols;

import android.content.Context;
import android.graphics.Color;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

/**
 * Shared SDL game viewport.
 *
 * The default constructor retains the established centered 16:9 viewport
 * used by OpenJK and ioquake3. Quake 4 alone opts into the full measured
 * Activity aspect because openQ4 derives its view FOV from the drawable.
 */
public final class OaginGameViewport extends FrameLayout {
    private final View content;
    private final boolean useDisplayAspect;
    private int viewportWidth;
    private int viewportHeight;

    /** Preserve the legacy centered 16:9 behavior for existing SDL engines. */
    public OaginGameViewport(Context context, View content) {
        this(context, content, false);
    }

    /** Allow a single engine to use the full measured Android display aspect. */
    public OaginGameViewport(Context context, View content, boolean useDisplayAspect) {
        super(context);
        if (content == null) {
            throw new IllegalArgumentException("Game viewport content must not be null.");
        }
        this.content = content;
        this.useDisplayAspect = useDisplayAspect;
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

        OaginViewportGeometry.Size size = useDisplayAspect
                ? OaginViewportGeometry.fitToDisplay(availableWidth, availableHeight)
                : OaginViewportGeometry.fit(availableWidth, availableHeight);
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
        int childLeft = getPaddingLeft()
                + (useDisplayAspect ? 0 : Math.max(0, (availableWidth - viewportWidth) / 2));
        int childTop = getPaddingTop()
                + (useDisplayAspect ? 0 : Math.max(0, (availableHeight - viewportHeight) / 2));
        content.layout(childLeft, childTop, childLeft + viewportWidth, childTop + viewportHeight);
    }
}
