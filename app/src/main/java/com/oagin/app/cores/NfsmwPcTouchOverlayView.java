package com.oagin.app.cores;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.View;

/**
 * Passive touch-control guide for the PC Need for Speed: Most Wanted Core.
 * CorePluginActivity captures and forwards the gestures; this view only draws
 * the tappable regions so it never consumes or changes the pointer stream.
 */
final class NfsmwPcTouchOverlayView extends View {
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint border = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);

    NfsmwPcTouchOverlayView(Context context) {
        super(context);
        setWillNotDraw(false);
        setClickable(false);
        setFocusable(false);
        setFocusableInTouchMode(false);
        setAlpha(1.0f);

        fill.setColor(0x50131D29);
        fill.setStyle(Paint.Style.FILL);
        border.setColor(0xA6FF8800);
        border.setStrokeWidth(2.0f);
        border.setStyle(Paint.Style.STROKE);
        text.setColor(0xE6FFFFFF);
        text.setTextAlign(Paint.Align.CENTER);
        text.setTypeface(Typeface.create("sans-serif-condensed", Typeface.BOLD));
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        final float width = getWidth();
        final float height = getHeight();
        if (width <= 0 || height <= 0) return;

        // Menu / pause row.
        button(canvas, width * 0.045f, height * 0.075f, width * 0.055f, height * 0.085f, "ESC");
        button(canvas, width * 0.110f, height * 0.075f, width * 0.055f, height * 0.085f, "R");
        button(canvas, width * 0.180f, height * 0.075f, width * 0.055f, height * 0.085f, "MAP");
        button(canvas, width * 0.250f, height * 0.075f, width * 0.055f, height * 0.085f, "TAB");

        // Gear, camera and speedbreaker controls are intentionally above the
        // lower steering/pedal band so their hit areas do not overlap.
        button(canvas, width * 0.055f, height * 0.755f, width * 0.070f, height * 0.075f, "SHIFT +");
        button(canvas, width * 0.145f, height * 0.755f, width * 0.070f, height * 0.075f, "SHIFT -");
        button(canvas, width * 0.220f, height * 0.755f, width * 0.070f, height * 0.075f, "CAM");
        button(canvas, width * 0.785f, height * 0.755f, width * 0.105f, height * 0.075f, "SPEED");

        // Lower controls.
        button(canvas, width * 0.075f, height * 0.915f, width * 0.105f, height * 0.120f, "LEFT");
        button(canvas, width * 0.205f, height * 0.915f, width * 0.105f, height * 0.120f, "RIGHT");
        button(canvas, width * 0.315f, height * 0.935f, width * 0.085f, height * 0.090f, "HB");
        button(canvas, width * 0.785f, height * 0.915f, width * 0.105f, height * 0.120f, "N₂O");
        button(canvas, width * 0.885f, height * 0.915f, width * 0.080f, height * 0.150f, "BRAKE");
        button(canvas, width * 0.965f, height * 0.915f, width * 0.060f, height * 0.180f, "GAS");
    }

    private void button(Canvas canvas, float centerX, float centerY,
                        float width, float height, String caption) {
        float halfWidth = width * 0.5f;
        float halfHeight = height * 0.5f;
        RectF bounds = new RectF(centerX - halfWidth, centerY - halfHeight,
                centerX + halfWidth, centerY + halfHeight);
        float radius = Math.max(7.0f, Math.min(width, height) * 0.16f);
        canvas.drawRoundRect(bounds, radius, radius, fill);
        canvas.drawRoundRect(bounds, radius, radius, border);
        text.setTextSize(Math.max(11.0f, Math.min(width, height) * 0.19f));
        Paint.FontMetrics metrics = text.getFontMetrics();
        float baseline = centerY - (metrics.ascent + metrics.descent) * 0.5f;
        canvas.drawText(caption, centerX, baseline, text);
    }
}
