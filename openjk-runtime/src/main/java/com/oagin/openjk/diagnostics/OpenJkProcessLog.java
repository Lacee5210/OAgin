package com.oagin.openjk.diagnostics;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.PrintWriter;
import java.io.RandomAccessFile;
import java.io.StringWriter;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/**
 * Append-only diagnostics shared by the OAgin app process and the isolated OpenJK process.
 *
 * A separate lock file and FileChannel lock coordinate writers across Android processes.
 * The current log is capped and rotated once to avoid unbounded private-storage growth.
 */
public final class OpenJkProcessLog {
    public static final String FILE_NAME = "oagin-process.log";
    public static final long MAX_LOG_BYTES = 2L * 1024L * 1024L;
    private static final Object PROCESS_LOCK = new Object();
    private static final int MAX_MESSAGE_CHARS = 6000;
    private static final int MAX_STACKTRACE_CHARS = 16000;

    private OpenJkProcessLog() { }

    public static File inGameRoot(File gameRoot) {
        return gameRoot == null ? null : new File(gameRoot, FILE_NAME);
    }

    public static boolean write(File destination, String level, String stage, String message) {
        return write(destination, level, stage, message, null);
    }

    public static boolean write(File destination, String level, String stage,
                                String message, Throwable failure) {
        if (destination == null) return false;
        synchronized (PROCESS_LOCK) {
            File parent = destination.getAbsoluteFile().getParentFile();
            if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) return false;
            File lockPath = new File(parent, destination.getName() + ".lock");
            try (RandomAccessFile lockAccess = new RandomAccessFile(lockPath, "rw")) {
                FileChannel channel = lockAccess.getChannel();
                try (FileLock ignored = channel.lock()) {
                    if (!rotateIfNeeded(destination)) return false;
                    StringBuilder record = new StringBuilder(512);
                    record.append(timestamp())
                            .append(" [thread=").append(Thread.currentThread().getName()).append("] ")
                            .append(clean(level, 12)).append(' ')
                            .append(clean(stage, 96)).append(": ")
                            .append(clean(message, MAX_MESSAGE_CHARS))
                            .append('\n');
                    if (failure != null) {
                        record.append(stackTrace(failure)).append('\n');
                    }
                    try (FileOutputStream output = new FileOutputStream(destination, true)) {
                        output.write(record.toString().getBytes(StandardCharsets.UTF_8));
                        output.flush();
                        output.getFD().sync();
                    }
                    return true;
                }
            } catch (IOException | RuntimeException ignored) {
                return false;
            }
        }
    }

    /**
     * Reads the current and rotated files while holding the same in-process and
     * cross-process locks used by write(). This keeps rotation from splitting an export.
     */
    public static String readSnapshot(File current, File rotated, long maxBytesPerFile) throws IOException {
        if (current == null) throw new IOException("Current process-log path is unavailable.");
        if (maxBytesPerFile < 0) throw new IOException("Snapshot size limit must not be negative.");
        synchronized (PROCESS_LOCK) {
            File parent = current.getAbsoluteFile().getParentFile();
            if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) {
                throw new IOException("Could not create the process-log directory.");
            }
            File lockPath = new File(parent, current.getName() + ".lock");
            try (RandomAccessFile lockAccess = new RandomAccessFile(lockPath, "rw")) {
                FileChannel channel = lockAccess.getChannel();
                try (FileLock ignored = channel.lock()) {
                    StringBuilder snapshot = new StringBuilder();
                    appendSnapshotFile(snapshot, "Previous OAgin process log", rotated, maxBytesPerFile);
                    appendSnapshotFile(snapshot, "Current OAgin process log", current, maxBytesPerFile);
                    return snapshot.toString();
                }
            } catch (RuntimeException failure) {
                throw new IOException("Could not obtain a consistent OAgin process-log snapshot.", failure);
            }
        }
    }

    private static void appendSnapshotFile(StringBuilder snapshot, String label,
                                           File source, long maxBytes) throws IOException {
        snapshot.append("\\n\\n================ ").append(label).append(" ================\\n");
        if (source == null || !source.isFile()) {
            snapshot.append("[File not created by this run.]\\n");
            return;
        }
        try (RandomAccessFile input = new RandomAccessFile(source, "r")) {
            long length = input.length();
            long start = Math.max(0L, length - maxBytes);
            if (start > 0) {
                snapshot.append("[Earlier bytes omitted; showing the most recent ")
                        .append(maxBytes).append(" bytes.]\\n");
            }
            input.seek(start);
            byte[] buffer = new byte[8192];
            long remaining = length - start;
            while (remaining > 0) {
                int count = input.read(buffer, 0, (int) Math.min(buffer.length, remaining));
                if (count < 0) break;
                if (count == 0) continue;
                snapshot.append(new String(buffer, 0, count, StandardCharsets.UTF_8));
                remaining -= count;
            }
        }
    }

    private static boolean rotateIfNeeded(File destination) {
        if (!destination.isFile() || destination.length() < MAX_LOG_BYTES) return true;
        File previous = new File(destination.getParentFile(), destination.getName() + ".1");
        if (previous.exists() && !previous.delete()) return false;
        return destination.renameTo(previous);
    }

    private static String timestamp() {
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSZ", Locale.US);
        format.setTimeZone(TimeZone.getDefault());
        return format.format(new Date());
    }

    private static String clean(String value, int maxLength) {
        if (value == null) return "";
        String clean = value.replace('\r', ' ').replace('\n', ' ').replace('\0', ' ').trim();
        return clean.length() <= maxLength ? clean : clean.substring(0, maxLength) + "…";
    }

    private static String stackTrace(Throwable failure) {
        StringWriter buffer = new StringWriter();
        failure.printStackTrace(new PrintWriter(buffer));
        String value = buffer.toString();
        if (value.length() > MAX_STACKTRACE_CHARS) {
            value = value.substring(0, MAX_STACKTRACE_CHARS) + "\n... stack trace truncated ...";
        }
        return value;
    }
}
