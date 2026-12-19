package com.oagin.app.engine.doom3bfg;

import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Environment;

import com.oagin.app.storage.OAginLogger;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Captures Android's historical exit record for OAgin's isolated BFG process.
 *
 * The BFG process can fail in native code while the main launcher remains alive.
 * This reporter runs from the main process on resume, records the system reason,
 * and saves any available ANR/native tombstone trace into OAgin/Logs.
 */
public final class BfgProcessExitReporter {
    private static final String PROCESS_SUFFIX = ":doom3bfg";
    private static final String PREFS_NAME = "oagin_bfg_exit_diagnostics";
    private static final String PREF_REPORTED = "reported_exit_ids";
    private static final int HISTORY_LIMIT = 32;
    private static final long MAX_TRACE_BYTES = 16L * 1024L * 1024L;
    private static final int MAX_NATIVE_OUTPUT_BYTES = 96 * 1024;
    private static final int MAX_NATIVE_OUTPUT_LINES = 120;
    private static final int MAX_NATIVE_OUTPUT_LINE_CHARS = 1800;
    private static final long MAX_NATIVE_OUTPUT_AGE_MS = 15L * 60L * 1000L;
    private static final long NATIVE_OUTPUT_FUTURE_SKEW_MS = 30_000L;
    private static final Object LOCK = new Object();
    private static boolean captureRunning;

    private BfgProcessExitReporter() { }

    public static void capture(Context context) {
        if (context == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return;
        final Context app = context.getApplicationContext();
        synchronized (LOCK) {
            if (captureRunning) return;
            captureRunning = true;
        }
        Thread worker = new Thread(() -> {
            try {
                captureNow(app);
            } catch (RuntimeException failure) {
                OAginLogger.error("BFG_PROCESS_EXIT_CAPTURE_FAILED",
                        "stage=history-query", failure);
            } finally {
                synchronized (LOCK) {
                    captureRunning = false;
                }
            }
        }, "OAgin-BFG-ExitDiagnostics");
        worker.setDaemon(true);
        worker.start();
    }

    private static void captureNow(Context context) {
        ActivityManager manager = (ActivityManager) context.getSystemService(Context.ACTIVITY_SERVICE);
        if (manager == null) {
            OAginLogger.warn("BFG_PROCESS_STATE_SNAPSHOT", "activityManagerAvailable=false");
            return;
        }

        String expectedProcess = context.getPackageName() + PROCESS_SUFFIX;
        reportRunningState(manager, expectedProcess);

        List<ApplicationExitInfo> history = manager.getHistoricalProcessExitReasons(
                context.getPackageName(), 0, HISTORY_LIMIT);
        if (history == null || history.isEmpty()) {
            OAginLogger.info("BFG_PROCESS_EXIT_HISTORY_EMPTY",
                    "process=" + expectedProcess + " queriedRecords=0");
            return;
        }

        SharedPreferences preferences = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        Set<String> reported = new HashSet<>(
                preferences.getStringSet(PREF_REPORTED, new HashSet<>()));
        int matchingRecords = 0;
        int newRecords = 0;
        for (ApplicationExitInfo exit : history) {
            if (exit == null || !expectedProcess.equals(exit.getProcessName())) continue;
            matchingRecords++;
            String exitId = exit.getTimestamp() + "-" + exit.getPid();
            if (reported.contains(exitId)) continue;

            String reason = reasonName(exit.getReason());
            String description = clean(exit.getDescription());
            OAginLogger.info("BFG_PROCESS_EXIT_CAPTURED",
                    "process=" + expectedProcess
                            + " pid=" + exit.getPid()
                            + " timestampMs=" + exit.getTimestamp()
                            + " reason=" + reason
                            + " reasonCode=" + exit.getReason()
                            + " status=" + exit.getStatus()
                            + " importance=" + exit.getImportance()
                            + " pssKb=" + exit.getPss()
                            + " rssKb=" + exit.getRss()
                            + " description=" + description);

            captureTrace(context, exit, reason);
            // The isolated :doom3bfg process can die before its 1-second log tailer drains.
            // Read its last native output directly from the shared app-private staging tree.
            captureNativeOutput(context, exit, reason);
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
        OAginLogger.info("BFG_PROCESS_EXIT_HISTORY_SCANNED",
                "process=" + expectedProcess + " matchingRecords=" + matchingRecords
                        + " newlyCaptured=" + newRecords);
    }

    private static void captureNativeOutput(Context context, ApplicationExitInfo exit, String reason) {
        try {
            File base = findRecentBfgBaseDirectory(context, exit.getTimestamp());
            if (base == null) {
                OAginLogger.warn("BFG_POST_EXIT_NATIVE_OUTPUT_UNAVAILABLE",
                        "pid=" + exit.getPid() + " reason=" + reason
                                + " note=no recent safe BFG base/stdout.txt or stderr.txt found");
                return;
            }
            captureNativeOutputFile(exit.getPid(), exit.getTimestamp(), base, "stdout.txt", "BFG_POST_EXIT_NATIVE_STDOUT");
            captureNativeOutputFile(exit.getPid(), exit.getTimestamp(), base, "stderr.txt", "BFG_POST_EXIT_NATIVE_STDERR");
        } catch (IOException | SecurityException failure) {
            OAginLogger.error("BFG_POST_EXIT_NATIVE_OUTPUT_FAILED",
                    "pid=" + exit.getPid() + " reason=" + reason, failure);
        }
    }

    private static File findRecentBfgBaseDirectory(Context context, long exitTimestamp) throws IOException {
        File filesRoot = context.getFilesDir().getCanonicalFile();
        File oaginRoot = safeChildDirectory(filesRoot, "oagin");
        if (oaginRoot == null) return null;
        File stagingRoot = safeChildDirectory(oaginRoot, "runtime-staging");
        if (stagingRoot == null) return null;
        File engineRoot = safeChildDirectory(stagingRoot, "doom3bfg_doom3bfg");
        if (engineRoot == null) return null;

        File[] sessions = engineRoot.listFiles();
        if (sessions == null) return null;
        File selectedBase = null;
        long selectedScore = Long.MIN_VALUE;
        for (File rawSession : sessions) {
            if (rawSession == null || Files.isSymbolicLink(rawSession.toPath()) || !rawSession.isDirectory()) continue;
            File session = rawSession.getCanonicalFile();
            if (!engineRoot.equals(session.getParentFile())) continue;
            File incoming = safeChildDirectory(session, "game-incoming");
            if (incoming == null) continue;
            File base = safeChildDirectory(incoming, "base");
            if (base == null) continue;
            File common = safeChildFile(base, "_common.resources");
            if (common == null || !common.isFile() || !common.canRead()) continue;

            File stdout = safeChildFile(base, "stdout.txt");
            File stderr = safeChildFile(base, "stderr.txt");
            long stdoutModified = stdout != null && stdout.isFile() ? stdout.lastModified() : 0L;
            long stderrModified = stderr != null && stderr.isFile() ? stderr.lastModified() : 0L;
            long stdoutBytes = stdout != null && stdout.isFile() ? stdout.length() : -1L;
            long stderrBytes = stderr != null && stderr.isFile() ? stderr.length() : -1L;
            boolean stdoutRecent = isRecentNativeOutput(stdoutModified, exitTimestamp);
            boolean stderrRecent = isRecentNativeOutput(stderrModified, exitTimestamp);
            OAginLogger.info("BFG_POST_EXIT_NATIVE_OUTPUT_CANDIDATE",
                    "pidExitMs=" + exitTimestamp + " session=" + session.getName()
                            + " base=" + base.getAbsolutePath()
                            + " commonBytes=" + common.length() + " commonModified=" + common.lastModified()
                            + " stdoutExists=" + (stdout != null && stdout.isFile())
                            + " stdoutBytes=" + stdoutBytes + " stdoutModified=" + stdoutModified
                            + " stdoutRecent=" + stdoutRecent
                            + " stderrExists=" + (stderr != null && stderr.isFile())
                            + " stderrBytes=" + stderrBytes + " stderrModified=" + stderrModified
                            + " stderrRecent=" + stderrRecent);

            long newestRecentOutput = Math.max(
                    stdoutRecent ? stdoutModified : Long.MIN_VALUE,
                    stderrRecent ? stderrModified : Long.MIN_VALUE);
            // Prefer a base containing fresh native output. If Q3E aborted before creating
            // stdout/stderr, still select the just-staged session so explicit *_UNAVAILABLE
            // diagnostics identify the candidate directory instead of hiding it as "no base".
            long score = newestRecentOutput != Long.MIN_VALUE
                    ? newestRecentOutput : common.lastModified();
            if (score > selectedScore) {
                selectedScore = score;
                selectedBase = base;
            }
        }
        return selectedBase;
    }

    private static boolean isRecentNativeOutput(long modified, long exitTimestamp) {
        return modified > 0L && modified <= exitTimestamp + NATIVE_OUTPUT_FUTURE_SKEW_MS
                && exitTimestamp - modified <= MAX_NATIVE_OUTPUT_AGE_MS;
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

    private static void captureNativeOutputFile(int pid, long exitTimestamp, File base, String name, String event) {
        File output = null;
        try {
            output = safeChildFile(base, name);
            if (output == null || !output.isFile() || !output.canRead()) {
                OAginLogger.warn(event + "_UNAVAILABLE", "pid=" + pid + " file=" + name
                        + " base=" + base.getAbsolutePath());
                return;
            }
            long modified = output.lastModified();
            if (!isRecentNativeOutput(modified, exitTimestamp)) {
                OAginLogger.warn(event + "_STALE_OR_OUT_OF_WINDOW",
                        "pid=" + pid + " file=" + name + " bytes=" + output.length()
                                + " modified=" + modified + " exitTimestamp=" + exitTimestamp);
                return;
            }
            long length = output.length();
            long offset = Math.max(0L, length - MAX_NATIVE_OUTPUT_BYTES);
            byte[] bytes;
            try (RandomAccessFile input = new RandomAccessFile(output, "r")) {
                input.seek(offset);
                bytes = new byte[(int) (length - offset)];
                input.readFully(bytes);
            }

            String text = new String(bytes, StandardCharsets.UTF_8);
            if (offset > 0L) {
                int newline = text.indexOf('\n');
                if (newline >= 0) text = text.substring(newline + 1);
            }
            String[] lines = text.split("\\r\\n|\\n|\\r", -1);
            int first = Math.max(0, lines.length - MAX_NATIVE_OUTPUT_LINES);
            int captured = 0;
            for (int i = first; i < lines.length; i++) {
                String line = lines[i].replace((char) 0, ' ').trim();
                if (line.isEmpty()) continue;
                if (line.length() > MAX_NATIVE_OUTPUT_LINE_CHARS) {
                    line = line.substring(0, MAX_NATIVE_OUTPUT_LINE_CHARS) + "...[truncated]";
                }
                OAginLogger.info(event, "pid=" + pid + " file=" + name + " line=" + (i + 1) + " text=" + line);
                captured++;
            }
            OAginLogger.info(event + "_SUMMARY",
                    "pid=" + pid + " path=" + output.getAbsolutePath()
                            + " bytes=" + length + " capturedBytes=" + bytes.length
                            + " offset=" + offset + " capturedLines=" + captured);
        } catch (IOException | SecurityException failure) {
            OAginLogger.error(event + "_FAILED",
                    "pid=" + pid + " file=" + name
                            + (output == null ? "" : " path=" + output.getAbsolutePath()), failure);
        }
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
            OAginLogger.info("BFG_PROCESS_STATE_SNAPSHOT",
                    "process=" + expectedProcess + " running=" + found
                            + " pid=" + pid + " importance=" + importance
                            + " processListAvailable=" + (running != null));
        } catch (RuntimeException failure) {
            OAginLogger.error("BFG_PROCESS_STATE_SNAPSHOT_FAILED",
                    "process=" + expectedProcess, failure);
        }
    }

    private static void captureTrace(Context context, ApplicationExitInfo exit, String reason) {
        File temporary = null;
        try {
            InputStream trace = exit.getTraceInputStream();
            if (trace == null) {
                OAginLogger.warn("BFG_PROCESS_EXIT_TRACE_UNAVAILABLE",
                        "pid=" + exit.getPid() + " reason=" + reason
                                + " note=Android may not retain a trace for every process exit");
                return;
            }

            File directory = resolveLogDirectory(context);
            String filename = "bfg-exit-trace-" + exit.getTimestamp() + "-" + exit.getPid() + ".pb";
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
                        throw new IOException("Android process-exit trace exceeded the 16 MiB safety limit.");
                    }
                    output.write(buffer, 0, count);
                    digest.update(buffer, 0, count);
                }
                output.flush();
                output.getFD().sync();
            }

            if (destination.exists() && !destination.delete()) {
                throw new IOException("Could not replace the previous BFG process-exit trace.");
            }
            if (!temporary.renameTo(destination)) {
                throw new IOException("Could not atomically publish the BFG process-exit trace.");
            }
            temporary = null;
            OAginLogger.info("BFG_NATIVE_TOMBSTONE_SAVED",
                    "path=" + destination.getAbsolutePath() + " bytes=" + bytes
                            + " sha256=" + toHex(digest.digest()) + " reason=" + reason);
        } catch (IOException | NoSuchAlgorithmException | SecurityException failure) {
            OAginLogger.error("BFG_PROCESS_EXIT_TRACE_SAVE_FAILED",
                    "pid=" + exit.getPid() + " reason=" + reason, failure);
        } finally {
            if (temporary != null && temporary.exists()) temporary.delete();
        }
    }

    private static File resolveLogDirectory(Context context) throws IOException {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
                && Environment.isExternalStorageManager()
                && Environment.MEDIA_MOUNTED.equals(Environment.getExternalStorageState())) {
            File sharedRoot = new File(Environment.getExternalStorageDirectory(), "OAgin");
            File sharedLogs = new File(sharedRoot, "Logs");
            ensureSafeDirectory(sharedRoot);
            ensureSafeDirectory(sharedLogs);
            String rootPath = sharedRoot.getCanonicalPath() + File.separator;
            if (!sharedLogs.getCanonicalPath().startsWith(rootPath)) {
                throw new IOException("The shared BFG trace directory escaped the OAgin root.");
            }
            return sharedLogs.getCanonicalFile();
        }

        File privateLogs = new File(new File(context.getFilesDir(), "oagin"), "Logs");
        ensureSafeDirectory(privateLogs);
        return privateLogs.getCanonicalFile();
    }

    private static void ensureSafeDirectory(File directory) throws IOException {
        if (java.nio.file.Files.isSymbolicLink(directory.toPath())) {
            throw new IOException("Refusing a symbolic-link BFG diagnostics directory.");
        }
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create BFG diagnostics directory: " + directory);
        }
        if (!directory.isDirectory() || !directory.canWrite()
                || java.nio.file.Files.isSymbolicLink(directory.toPath())) {
            throw new IOException("BFG diagnostics directory is not safely writable: " + directory);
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
        return result.length() > 600 ? result.substring(0, 600) : result;
    }

    private static String toHex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) value.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        return value.toString();
    }
}
