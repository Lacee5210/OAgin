package com.fteqw;

import android.content.Context;
import android.util.Log;

/** Bridges the isolated FTEQW process into OAgin/Logs/oagin.log without coupling this module to app classes. */
final class FteqwDiagnostics {
    private static final String TAG = "FTEDroid";
    private static volatile boolean initialized;

    private FteqwDiagnostics() { }

    static void info(Context context, String event, String details) {
        append(context, "INFO", event, details, null);
    }

    static void warn(Context context, String event, String details, Throwable failure) {
        append(context, "WARN", event, details, failure);
    }

    static void error(Context context, String event, String details, Throwable failure) {
        append(context, "ERROR", event, details, failure);
    }

    private static void append(Context context, String level, String event, String details, Throwable failure) {
        String safe = details == null ? "" : details.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ');
        if (failure == null) Log.i(TAG, event + " " + safe);
        else Log.e(TAG, event + " " + safe, failure);
        if (context == null) return;
        try {
            ClassLoader loader = context.getApplicationContext().getClassLoader();
            Class<?> logger = Class.forName("com.oagin.app.storage.OAginLogger", true, loader);
            if (!initialized) {
                synchronized (FteqwDiagnostics.class) {
                    if (!initialized) {
                        logger.getMethod("initialize", Context.class).invoke(null, context.getApplicationContext());
                        initialized = true;
                    }
                }
            }
            if (failure != null) {
                logger.getMethod("error", String.class, String.class, Throwable.class)
                        .invoke(null, event, safe, failure);
            } else if ("WARN".equals(level)) {
                logger.getMethod("warn", String.class, String.class).invoke(null, event, safe);
            } else {
                logger.getMethod("info", String.class, String.class).invoke(null, event, safe);
            }
        } catch (Throwable bridgeFailure) {
            Log.e(TAG, "OAgin file-log bridge failed for " + event, bridgeFailure);
        }
    }
}
