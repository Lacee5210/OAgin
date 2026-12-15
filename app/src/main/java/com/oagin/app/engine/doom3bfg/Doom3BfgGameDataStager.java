package com.oagin.app.engine.doom3bfg;

import android.content.Context;

import com.oagin.app.storage.FileStager;
import com.oagin.app.storage.StorageRepository;

import java.io.File;
import java.io.IOException;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Transactionally imports the complete user-owned BFG base/ tree.
 *
 * The current good import is kept until the new tree has been copied and every
 * .resources container has passed the bounded format validator.
 */
public final class Doom3BfgGameDataStager {
    public static final class ImportResult {
        public final File gameDataDirectory;
        public final int fileCount;
        public final long totalBytes;

        private ImportResult(File root, int count, long bytes) {
            gameDataDirectory = root;
            fileCount = count;
            totalBytes = bytes;
        }
    }

    public static final String INCOMING_DIRECTORY = "game-incoming";
    private static final String NEXT_DIRECTORY = "game-incoming-next";
    private static final String BACKUP_DIRECTORY = "game-incoming-previous";
    private static final String REQUIRED_PRIMARY = "base/_common.resources";
    private static final long MAX_BFG_FILE_BYTES = 8L * 1024L * 1024L * 1024L;
    private static final long MAX_BFG_TOTAL_BYTES = 16L * 1024L * 1024L * 1024L;

    private Doom3BfgGameDataStager() { }

    public static ImportResult importBase(Context context, File sessionRoot,
                                                     List<StorageRepository.FileEntry> entries)
            throws IOException {
        if (context == null || sessionRoot == null || entries == null || entries.isEmpty()) {
            throw new IOException("No DOOM 3 BFG base data was selected.");
        }
        validateInputEntries(entries);
        File session = sessionRoot.getCanonicalFile();
        recoverInterruptedImport(context, session);
        FileStager.clearStagingSubdirectory(context, session, NEXT_DIRECTORY);

        boolean oldMoved = false;
        boolean newPromoted = false;
        try {
            FileStager.StageResult result = FileStager.stageEntries(
                    context, entries, session, MAX_BFG_FILE_BYTES, MAX_BFG_TOTAL_BYTES, null);
            File next = new File(session, NEXT_DIRECTORY).getCanonicalFile();
            File base = new File(next, "base").getCanonicalFile();
            requireInside(next, base, "BFG base import");
            int checkedFiles = Doom3BfgResourceInspector.validateBase(base);
            if (checkedFiles < 1) throw new IOException("The imported BFG base directory is empty.");

            File incoming = new File(session, INCOMING_DIRECTORY).getCanonicalFile();
            File backup = new File(session, BACKUP_DIRECTORY).getCanonicalFile();
            requireInside(session, incoming, "BFG active data");
            requireInside(session, backup, "BFG data backup");

            if (incoming.exists()) {
                if (!incoming.isDirectory() || !incoming.renameTo(backup)) {
                    throw new IOException("Could not preserve the previous BFG game-data import.");
                }
                oldMoved = true;
            }
            if (!next.renameTo(incoming)) {
                if (oldMoved && !backup.renameTo(incoming)) {
                    throw new IOException("Could not activate the new BFG data or restore the previous import.");
                }
                oldMoved = false;
                throw new IOException("Could not activate the validated BFG game-data import.");
            }
            newPromoted = true;

            // The new import is committed. A stale backup is safe to remove, but
            // cleanup failure must not invalidate the newly promoted data tree.
            try {
                FileStager.clearStagingSubdirectory(context, session, BACKUP_DIRECTORY);
            } catch (IOException ignored) { }
            return new ImportResult(incoming, result.files.size(), result.totalBytes);
        } catch (IOException | RuntimeException failure) {
            if (!newPromoted && oldMoved) {
                File incoming = new File(session, INCOMING_DIRECTORY);
                File backup = new File(session, BACKUP_DIRECTORY);
                if (!incoming.exists() && backup.exists() && !backup.renameTo(incoming)) {
                    failure.addSuppressed(new IOException("Could not restore the previous BFG game-data import."));
                }
            }
            try {
                FileStager.clearStagingSubdirectory(context, session, NEXT_DIRECTORY);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not import DOOM 3 BFG game data.", failure);
        }
    }

    /**
     * Recover a process death between the two directory renames. If the old
     * import was moved aside but the new one was not promoted, restore it.
     * If the new import is already active, the backup is stale and removable.
     */
    private static void recoverInterruptedImport(Context context, File session) throws IOException {
        File incomingRaw = new File(session, INCOMING_DIRECTORY);
        File backupRaw = new File(session, BACKUP_DIRECTORY);
        if (java.nio.file.Files.isSymbolicLink(incomingRaw.toPath())
                || java.nio.file.Files.isSymbolicLink(backupRaw.toPath())) {
            throw new IOException("Symbolic links are not allowed in BFG import transaction directories.");
        }
        File incoming = incomingRaw.getCanonicalFile();
        File backup = backupRaw.getCanonicalFile();
        requireInside(session, incoming, "BFG active data");
        requireInside(session, backup, "BFG data backup");
        if (!incoming.exists() && backup.exists()) {
            if (!backup.renameTo(incoming)) {
                throw new IOException("Could not recover the previous BFG game-data import after an interrupted transaction.");
            }
        } else if (incoming.exists() && backup.exists()) {
            // Promotion had completed before the previous process stopped.
            FileStager.clearStagingSubdirectory(context, session, BACKUP_DIRECTORY);
        }
    }

    private static void validateInputEntries(List<StorageRepository.FileEntry> entries) throws IOException {
        Set<String> paths = new HashSet<>();
        boolean hasPrimary = false;
        int regularFiles = 0;
        for (StorageRepository.FileEntry entry : entries) {
            if (entry == null || entry.directory) continue;
            if (entry.uri == null) throw new IOException("A BFG source document has no readable Android URI.");
            String path = entry.relativePath == null ? "" : entry.relativePath.replace('\\', '/');
            String prefix = NEXT_DIRECTORY + "/";
            if (!path.regionMatches(true, 0, prefix, 0, prefix.length())) {
                throw new IOException("A BFG import path is outside the private staging transaction.");
            }
            String relative = path.substring(prefix.length());
            if (!relative.regionMatches(true, 0, "base/", 0, 5)) {
                throw new IOException("Only the complete BFG base/ directory can be imported by this profile.");
            }
            if (relative.startsWith("/") || relative.indexOf('\\') >= 0 || relative.indexOf(':') >= 0) {
                throw new IOException("The BFG source contains an unsafe relative path.");
            }
            for (String segment : relative.split("/", -1)) {
                if (segment.isEmpty() || ".".equals(segment) || "..".equals(segment)) {
                    throw new IOException("The BFG source contains a traversal or empty path component.");
                }
            }
            String key = relative.toLowerCase(Locale.ROOT);
            if (!paths.add(key)) throw new IOException("Duplicate or case-colliding BFG file: " + relative);
            if (REQUIRED_PRIMARY.equalsIgnoreCase(relative)) hasPrimary = true;
            if (++regularFiles > 50000) throw new IOException("The BFG base directory contains too many files.");
        }
        if (!hasPrimary) throw new IOException("The selected installation is missing base/_common.resources.");
        if (regularFiles == 0) throw new IOException("No regular BFG base files were selected.");
    }

    private static void requireInside(File root, File child, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        if (!childPath.equals(rootPath) && !childPath.startsWith(rootPath + File.separator)) {
            throw new IOException(label + " escapes its private staging root.");
        }
    }
}
