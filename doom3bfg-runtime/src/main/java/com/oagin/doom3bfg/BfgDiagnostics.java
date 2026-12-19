package com.oagin.doom3bfg;

import android.content.Context;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Process;
import android.os.SystemClock;
import android.util.Log;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Diagnostics for the isolated :doom3bfg process.
 *
 * Q3E redirects native stdout/stderr to files in the engine working directory.
 * The app's normal logger runs in another process, so this class mirrors those
 * files into the shared OAgin log (or the same private fallback).
 */
public final class BfgDiagnostics {
    private static final String TAG = "OAgin.DOOMBFG";
    private static final long MAX_LOG_BYTES = 5L * 1024L * 1024L;
    private static final int MAX_LINES_PER_POLL = 80;
    private static final long MAX_BACKLOG_BYTES = 256L * 1024L;
    private static final long HEARTBEAT_INTERVAL_MS = 10_000L;
    private static final Object LOCK = new Object();

    private BfgDiagnostics() { }

    public static void info(Context context, String event, String details) {
        append(context, Log.INFO, "INFO", event, details, null);
    }

    public static void warn(Context context, String event, String details) {
        append(context, Log.WARN, "WARN", event, details, null);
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
        if (context == null) return;

        synchronized (LOCK) {
            try {
                appendLine(resolveLogFile(context.getApplicationContext()), record);
            } catch (IOException | SecurityException writeFailure) {
                Log.e(TAG, "Could not append BFG diagnostics to OAgin/Logs/oagin.log.", writeFailure);
                try {
                    appendLine(privateLogFile(context.getApplicationContext()), record);
                } catch (IOException | SecurityException fallbackFailure) {
                    Log.e(TAG, "Private BFG diagnostic fallback is also unavailable.", fallbackFailure);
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
                // Use the application's private fallback below.
            }
        }
        return privateLogFile(context);
    }

    private static File privateLogFile(Context context) {
        return new File(new File(new File(context.getFilesDir(), "oagin"), "Logs"), "oagin.log");
    }

    private static void appendLine(File target, String record) throws IOException {
        File parent = target.getParentFile();
        if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) {
            throw new IOException("Could not create BFG diagnostic log directory.");
        }
        if (Files.isSymbolicLink(parent.toPath()) || Files.isSymbolicLink(target.toPath())) {
            throw new IOException("Refusing a symbolic-link BFG diagnostic log path.");
        }
        if (target.isFile() && target.length() > MAX_LOG_BYTES) {
            File previous = new File(parent, "oagin.previous.log");
            if (!previous.exists() || previous.delete()) target.renameTo(previous);
        }
        try (java.io.FileOutputStream output = new java.io.FileOutputStream(target, true)) {
            output.write((record + System.lineSeparator()).getBytes(StandardCharsets.UTF_8));
            output.flush();
        }
    }

    private static String compact(String value) {
        if (value == null || value.trim().isEmpty()) return "";
        String clean = value.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ').trim();
        return clean.length() > 2800 ? clean.substring(0, 2800) : clean;
    }

    /**
     * Remove only the two known Q3E output files from this exact private BFG base directory.
     * This prevents a failed earlier launch from being mistaken for output from the new PID.
     */
    public static void prepareNativeOutputFiles(Context context, File baseDirectory) throws IOException {
        if (context == null || baseDirectory == null) throw new IOException("BFG native output directory is missing.");
        File base = baseDirectory.getCanonicalFile();
        File filesRoot = new File(context.getFilesDir(), "oagin/runtime-staging").getCanonicalFile();
        File cacheRoot = new File(context.getCacheDir(), "oagin/runtime-staging").getCanonicalFile();
        if (!base.toPath().startsWith(filesRoot.toPath())
                && !base.toPath().startsWith(cacheRoot.toPath())) {
            throw new IOException("BFG native output directory is outside private runtime staging.");
        }
        if (!base.isDirectory() || Files.isSymbolicLink(base.toPath())) {
            throw new IOException("BFG native output directory is missing or unsafe.");
        }
        for (String name : new String[]{"stdout.txt", "stderr.txt"}) {
            File raw = new File(base, name);
            if (Files.isSymbolicLink(raw.toPath())) {
                throw new IOException("Refusing a symbolic-link BFG native output file: " + name);
            }
            File output = raw.getCanonicalFile();
            if (!base.equals(output.getParentFile())) {
                throw new IOException("BFG native output file escaped its base directory: " + name);
            }
            boolean existed = output.exists();
            long previousBytes = existed && output.isFile() ? output.length() : -1L;
            if (existed && (!output.isFile() || !output.delete())) {
                throw new IOException("Could not clear previous BFG native output file: " + name);
            }
            info(context, "BFG_NATIVE_OUTPUT_TARGET_READY",
                    "file=" + name + " path=" + output.getAbsolutePath()
                            + " previousExists=" + existed + " previousBytes=" + previousBytes);
        }
    }

    /** Tails native output as soon as the Q3E initializer creates its redirection files. */
    public static final class NativeOutputMonitor {
        private final Context context;
        private final File baseDirectory;
        private HandlerThread workerThread;
        private Handler handler;
        private long stdoutOffset;
        private long stderrOffset;
        private long lastHeartbeatElapsedRealtime;
        private volatile boolean running;

        private final Runnable poll = new Runnable() {
            @Override public void run() {
                if (!running) return;
                drain();
                long now = SystemClock.elapsedRealtime();
                if (now - lastHeartbeatElapsedRealtime >= HEARTBEAT_INTERVAL_MS) {
                    lastHeartbeatElapsedRealtime = now;
                    reportOutputHeartbeat();
                }
                if (running) handler.postDelayed(this, 1000L);
            }
        };

        public NativeOutputMonitor(Context context, File baseDirectory) {
            this.context = context.getApplicationContext();
            this.baseDirectory = baseDirectory;
        }

        public synchronized void start() {
            if (running) return;
            workerThread = new HandlerThread("OAgin-BFG-NativeLogs");
            workerThread.start();
            handler = new Handler(workerThread.getLooper());
            running = true;
            lastHeartbeatElapsedRealtime = SystemClock.elapsedRealtime();
            info(context, "BFG_NATIVE_OUTPUT_MONITOR_STARTED",
                    "base=" + safePath(baseDirectory) + " files=stdout.txt,stderr.txt intervalMs=1000");
            handler.post(poll);
        }

        public synchronized void stop() {
            if (!running) return;
            running = false;
            Handler currentHandler = handler;
            HandlerThread currentThread = workerThread;
            if (currentHandler == null || currentThread == null) return;
            currentHandler.removeCallbacks(poll);
            currentHandler.post(() -> {
                drain();
                info(context, "BFG_NATIVE_OUTPUT_MONITOR_STOPPED",
                        "stdoutOffset=" + stdoutOffset + " stderrOffset=" + stderrOffset);
                currentThread.quitSafely();
            });
            handler = null;
            workerThread = null;
        }

        private void drain() {
            drainFile("stdout.txt", "BFG_NATIVE_STDOUT", true);
            drainFile("stderr.txt", "BFG_NATIVE_STDERR", false);
        }

        private void reportOutputHeartbeat() {
            info(context, "BFG_NATIVE_OUTPUT_HEARTBEAT",
                    describeOutputFile("stdout.txt", stdoutOffset) + " "
                            + describeOutputFile("stderr.txt", stderrOffset));
        }

        private String describeOutputFile(String name, long offset) {
            String prefix = name.startsWith("stdout") ? "stdout" : "stderr";
            try {
                File rawBase = baseDirectory.getAbsoluteFile();
                if (Files.isSymbolicLink(rawBase.toPath())) return prefix + "Status=symlink";
                File base = rawBase.getCanonicalFile();
                File filesRoot = new File(context.getFilesDir(), "oagin/runtime-staging").getCanonicalFile();
                File cacheRoot = new File(context.getCacheDir(), "oagin/runtime-staging").getCanonicalFile();
                if (!base.toPath().startsWith(filesRoot.toPath())
                        && !base.toPath().startsWith(cacheRoot.toPath())) {
                    return prefix + "Status=outside-private-staging";
                }
                File rawFile = new File(rawBase, name);
                if (Files.isSymbolicLink(rawFile.toPath())) return prefix + "Status=symlink";
                File file = rawFile.getCanonicalFile();
                if (!base.equals(file.getParentFile())) return prefix + "Status=unexpected-parent";
                boolean exists = file.isFile();
                return prefix + "Exists=" + exists
                        + " " + prefix + "Readable=" + (exists && file.canRead())
                        + " " + prefix + "Bytes=" + (exists ? file.length() : -1L)
                        + " " + prefix + "Modified=" + (exists ? file.lastModified() : 0L)
                        + " " + prefix + "Offset=" + offset;
            } catch (IOException | SecurityException failure) {
                return prefix + "StatusError=" + failure.getClass().getSimpleName();
            }
        }

        private void drainFile(String name, String event, boolean standardOutput) {
            long offset = standardOutput ? stdoutOffset : stderrOffset;
            try {
                File rawBase = baseDirectory.getAbsoluteFile();
                if (Files.isSymbolicLink(rawBase.toPath())) {
                    warn(context, "BFG_NATIVE_LOG_PATH_REJECTED", "base directory is a symbolic link");
                    return;
                }
                File base = rawBase.getCanonicalFile();
                File filesRoot = new File(context.getFilesDir(), "oagin/runtime-staging").getCanonicalFile();
                File cacheRoot = new File(context.getCacheDir(), "oagin/runtime-staging").getCanonicalFile();
                if (!base.toPath().startsWith(filesRoot.toPath())
                        && !base.toPath().startsWith(cacheRoot.toPath())) {
                    warn(context, "BFG_NATIVE_LOG_PATH_REJECTED", "base is outside private runtime staging");
                    return;
                }
                File rawFile = new File(rawBase, name);
                if (Files.isSymbolicLink(rawFile.toPath())) return;
                File file = rawFile.getCanonicalFile();
                if (!base.equals(file.getParentFile()) || !file.isFile() || !file.canRead()) return;

                try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
                    long length = input.length();
                    if (length < offset) {
                        offset = 0L;
                        info(context, "BFG_NATIVE_LOG_RESET", "file=" + name + " reason=file-truncated");
                    }
                    if (length - offset > MAX_BACKLOG_BYTES) {
                        long oldOffset = offset;
                        input.seek(length - MAX_BACKLOG_BYTES);
                        while (input.getFilePointer() < length) {
                            if (input.read() == '\n') break;
                        }
                        offset = input.getFilePointer();
                        info(context, "BFG_NATIVE_LOG_BACKLOG_TRIMMED",
                                "file=" + name + " skippedBytes=" + (offset - oldOffset));
                    }

                    input.seek(offset);
                    int lines = 0;
                    while (input.getFilePointer() < length && lines < MAX_LINES_PER_POLL) {
                        long lineStart = input.getFilePointer();
                        String raw = input.readLine();
                        long lineEnd = input.getFilePointer();
                        if (raw == null) break;

                        // Do not advance past a line still being written by the native engine.
                        if (lineEnd >= length && lineEnd > lineStart) {
                            input.seek(lineEnd - 1L);
                            int terminator = input.read();
                            input.seek(lineEnd);
                            if (terminator != '\n' && terminator != '\r') {
                                input.seek(lineStart);
                                break;
                            }
                        }

                        offset = lineEnd;
                        String decoded = new String(raw.getBytes(StandardCharsets.ISO_8859_1),
                                StandardCharsets.UTF_8);
                        info(context, event, "file=" + name + " line=" + compact(decoded));
                        lines++;
                    }
                }
            } catch (IOException | SecurityException failure) {
                error(context, "BFG_NATIVE_LOG_READ_FAILED", "file=" + name, failure);
            }
            if (standardOutput) stdoutOffset = offset;
            else stderrOffset = offset;
        }

        private static String safePath(File file) {
            try { return file == null ? "" : file.getCanonicalPath(); }
            catch (IOException ignored) { return file == null ? "" : file.getAbsolutePath(); }
        }
    }
}
