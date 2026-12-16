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
            case ApplicationExitInfo.REASON_MEMORY_LIMITER: return "MEMORY_LIMITER";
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
