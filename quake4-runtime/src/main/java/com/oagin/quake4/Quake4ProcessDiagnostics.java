package com.oagin.quake4;

import android.content.Context;
import android.os.Build;
import android.os.Environment;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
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
    private static volatile File engineLogDirectory;
    private static volatile File engineUserDataDirectory;
    private static volatile long processStartedAtMillis;
    private static final long MAX_LIVE_ENGINE_LOG_BYTES = 192L * 1024L;
    private static final int MAX_LIVE_ENGINE_LOG_LINES = 180;
    private static boolean crashHandlerInstalled;

    private Quake4ProcessDiagnostics() { }

    static void initialize(Context context) {
        synchronized (LOCK) {
            appContext = context == null ? null : context.getApplicationContext();
            processStartedAtMillis = System.currentTimeMillis();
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

    /** Register only the validated app-private Quake 4 profile logs directory. */
    static void setEngineLogDirectory(File directory) {
        Context context = appContext;
        if (context == null || directory == null) {
            warn("QUAKE4_ENGINE_LOG_DIRECTORY_UNAVAILABLE", "contextOrDirectoryMissing=true");
            return;
        }
        try {
            File requestedUserData = directory.getParentFile();
            if (requestedUserData == null
                    || Files.isSymbolicLink(directory.toPath())
                    || Files.isSymbolicLink(requestedUserData.toPath())) {
                throw new IOException("Refusing symbolic-link Quake 4 profile/log directory.");
            }
            File candidate = directory.getCanonicalFile();
            File allowedRoot = new File(context.getFilesDir(),
                    "oagin/runtime-staging/quake4_quake4").getCanonicalFile();
            String prefix = allowedRoot.getPath() + File.separator;
            File userData = candidate.getParentFile();
            if (!candidate.getName().equals("logs") || userData == null
                    || !"user-data".equals(userData.getName())
                    || !candidate.getPath().startsWith(prefix)
                    || !candidate.isDirectory() || !candidate.canRead()) {
                throw new IOException("Quake 4 engine log directory is outside the validated private profile.");
            }
            engineLogDirectory = candidate;
            engineUserDataDirectory = userData.getCanonicalFile();
            info("QUAKE4_ENGINE_LOG_DIRECTORY_READY",
                    "openAlPath=" + new File(candidate, "openal-soft.log").getAbsolutePath()
                            + " openQ4Path=" + new File(engineUserDataDirectory,
                                    "baseoq4/logs/openq4.log").getAbsolutePath());
        } catch (IOException | SecurityException failure) {
            error("QUAKE4_ENGINE_LOG_DIRECTORY_REJECTED", "directory=" + directory, failure);
        }
    }

    /** Copy bounded tails of the separate native engine/audio logs into the exported app log. */
    static void captureLiveEngineLogs(String stage) {
        File userDataDirectory = engineUserDataDirectory;
        if (engineLogDirectory == null || userDataDirectory == null) {
            warn("QUAKE4_LIVE_ENGINE_LOGS_UNAVAILABLE",
                    "stage=" + clean(stage) + " reason=engine-log-directory-not-registered");
            return;
        }
        // openQ4 resolves logFileName relative to its baseoq4 save-game tree:
        // <fs_savepath>/baseoq4/logs/openq4.log. OpenAL uses the explicit
        // ALSOFT_LOGFILE path directly under <fs_savepath>/logs/.
        captureLiveEngineLog(userDataDirectory, "baseoq4/logs/openq4.log", stage);
        captureLiveEngineLog(userDataDirectory, "logs/openal-soft.log", stage);
    }

    private static void captureLiveEngineLog(File userDataDirectory, String relativePath, String stage) {
        File source = new File(userDataDirectory, relativePath);
        File directory = source.getParentFile();
        try {
            verifyNoSymlinksWithinProfile(userDataDirectory, source);
            File canonicalUserData = userDataDirectory.getCanonicalFile();
            File canonicalDirectory = directory.getCanonicalFile();
            File canonicalSource = source.getCanonicalFile();
            String profilePrefix = canonicalUserData.getPath() + File.separator;
            if (!canonicalSource.getPath().startsWith(profilePrefix)
                    || !canonicalDirectory.equals(canonicalSource.getParentFile())
                    || !canonicalSource.isFile() || !canonicalSource.canRead()) {
                warn("QUAKE4_LIVE_ENGINE_LOG_UNAVAILABLE",
                        "stage=" + clean(stage) + " file=" + relativePath
                                + " reason=missing-or-outside-profile");
                return;
            }
            long modified = canonicalSource.lastModified();
            if (modified <= 0L || modified + 30_000L < processStartedAtMillis) {
                warn("QUAKE4_LIVE_ENGINE_LOG_STALE",
                        "stage=" + clean(stage) + " file=" + relativePath
                                + " modified=" + modified + " processStarted=" + processStartedAtMillis);
                return;
            }
            long length = canonicalSource.length();
            long offset = Math.max(0L, length - MAX_LIVE_ENGINE_LOG_BYTES);
            byte[] bytes;
            try (RandomAccessFile input = new RandomAccessFile(canonicalSource, "r")) {
                input.seek(offset);
                bytes = new byte[(int) (length - offset)];
                input.readFully(bytes);
            }
            String text = new String(bytes, StandardCharsets.UTF_8);
            String[] lines = text.split("\\r\\n|\\n|\\r", -1);
            int first = Math.max(0, lines.length - MAX_LIVE_ENGINE_LOG_LINES);
            int captured = 0;
            for (int index = first; index < lines.length; index++) {
                String line = clean(lines[index]);
                if (line.isEmpty()) continue;
                info("QUAKE4_LIVE_ENGINE_LOG",
                        "stage=" + clean(stage) + " file=" + relativePath
                                + " tailLine=" + (index + 1) + " text=" + line);
                captured++;
            }
            info("QUAKE4_LIVE_ENGINE_LOG_SUMMARY",
                    "stage=" + clean(stage) + " file=" + relativePath + " bytes=" + length
                            + " capturedBytes=" + bytes.length + " offset=" + offset
                            + " capturedLines=" + captured + " truncatedLines=" + first);
        } catch (IOException | SecurityException failure) {
            error("QUAKE4_LIVE_ENGINE_LOG_CAPTURE_FAILED",
                    "stage=" + clean(stage) + " file=" + relativePath, failure);
        }
    }

    /** Refuse symlink path components and paths that escape this private Quake 4 profile. */
    private static void verifyNoSymlinksWithinProfile(File userDataDirectory, File target) throws IOException {
        File canonicalRoot = userDataDirectory.getCanonicalFile();
        File absoluteTarget = target.getAbsoluteFile();
        String rootPath = canonicalRoot.getPath();
        String prefix = rootPath + File.separator;
        String targetPath = absoluteTarget.getPath();
        if (!targetPath.startsWith(prefix) || Files.isSymbolicLink(canonicalRoot.toPath())) {
            throw new IOException("Quake 4 engine log path escaped its private profile.");
        }
        File component = absoluteTarget;
        while (component != null && !component.equals(canonicalRoot)) {
            if (Files.isSymbolicLink(component.toPath())) {
                throw new IOException("Refusing symbolic-link component in Quake 4 engine log path.");
            }
            component = component.getParentFile();
        }
        if (component == null) {
            throw new IOException("Quake 4 engine log path is not inside its private profile.");
        }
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
