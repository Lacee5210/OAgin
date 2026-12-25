package com.oagin.quake4;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

/**
 * Quarantines a previously failed openQ4 display-recovery journal without touching
 * saved user settings, retail game data, or the installed engine Core.
 *
 * The upstream recovery journal is intentionally retained after a failed display
 * transaction. If the previous engine log proves that the same display recovery
 * failed after the latest engine startup, openQ4's documented recovery is to remove
 * this one journal and start from the last saved settings. OAgin moves it to a
 * timestamped diagnostic backup instead of deleting it.
 */
final class Quake4SettingsRecovery {
    private static final int MAX_LOG_TAIL_BYTES = 512 * 1024;
    private static final String DISPLAY_FAILURE = "FATAL: Settings display recovery failed:";
    private static final String STARTUP_FAILURE = "FATAL: Settings startup recovery failed:";

    private Quake4SettingsRecovery() { }

    static File archivePreviousFailedDisplayRecovery(File userDirectory) throws IOException {
        return archivePreviousFailedDisplayRecovery(userDirectory, System.currentTimeMillis());
    }

    static File archivePreviousFailedDisplayRecovery(File userDirectory, long timestampMillis)
            throws IOException {
        if (userDirectory == null || Files.isSymbolicLink(userDirectory.toPath())) {
            throw new IOException("Quake 4 user-data directory is unavailable or unsafe.");
        }
        File userRoot = userDirectory.getCanonicalFile();
        if (!userRoot.isDirectory() || !"user-data".equals(userRoot.getName())) {
            throw new IOException("Quake 4 recovery root is not the selected private user-data directory.");
        }

        File base = existingChild(userRoot, "baseoq4", true);
        if (base == null) return null;
        File logs = existingChild(base, "logs", true);
        if (logs == null) return null;
        File engineLog = existingChild(logs, "openq4.log", false);
        File recovery = existingChild(base, "ui-settings-recovery.dat", false);
        if (engineLog == null || recovery == null) return null;

        String tail = readTail(engineLog);
        if (!hasFailedLatestDisplayRecovery(tail)) return null;

        long timestamp = Math.max(0L, timestampMillis);
        for (int attempt = 0; attempt < 1000; attempt++) {
            String suffix = attempt == 0 ? "" : "-" + attempt;
            File backup = new File(logs,
                    "ui-settings-recovery.failed-" + timestamp + suffix + ".dat");
            if (Files.isSymbolicLink(backup.toPath())) {
                throw new IOException("Refusing a symbolic link as the Quake 4 recovery backup.");
            }
            if (backup.exists()) continue;
            try {
                try {
                    Files.move(recovery.toPath(), backup.toPath(), StandardCopyOption.ATOMIC_MOVE);
                } catch (AtomicMoveNotSupportedException unsupported) {
                    Files.move(recovery.toPath(), backup.toPath());
                }
                return backup.getCanonicalFile();
            } catch (FileAlreadyExistsException collision) {
                // A concurrent retry used this timestamp; select a fresh suffix.
            }
        }
        throw new IOException("Could not allocate a unique Quake 4 display-recovery backup name.");
    }

    private static File existingChild(File parent, String name, boolean directory) throws IOException {
        File raw = new File(parent, name);
        if (Files.isSymbolicLink(raw.toPath())) {
            throw new IOException("Quake 4 recovery path contains a symbolic link: " + name);
        }
        if (!raw.exists()) return null;
        File canonical = raw.getCanonicalFile();
        String prefix = parent.getCanonicalPath() + File.separator;
        if (!canonical.getPath().startsWith(prefix)
                || (directory ? !canonical.isDirectory() : !canonical.isFile())) {
            throw new IOException("Quake 4 recovery path is not a regular in-profile entry: " + name);
        }
        return canonical;
    }

    private static String readTail(File log) throws IOException {
        long length = log.length();
        int count = (int) Math.min(length, MAX_LOG_TAIL_BYTES);
        byte[] bytes = new byte[count];
        try (RandomAccessFile input = new RandomAccessFile(log, "r")) {
            input.seek(length - count);
            input.readFully(bytes);
        }
        return new String(bytes, StandardCharsets.UTF_8);
    }

    private static boolean hasFailedLatestDisplayRecovery(String log) {
        int failure = Math.max(log.lastIndexOf(DISPLAY_FAILURE), log.lastIndexOf(STARTUP_FAILURE));
        if (failure < 0) return false;

        // A later renderer start means this is an old failure followed by a newer
        // engine session; never quarantine a journal based only on stale log text.
        int latestStart = Math.max(
                log.lastIndexOf("execing default.cfg"),
                Math.max(log.lastIndexOf("----- R_InitOpenGL -----"),
                        log.lastIndexOf("renderer startup phase: R_InitOpenGL")));
        return failure > latestStart;
    }
}
