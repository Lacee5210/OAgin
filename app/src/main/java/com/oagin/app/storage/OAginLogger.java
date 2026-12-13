package com.oagin.app.storage;

import android.content.Context;
import android.os.Build;
import android.util.Log;

import com.oagin.app.BuildConfig;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * App-side diagnostic log. It writes to shared OAgin/Logs when permitted and otherwise
 * buffers in app-private storage until shared access is granted.
 */
public final class OAginLogger {
    private static final String TAG = "OAgin.FileLog";
    private static final long MAX_LOG_BYTES = 5L * 1024L * 1024L;
    private static final Object LOCK = new Object();
    private static Context appContext;
    private static File sharedLogFile;
    private static boolean fallbackMigrationAttempted;
    private static boolean crashHandlerInstalled;

    private OAginLogger() { }

    public static void initialize(Context context) {
        synchronized (LOCK) {
            appContext = context.getApplicationContext();
            if (!crashHandlerInstalled) {
                final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
                Thread.setDefaultUncaughtExceptionHandler((thread, failure) -> {
                    error("UNCAUGHT_JAVA_EXCEPTION", "thread=" + thread.getName(), failure);
                    if (previous != null) previous.uncaughtException(thread, failure);
                    else failure.printStackTrace();
                });
                crashHandlerInstalled = true;
            }
        }
        info("APP_START", "version=" + BuildConfig.VERSION_NAME
                + " sdk=" + Build.VERSION.SDK_INT + " device=" + Build.MANUFACTURER + "/" + Build.MODEL);
    }

    public static void onSharedStorageReady(Context context) {
        synchronized (LOCK) {
            appContext = context.getApplicationContext();
            try {
                File root = OAginPublicStorage.ensureCreated(appContext);
                File destination = new File(new File(root, OAginStorageLayout.LOGS_NAME),
                        OAginStorageLayout.LOG_FILE_NAME);
                sharedLogFile = destination;
                fallbackMigrationAttempted = false;
                migrateFallbackLog(destination);
                fallbackMigrationAttempted = true;
            } catch (IOException | SecurityException failure) {
                Log.e(TAG, "Could not move the temporary private log into shared OAgin/Logs.", failure);
            }
        }
        info("SHARED_STORAGE_READY", "path=" + OAginPublicStorage.rootDirectory(context).getAbsolutePath());
    }

    public static void info(String event, String details) { append("INFO", event, details, null); }
    public static void warn(String event, String details) { append("WARN", event, details, null); }
    public static void error(String event, String details, Throwable failure) { append("ERROR", event, details, failure); }

    private static void append(String level, String event, String details, Throwable failure) {
        synchronized (LOCK) {
            if (appContext == null) return;
            String detail = details == null ? "" : details.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ');
            StringBuilder line = new StringBuilder();
            line.append(new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS Z", Locale.US).format(new Date()))
                    .append(" ").append(level).append(" ")
                    .append(event == null ? "EVENT" : event)
                    .append(" ").append(detail);
            if (failure != null) {
                java.io.StringWriter writer = new java.io.StringWriter();
                failure.printStackTrace(new java.io.PrintWriter(writer));
                line.append(" | exception=").append(writer.toString().replace('\r', ' ').replace('\n', ' '));
            }
            line.append(System.lineSeparator());

            File target;
            try {
                target = resolveLogFile();
            } catch (RuntimeException failureToResolveLog) {
                Log.e(TAG, "Could not resolve the OAgin diagnostic log path.", failureToResolveLog);
                target = new File(new File(new File(appContext.getFilesDir(), "oagin"), "Logs"),
                        OAginStorageLayout.LOG_FILE_NAME);
            }
            try {
                File parent = target.getParentFile();
                if (parent == null || (!parent.exists() && !parent.mkdirs())) {
                    throw new IOException("Could not create the OAgin log directory.");
                }
                rotateIfNeeded(target);
                try (FileOutputStream output = new FileOutputStream(target, true)) {
                    output.write(line.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
                    output.flush();
                }
            } catch (IOException | SecurityException writeFailure) {
                Log.e(TAG, "Could not append diagnostic log event: " + event, writeFailure);
            }
        }
    }

    private static File resolveLogFile() {
        if (OAginPublicStorage.hasAccess(appContext)) {
            try {
                if (sharedLogFile == null || sharedLogFile.getParentFile() == null
                        || !sharedLogFile.getParentFile().isDirectory()) {
                    File root = OAginPublicStorage.ensureCreated(appContext);
                    sharedLogFile = new File(new File(root, OAginStorageLayout.LOGS_NAME),
                            OAginStorageLayout.LOG_FILE_NAME);
                    fallbackMigrationAttempted = false;
                }
                if (Files.isSymbolicLink(sharedLogFile.toPath())) {
                    throw new IOException("The shared OAgin log path is a symbolic link.");
                }
                if (!fallbackMigrationAttempted) {
                    migrateFallbackLog(sharedLogFile);
                    fallbackMigrationAttempted = true;
                }
                return sharedLogFile;
            } catch (IOException | SecurityException failure) {
                Log.e(TAG, "Shared log directory is unavailable; using the private fallback.", failure);
            }
        } else {
            sharedLogFile = null;
            fallbackMigrationAttempted = false;
        }
        File privateLogs = new File(new File(appContext.getFilesDir(), "oagin"), "Logs");
        return new File(privateLogs, OAginStorageLayout.LOG_FILE_NAME);
    }

    private static void migrateFallbackLog(File destination) throws IOException {
        File privateLog = new File(new File(new File(appContext.getFilesDir(), "oagin"), "Logs"),
                OAginStorageLayout.LOG_FILE_NAME);
        if (!privateLog.isFile() || privateLog.length() == 0) return;
        File parent = destination.getParentFile();
        if (parent == null || (!parent.exists() && !parent.mkdirs())) throw new IOException("Could not create shared log directory.");
        try (FileInputStream input = new FileInputStream(privateLog);
             FileOutputStream output = new FileOutputStream(destination, true)) {
            byte[] buffer = new byte[32 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            output.flush();
        }
        if (!privateLog.delete()) Log.w(TAG, "Shared log copied, but the private fallback could not be removed.");
    }

    private static void rotateIfNeeded(File target) {
        if (!target.isFile() || target.length() <= MAX_LOG_BYTES) return;
        File previous = new File(target.getParentFile(), "oagin.previous.log");
        if (previous.exists() && !previous.delete()) return;
        if (!target.renameTo(previous)) Log.w(TAG, "Could not rotate the OAgin diagnostic log.");
    }
}
