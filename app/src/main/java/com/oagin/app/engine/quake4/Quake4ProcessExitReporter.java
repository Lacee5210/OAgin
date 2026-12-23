package com.oagin.app.engine.quake4;

import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Environment;

import com.oagin.app.storage.OAginLogger;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Captures Android's process-exit details and openQ4 log for the isolated :quake4 process. */
public final class Quake4ProcessExitReporter {
    private static final String PROCESS_SUFFIX = ":quake4";
    private static final String PREFS_NAME = "oagin_quake4_exit_diagnostics";
    private static final String PREF_REPORTED = "reported_exit_ids";
    private static final int HISTORY_LIMIT = 32;
    private static final long MAX_TRACE_BYTES = 16L * 1024L * 1024L;
    private static final int MAX_ENGINE_LOG_BYTES = 128 * 1024;
    private static final int MAX_ENGINE_LOG_LINES = 120;
    private static final long MAX_LOG_AGE_MS = 15L * 60L * 1000L;
    private static final long FUTURE_SKEW_MS = 30_000L;
    private static final Object LOCK = new Object();
    private static boolean captureRunning;

    private Quake4ProcessExitReporter() { }

    public static void capture(Context context) {
        if (context == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return;
        Context app = context.getApplicationContext();
        synchronized (LOCK) {
            if (captureRunning) return;
            captureRunning = true;
        }
        Thread worker = new Thread(() -> {
            try {
                captureNow(app);
            } catch (RuntimeException failure) {
                OAginLogger.error("QUAKE4_PROCESS_EXIT_CAPTURE_FAILED", "stage=history-query", failure);
            } finally {
                synchronized (LOCK) {
                    captureRunning = false;
                }
            }
        }, "OAgin-Quake4-ExitDiagnostics");
        worker.setDaemon(true);
        worker.start();
    }

    private static void captureNow(Context context) {
        ActivityManager manager = (ActivityManager) context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) {
            OAginLogger.warn("QUAKE4_PROCESS_STATE_SNAPSHOT", "activityManagerAvailable=false");
            return;
        }

        String expectedProcess = context.getPackageName() + PROCESS_SUFFIX;
        reportRunningState(manager, expectedProcess);
        List<ApplicationExitInfo> history = manager.getHistoricalProcessExitReasons(
                context.getPackageName(), 0, HISTORY_LIMIT);
        if (history == null || history.isEmpty()) {
            OAginLogger.info("QUAKE4_PROCESS_EXIT_HISTORY_EMPTY",
                    "process=" + expectedProcess + " queriedRecords=0");
            return;
        }

        SharedPreferences preferences = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        Set<String> reported = new HashSet<>(preferences.getStringSet(PREF_REPORTED, new HashSet<>()));
        int matchingRecords = 0;
        int newRecords = 0;
        for (ApplicationExitInfo exit : history) {
            if (exit == null || !expectedProcess.equals(exit.getProcessName())) continue;
            matchingRecords++;
            String exitId = exit.getTimestamp() + "-" + exit.getPid();
            if (reported.contains(exitId)) continue;

            String reason = reasonName(exit.getReason());
            OAginLogger.info("QUAKE4_PROCESS_EXIT_CAPTURED",
                    "process=" + expectedProcess
                            + " pid=" + exit.getPid()
                            + " timestampMs=" + exit.getTimestamp()
                            + " reason=" + reason
                            + " reasonCode=" + exit.getReason()
                            + " status=" + exit.getStatus()
                            + " importance=" + exit.getImportance()
                            + " pssKb=" + exit.getPss()
                            + " rssKb=" + exit.getRss()
                            + " description=" + clean(exit.getDescription()));
            captureTrace(context, exit, reason);
            captureEngineLog(context, exit);
            reported.add(exitId);
            newRecords++;
        }

        if (reported.size() > HISTORY_LIMIT) {
            List<String> bounded = new ArrayList<>(reported);
            bounded.sort(String::compareTo);
            reported = new HashSet<>(bounded.subList(
                    Math.max(0, bounded.size() - HISTORY_LIMIT), bounded.size()));
        }
        preferences.edit().putStringSet(PREF_REPORTED, reported).apply();
        OAginLogger.info("QUAKE4_PROCESS_EXIT_HISTORY_SCANNED",
                "process=" + expectedProcess + " matchingRecords=" + matchingRecords
                        + " newlyCaptured=" + newRecords);
    }

    private static void reportRunningState(ActivityManager manager, String expectedProcess) {
        try {
            List<ActivityManager.RunningAppProcessInfo> running = manager.getRunningAppProcesses();
            boolean found = false;
            int pid = -1;
            int importance = -1;
            if (running != null) {
                for (ActivityManager.RunningAppProcessInfo process : running) {
                    if (process != null && expectedProcess.equals(process.processName)) {
                        found = true;
                        pid = process.pid;
                        importance = process.importance;
                        break;
                    }
                }
            }
            OAginLogger.info("QUAKE4_PROCESS_STATE_SNAPSHOT",
                    "process=" + expectedProcess + " running=" + found
                            + " pid=" + pid + " importance=" + importance
                            + " processListAvailable=" + (running != null));
        } catch (RuntimeException failure) {
            OAginLogger.error("QUAKE4_PROCESS_STATE_SNAPSHOT_FAILED",
                    "process=" + expectedProcess, failure);
        }
    }

    private static void captureEngineLog(Context context, ApplicationExitInfo exit) {
        try {
            File userData = findRecentUserData(context, exit.getTimestamp());
            if (userData == null) {
                OAginLogger.warn("QUAKE4_POST_EXIT_ENGINE_LOG_UNAVAILABLE",
                        "pid=" + exit.getPid() + " note=no recent safe user-data/openq4.log found");
                return;
            }

            File[] candidates = new File[]{
                    safeChildFile(new File(new File(userData, "baseoq4"), "logs"), "openq4.log"),
                    safeChildFile(new File(userData, "logs"), "openq4.log")
            };
            File selected = null;
            for (File candidate : candidates) {
                if (candidate == null || !candidate.isFile() || !candidate.canRead()) continue;
                if (!isRecent(candidate.lastModified(), exit.getTimestamp())) continue;
                if (selected == null || candidate.lastModified() > selected.lastModified()) selected = candidate;
            }
            if (selected == null) {
                OAginLogger.warn("QUAKE4_POST_EXIT_ENGINE_LOG_UNAVAILABLE",
                        "pid=" + exit.getPid() + " userData=" + userData.getAbsolutePath()
                                + " note=engine log missing or older than 15 minutes");
                return;
            }

            long length = selected.length();
            long offset = Math.max(0L, length - MAX_ENGINE_LOG_BYTES);
            byte[] bytes;
            try (RandomAccessFile input = new RandomAccessFile(selected, "r")) {
                input.seek(offset);
                bytes = new byte[(int) (length - offset)];
                input.readFully(bytes);
            }
            String text = new String(bytes, StandardCharsets.UTF_8);
            String[] lines = text.split("\\r\\n|\\n|\\r", -1);
            int first = Math.max(0, lines.length - MAX_ENGINE_LOG_LINES);
            int captured = 0;
            for (int i = first; i < lines.length; i++) {
                String line = clean(lines[i]);
                if (line.isEmpty()) continue;
                OAginLogger.info("QUAKE4_POST_EXIT_ENGINE_LOG",
                        "pid=" + exit.getPid() + " line=" + (i + 1) + " text=" + line);
                captured++;
            }
            OAginLogger.info("QUAKE4_POST_EXIT_ENGINE_LOG_SUMMARY",
                    "pid=" + exit.getPid() + " path=" + selected.getAbsolutePath()
                            + " bytes=" + length + " capturedBytes=" + bytes.length
                            + " offset=" + offset + " capturedLines=" + captured);
        } catch (IOException | SecurityException failure) {
            OAginLogger.error("QUAKE4_POST_EXIT_ENGINE_LOG_FAILED",
                    "pid=" + exit.getPid(), failure);
        }
    }

    private static File findRecentUserData(Context context, long exitTimestamp) throws IOException {
        File filesRoot = context.getFilesDir().getCanonicalFile();
        File oaginRoot = safeChildDirectory(filesRoot, "oagin");
        if (oaginRoot == null) return null;
        File stagingRoot = safeChildDirectory(oaginRoot, "runtime-staging");
        if (stagingRoot == null) return null;
        File engineRoot = safeChildDirectory(stagingRoot, "quake4_quake4");
        if (engineRoot == null) return null;

        File[] sessions = engineRoot.listFiles();
        if (sessions == null) return null;
        File selected = null;
        long selectedScore = Long.MIN_VALUE;
        for (File rawSession : sessions) {
            if (rawSession == null || Files.isSymbolicLink(rawSession.toPath()) || !rawSession.isDirectory()) continue;
            File session = rawSession.getCanonicalFile();
            if (!engineRoot.equals(session.getParentFile())) continue;
            File userData = safeChildDirectory(session, "user-data");
            if (userData == null) continue;
            File log = safeChildFile(new File(new File(userData, "baseoq4"), "logs"), "openq4.log");
            if (log == null || !log.isFile()) log = safeChildFile(new File(userData, "logs"), "openq4.log");
            long modified = log != null && log.isFile() ? log.lastModified() : userData.lastModified();
            long score = isRecent(modified, exitTimestamp) ? modified : Long.MIN_VALUE;
            if (score > selectedScore) {
                selectedScore = score;
                selected = userData;
            }
        }
        return selected;
    }

    private static boolean isRecent(long modified, long exitTimestamp) {
        return modified > 0L && modified <= exitTimestamp + FUTURE_SKEW_MS
                && exitTimestamp - modified <= MAX_LOG_AGE_MS;
    }

    private static File safeChildDirectory(File parent, String name) throws IOException {
        File raw = new File(parent, name);
        if (Files.isSymbolicLink(raw.toPath())) return null;
        File canonicalParent = parent.getCanonicalFile();
        File canonical = raw.getCanonicalFile();
        if (!canonicalParent.equals(canonical.getParentFile()) || !canonical.isDirectory()) return null;
        return canonical;
    }

    private static File safeChildFile(File parent, String name) throws IOException {
        File raw = new File(parent, name);
        if (Files.isSymbolicLink(raw.toPath())) return null;
        File canonicalParent = parent.getCanonicalFile();
        File canonical = raw.getCanonicalFile();
        if (!canonicalParent.equals(canonical.getParentFile())) return null;
        return canonical;
    }

    private static void captureTrace(Context context, ApplicationExitInfo exit, String reason) {
        File temporary = null;
        try {
            InputStream trace = exit.getTraceInputStream();
            if (trace == null) {
                OAginLogger.warn("QUAKE4_PROCESS_EXIT_TRACE_UNAVAILABLE",
                        "pid=" + exit.getPid() + " reason=" + reason);
                return;
            }

            File directory = resolveLogDirectory(context);
            String filename = "quake4-exit-trace-" + exit.getTimestamp() + "-" + exit.getPid() + ".pb";
            File destination = new File(directory, filename);
            temporary = new File(directory, filename + ".tmp");
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long bytes = 0L;
            try (InputStream input = trace;
                 FileOutputStream output = new FileOutputStream(temporary, false)) {
                byte[] buffer = new byte[32 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count <= 0) continue;
                    bytes += count;
                    if (bytes > MAX_TRACE_BYTES) {
                        throw new IOException("Android Quake 4 process-exit trace exceeded 16 MiB.");
                    }
                    output.write(buffer, 0, count);
                    digest.update(buffer, 0, count);
                }
                output.flush();
                output.getFD().sync();
            }
            if (destination.exists() && !destination.delete()) {
                throw new IOException("Could not replace the previous Quake 4 exit trace.");
            }
            if (!temporary.renameTo(destination)) {
                throw new IOException("Could not atomically publish the Quake 4 exit trace.");
            }
            temporary = null;
            OAginLogger.info("QUAKE4_NATIVE_TOMBSTONE_SAVED",
                    "path=" + destination.getAbsolutePath() + " bytes=" + bytes
                            + " sha256=" + toHex(digest.digest()) + " reason=" + reason);
        } catch (IOException | java.security.NoSuchAlgorithmException | SecurityException failure) {
            OAginLogger.error("QUAKE4_PROCESS_EXIT_TRACE_SAVE_FAILED",
                    "pid=" + exit.getPid() + " reason=" + reason, failure);
        } finally {
            if (temporary != null && temporary.exists()) temporary.delete();
        }
    }

    private static File resolveLogDirectory(Context context) throws IOException {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
                && Environment.isExternalStorageManager()
                && Environment.MEDIA_MOUNTED.equals(Environment.getExternalStorageState())) {
            File root = new File(Environment.getExternalStorageDirectory(), "OAgin").getCanonicalFile();
            File logs = new File(root, "Logs").getCanonicalFile();
            ensureDirectory(root);
            ensureDirectory(logs);
            if (!logs.getPath().startsWith(root.getPath() + File.separator)) {
                throw new IOException("Quake 4 trace directory escaped the OAgin root.");
            }
            return logs;
        }
        File logs = new File(new File(context.getFilesDir(), "oagin"), "Logs").getCanonicalFile();
        ensureDirectory(logs);
        return logs;
    }

    private static void ensureDirectory(File directory) throws IOException {
        if (Files.isSymbolicLink(directory.toPath())) throw new IOException("Refusing symbolic-link diagnostics directory.");
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create diagnostics directory: " + directory);
        }
        if (!directory.isDirectory() || !directory.canWrite() || Files.isSymbolicLink(directory.toPath())) {
            throw new IOException("Diagnostics directory is not safely writable: " + directory);
        }
    }

    private static String reasonName(int reason) {
        switch (reason) {
            case ApplicationExitInfo.REASON_ANR: return "ANR";
            case ApplicationExitInfo.REASON_CRASH: return "JAVA_CRASH";
            case ApplicationExitInfo.REASON_CRASH_NATIVE: return "NATIVE_CRASH";
            case ApplicationExitInfo.REASON_SIGNALED: return "SIGNALED";
            case ApplicationExitInfo.REASON_LOW_MEMORY: return "LOW_MEMORY";
            case ApplicationExitInfo.REASON_EXIT_SELF: return "EXIT_SELF";
            case ApplicationExitInfo.REASON_INITIALIZATION_FAILURE: return "INITIALIZATION_FAILURE";
            case ApplicationExitInfo.REASON_DEPENDENCY_DIED: return "DEPENDENCY_DIED";
            case ApplicationExitInfo.REASON_EXCESSIVE_RESOURCE_USAGE: return "EXCESSIVE_RESOURCE_USAGE";
            case ApplicationExitInfo.REASON_OTHER: return "OTHER";
            default: return "UNKNOWN";
        }
    }

    private static String clean(String value) {
        if (value == null) return "";
        String result = value.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ').trim();
        return result.length() > 1800 ? result.substring(0, 1800) + "...[truncated]" : result;
    }

    private static String toHex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) value.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        return value.toString();
    }
}
