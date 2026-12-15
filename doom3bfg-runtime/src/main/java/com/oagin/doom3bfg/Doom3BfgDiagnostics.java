package com.oagin.doom3bfg;

import android.content.Context;
import android.os.Build;
import android.os.Environment;
import android.os.Process;
import android.util.Log;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Process-local diagnostics for the isolated :doom3bfg process.
 *
 * The main app's OAginLogger is initialized only in the default process, so
 * this helper appends BFG lifecycle and JNI startup events to the same shared
 * OAgin/Logs/oagin.log file or to the same app-private fallback path.
 */
public final class Doom3BfgDiagnostics {
    private static final String TAG = "OAgin.BFG";
    private static final long MAX_LOG_BYTES = 5L * 1024L * 1024L;
    private static final Object LOCK = new Object();
    private static volatile Context appContext;
    private static boolean crashHandlerInstalled;

    private Doom3BfgDiagnostics() { }

    public static void initialize(Context context) {
        if (context == null) return;
        Context application = context.getApplicationContext();
        synchronized (LOCK) {
            appContext = application == null ? context : application;
            if (!crashHandlerInstalled) {
                final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
                Thread.setDefaultUncaughtExceptionHandler((thread, failure) -> {
                    error(appContext, "BFG_UNCAUGHT_EXCEPTION", "thread=" + thread.getName(), failure);
                    if (previous != null) previous.uncaughtException(thread, failure);
                    else failure.printStackTrace();
                });
                crashHandlerInstalled = true;
            }
        }
        info(context, "BFG_DIAGNOSTICS_INITIALIZED", "pid=" + Process.myPid()
                + " api=" + Build.VERSION.SDK_INT + " device=" + Build.MANUFACTURER + "/" + Build.MODEL);
    }

    public static void info(Context context, String event, String details) {
        append(context, Log.INFO, "INFO", event, details, null);
    }

    public static void error(Context context, String event, String details, Throwable failure) {
        append(context, Log.ERROR, "ERROR", event, details, failure);
    }

    private static void append(Context context, int priority, String level, String event,
                               String details, Throwable failure) {
        StringBuilder line = new StringBuilder();
        line.append(new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS Z", Locale.US).format(new Date()))
                .append(" ").append(level).append(" ")
                .append(event == null ? "BFG_EVENT" : event)
                .append(" pid=").append(Process.myPid())
                .append(" ").append(compact(details));
        if (failure != null) {
            java.io.StringWriter writer = new java.io.StringWriter();
            failure.printStackTrace(new java.io.PrintWriter(writer));
            line.append(" | exception=").append(compact(writer.toString()));
        }
        String record = line.toString();
        Log.println(priority, TAG, record);

        Context selected = context == null ? appContext : context.getApplicationContext();
        if (selected == null) selected = appContext;
        if (selected == null) return;

        synchronized (LOCK) {
            try {
                appendLine(resolveLogFile(selected), record);
            } catch (IOException | SecurityException writeFailure) {
                Log.e(TAG, "Could not append BFG diagnostics to OAgin/Logs/oagin.log.", writeFailure);
                try {
                    appendLine(privateLogFile(selected), record);
                } catch (IOException | SecurityException fallbackFailure) {
                    Log.e(TAG, "Private BFG diagnostic fallback is also unavailable.", fallbackFailure);
                }
            }
        }
    }

    private static File resolveLogFile(Context context) throws IOException {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            try {
                if (Environment.isExternalStorageManager()) {
                    File shared = new File(new File(new File(Environment.getExternalStorageDirectory(), "OAgin"),
                            "Logs"), "oagin.log");
                    ensureParent(shared);
                    return shared;
                }
            } catch (SecurityException ignored) {
                // Use the application-private fallback when shared storage is unavailable.
            }
        }
        return privateLogFile(context);
    }

    private static File privateLogFile(Context context) {
        return new File(new File(new File(context.getFilesDir(), "oagin"), "Logs"), "oagin.log");
    }

    private static void ensureParent(File target) throws IOException {
        File parent = target.getParentFile();
        if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) {
            throw new IOException("Could not create the BFG diagnostic log directory.");
        }
        if (Files.isSymbolicLink(parent.toPath()) || Files.isSymbolicLink(target.toPath())) {
            throw new IOException("Refusing a symbolic-link BFG diagnostic log path.");
        }
    }

    private static void appendLine(File target, String record) throws IOException {
        ensureParent(target);
        if (target.isFile() && target.length() > MAX_LOG_BYTES) {
            File previous = new File(target.getParentFile(), "oagin.previous.log");
            if (!previous.exists() || previous.delete()) target.renameTo(previous);
        }
        try (FileOutputStream output = new FileOutputStream(target, true)) {
            output.write((record + System.lineSeparator()).getBytes(StandardCharsets.UTF_8));
            output.flush();
        }
    }

    private static String compact(String value) {
        if (value == null || value.trim().isEmpty()) return "";
        String clean = value.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ').trim();
        return clean.length() > 3000 ? clean.substring(0, 3000) : clean;
    }
}
