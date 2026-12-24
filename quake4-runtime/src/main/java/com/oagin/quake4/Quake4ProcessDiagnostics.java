package com.oagin.quake4;

import android.content.Context;
import android.os.Build;
import android.os.Environment;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Process-local diagnostics for the isolated :quake4 SDL/native host.
 *
 * OAginLogger is initialized by the launcher process only. Android gives
 * :quake4 its own VM and uncaught-exception handler, so the engine host must
 * record its own startup path to the same shared OAgin log (or private fallback).
 */
public final class Quake4ProcessDiagnostics {
    private static final Object LOCK = new Object();
    // Match OAginLogger's 5 MiB limit so the isolated process never rotates the shared log early.
    private static final long MAX_LOG_BYTES = 5L * 1024L * 1024L;
    private static volatile Context appContext;
    private static boolean crashHandlerInstalled;

    private Quake4ProcessDiagnostics() { }

    static void initialize(Context context) {
        synchronized (LOCK) {
            appContext = context == null ? null : context.getApplicationContext();
            if (!crashHandlerInstalled) {
                final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
                Thread.setDefaultUncaughtExceptionHandler((thread, failure) -> {
                    error("QUAKE4_PROCESS_UNCAUGHT_EXCEPTION", "thread=" + thread.getName(), failure);
                    if (previous != null) previous.uncaughtException(thread, failure);
                    else failure.printStackTrace();
                });
                crashHandlerInstalled = true;
            }
        }
        info("QUAKE4_PROCESS_START", "pid=" + android.os.Process.myPid()
                + " sdk=" + Build.VERSION.SDK_INT);
    }

    public static void info(String event, String details) {
        append("INFO", event, details, null);
    }

    static void warn(String event, String details) {
        append("WARN", event, details, null);
    }

    static void error(String event, String details, Throwable failure) {
        append("ERROR", event, details, failure);
    }

    private static void append(String level, String event, String details, Throwable failure) {
        synchronized (LOCK) {
            Context context = appContext;
            if (context == null) return;
            String detail = clean(details);
            StringBuilder line = new StringBuilder(512);
            line.append(new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS Z", Locale.US).format(new Date()))
                    .append(' ').append(level).append(' ')
                    .append(event == null ? "QUAKE4_EVENT" : event)
                    .append(" pid=").append(android.os.Process.myPid())
                    .append(' ').append(detail);
            if (failure != null) {
                StringWriter writer = new StringWriter();
                failure.printStackTrace(new PrintWriter(writer));
                line.append(" | exception=").append(clean(writer.toString()));
            }
            line.append(System.lineSeparator());

            File target;
            try {
                target = resolveLogFile(context);
                rotateIfNeeded(target);
                File parent = target.getParentFile();
                if (parent == null || (!parent.exists() && !parent.mkdirs())) {
                    throw new IOException("Could not create Quake 4 diagnostics directory.");
                }
                try (FileOutputStream output = new FileOutputStream(target, true)) {
                    output.write(line.toString().getBytes(StandardCharsets.UTF_8));
                    output.flush();
                }
            } catch (IOException | SecurityException writeFailure) {
                android.util.Log.e("OAgin.Quake4", "Could not write isolated-process diagnostics: " + event, writeFailure);
            }
        }
    }

    private static File resolveLogFile(Context context) throws IOException {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
                && Environment.isExternalStorageManager()
                && Environment.MEDIA_MOUNTED.equals(Environment.getExternalStorageState())) {
            File root = new File(Environment.getExternalStorageDirectory(), "OAgin").getCanonicalFile();
            File logs = new File(root, "Logs").getCanonicalFile();
            ensureDirectory(root);
            ensureDirectory(logs);
            if (!logs.getPath().startsWith(root.getPath() + File.separator)) {
                throw new IOException("Quake 4 shared log path escaped the OAgin directory.");
            }
            return new File(logs, "oagin.log");
        }

        File privateLogs = new File(new File(context.getFilesDir(), "oagin"), "Logs").getCanonicalFile();
        ensureDirectory(privateLogs);
        return new File(privateLogs, "oagin.log");
    }

    private static void ensureDirectory(File directory) throws IOException {
        if (Files.isSymbolicLink(directory.toPath())) {
            throw new IOException("Refusing symbolic-link Quake 4 diagnostics directory.");
        }
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create Quake 4 diagnostics directory: " + directory);
        }
        if (!directory.isDirectory() || !directory.canWrite() || Files.isSymbolicLink(directory.toPath())) {
            throw new IOException("Quake 4 diagnostics directory is not safely writable: " + directory);
        }
    }

    private static void rotateIfNeeded(File target) {
        if (!target.isFile() || target.length() <= MAX_LOG_BYTES) return;
        File previous = new File(target.getParentFile(), "oagin-quake4-previous.log");
        if (previous.exists() && !previous.delete()) return;
        if (!target.renameTo(previous)) {
            android.util.Log.w("OAgin.Quake4", "Could not rotate the isolated-process diagnostic log.");
        }
    }

    private static String clean(String value) {
        if (value == null) return "";
        String cleaned = value.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ').trim();
        return cleaned.length() > 24000 ? cleaned.substring(0, 24000) + "...[truncated]" : cleaned;
    }
}
