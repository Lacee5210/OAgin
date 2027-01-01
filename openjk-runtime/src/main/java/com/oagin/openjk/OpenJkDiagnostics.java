package com.oagin.openjk;

import android.content.Context;
import android.os.Build;
import android.os.Environment;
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
 * Diagnostics for the isolated :openjk Android process. The default-process
 * OAginLogger is not initialized in this process, so this helper appends to
 * the same shared log or the same private fallback used by the main app.
 */
public final class OpenJkDiagnostics {
    private static final String TAG = "OAgin.OpenJK";
    private static final long MAX_LOG_BYTES = 5L * 1024L * 1024L;
    private static final Object LOCK = new Object();

    private OpenJkDiagnostics() { }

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
                .append(event == null ? "OPENJK_EVENT" : event).append(" ")
                .append(compact(details));
        if (failure != null) {
            java.io.StringWriter writer = new java.io.StringWriter();
            failure.printStackTrace(new java.io.PrintWriter(writer));
            line.append(" | exception=").append(compact(writer.toString()));
        }
        String record = line.toString();
        Log.println(priority, TAG, record);
        if (context == null) return;

        synchronized (LOCK) {
            try {
                appendLine(resolveLogFile(context.getApplicationContext()), record);
            } catch (IOException | SecurityException writeFailure) {
                Log.e(TAG, "Could not append OpenJK diagnostics to OAgin/Logs/oagin.log.", writeFailure);
                try {
                    appendLine(privateLogFile(context.getApplicationContext()), record);
                } catch (IOException | SecurityException fallbackFailure) {
                    Log.e(TAG, "Private OpenJK diagnostic fallback is also unavailable.", fallbackFailure);
                }
            }
        }
    }

    private static File resolveLogFile(Context context) throws IOException {
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                if (Environment.isExternalStorageManager()) {
                    File shared = new File(new File(new File(Environment.getExternalStorageDirectory(), "OAgin"),
                            "Logs"), "oagin.log");
                    File parent = shared.getParentFile();
                    if (parent != null && (parent.isDirectory() || parent.mkdirs())) return shared;
                    throw new IOException("Shared OAgin/Logs directory is unavailable.");
                }
            } catch (SecurityException ignored) {
                // Use the application's existing private fallback below.
            }
        }
        return privateLogFile(context);
    }

    /**
     * Returns the same protected log target used by this process's Java diagnostics.
     * The native engine opens this path with O_NOFOLLOW and appends its own console
     * and fatal-signal records. An empty value deliberately enables logcat-only fallback.
     */
    public static String nativeLogFilePath(Context context) {
        if (context == null) return "";
        Context app = context.getApplicationContext();
        if (app == null) app = context;
        File target;
        try {
            target = resolveLogFile(app);
        } catch (IOException | SecurityException unavailableSharedLog) {
            target = privateLogFile(app);
        }
        if (prepareNativeLogTarget(target)) return target.getAbsolutePath();
        target = privateLogFile(app);
        return prepareNativeLogTarget(target) ? target.getAbsolutePath() : "";
    }

    private static boolean prepareNativeLogTarget(File target) {
        if (target == null) return false;
        try {
            File parent = target.getParentFile();
            if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) return false;
            if (Files.isSymbolicLink(parent.toPath()) || Files.isSymbolicLink(target.toPath())) return false;
            return !target.exists() || target.isFile();
        } catch (SecurityException e) {
            return false;
        }
    }

    private static File privateLogFile(Context context) {
        return new File(new File(new File(context.getFilesDir(), "oagin"), "Logs"), "oagin.log");
    }

    private static void appendLine(File target, String record) throws IOException {
        File parent = target.getParentFile();
        if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) {
            throw new IOException("Could not create OpenJK diagnostic log directory.");
        }
        if (Files.isSymbolicLink(parent.toPath()) || Files.isSymbolicLink(target.toPath())) {
            throw new IOException("Refusing a symbolic-link OpenJK diagnostic log path.");
        }
        if (target.isFile() && target.length() > MAX_LOG_BYTES) {
            File previous = new File(parent, "oagin.previous.log");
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
