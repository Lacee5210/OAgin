package com.oagin.app.storage;

import android.content.ContentResolver;
import android.content.Context;
import android.net.Uri;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

/**
 * Copies user-selected SAF documents into a private, real filesystem directory for native engines.
 * It preserves relative paths, enforces byte limits, writes atomically, and never extracts archives.
 */
public final class FileStager {
    public static final long DEFAULT_MAX_FILE_BYTES = 4L * 1024L * 1024L * 1024L;
    public static final long DEFAULT_MAX_TOTAL_BYTES = 8L * 1024L * 1024L * 1024L;
    private static final int BUFFER_SIZE = 128 * 1024;
    private static final int MAX_STAGED_FILES = 50000;
    private static final int MAX_RELATIVE_PATH_CHARS = 1024;
    private static final int MAX_PATH_SEGMENTS = 32;
    private static final String STAGING_RELATIVE_PATH = "oagin/runtime-staging";

    public interface ProgressListener {
        void onProgress(String relativePath, long bytesCopied, long totalBytesCopied);
    }

    public static final class StagedFile {
        public final Uri sourceUri;
        public final String relativePath;
        public final File file;
        public final long sizeBytes;
        public final String sha256;

        StagedFile(Uri sourceUri, String relativePath, File file, long sizeBytes, String sha256) {
            this.sourceUri = sourceUri;
            this.relativePath = relativePath;
            this.file = file;
            this.sizeBytes = sizeBytes;
            this.sha256 = sha256;
        }
    }

    public static final class StageResult {
        public final File root;
        public final List<StagedFile> files;
        public final long totalBytes;

        StageResult(File root, List<StagedFile> files, long totalBytes) {
            this.root = root;
            this.files = Collections.unmodifiableList(new ArrayList<>(files));
            this.totalBytes = totalBytes;
        }
    }

    private FileStager() { }

    public static File createSessionDirectory(Context context, String engineId, String gameId) throws IOException {
        return createSessionDirectoryUnder(context.getCacheDir(), engineId, gameId);
    }

    /** Persistent staging is used for engines that write savegames/configuration beside game_path. */
    public static File createPersistentSessionDirectory(Context context, String engineId, String gameId) throws IOException {
        return createSessionDirectoryUnder(context.getFilesDir(), engineId, gameId);
    }

    /** Reuses a profile-specific private directory so the engine's saves/configs survive app restarts. */
    public static File getOrCreatePersistentSessionDirectory(Context context, String engineId,
                                                              String gameId, String profileId) throws IOException {
        File base = new File(new File(context.getFilesDir(), STAGING_RELATIVE_PATH),
                safeSegment(engineId == null ? "engine" : engineId) + "_" +
                        safeSegment(gameId == null ? "game" : gameId));
        if (!base.exists() && !base.mkdirs()) throw new IOException("Could not create persistent runtime directory.");
        String key = safeSegment(profileId == null ? "default" : profileId);
        File session = new File(base, key);
        if (!session.exists() && !session.mkdirs()) throw new IOException("Could not create persistent profile runtime directory.");
        validateSessionRoot(context, session);
        return session;
    }

    /** Removes only a known staging subdirectory; user_files and engine resources are left untouched. */
    public static void clearStagingSubdirectory(Context context, File sessionRoot, String relativePath) throws IOException {
        validateSessionRoot(context, sessionRoot);
        String safeRelative = sanitizeRelativePath(relativePath);
        File root = sessionRoot.getCanonicalFile();
        File target = new File(root, safeRelative).getCanonicalFile();
        if (target.equals(root) || !target.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("Unsafe staging cleanup path rejected.");
        }
        if (target.exists()) deleteRecursively(target);
    }

    private static File createSessionDirectoryUnder(File baseDirectory, String engineId, String gameId) throws IOException {
        File base = new File(baseDirectory, STAGING_RELATIVE_PATH);
        if (!base.exists() && !base.mkdirs()) throw new IOException("Could not create runtime staging directory.");
        String safeEngine = safeSegment(engineId == null ? "engine" : engineId);
        String safeGame = safeSegment(gameId == null ? "game" : gameId);
        File session = new File(base, safeEngine + "_" + safeGame + "_" + UUID.randomUUID());
        if (!session.mkdirs()) throw new IOException("Could not create private staging session.");
        return session;
    }

    public static StageResult stageEntries(Context context, List<StorageRepository.FileEntry> entries,
                                           File sessionRoot, long maxFileBytes, long maxTotalBytes,
                                           ProgressListener listener) throws IOException {
        if (entries == null) throw new IOException("No source entries were provided.");
        if (maxFileBytes <= 0 || maxTotalBytes <= 0) throw new IOException("Staging limits must be positive.");
        if (entries.size() > MAX_STAGED_FILES) throw new IOException("The selected file count exceeds OAgin's staging limit.");
        validateSessionRoot(context, sessionRoot);
        OAginLogger.info("FILE_STAGING_START", "entries=" + entries.size()
                + " target=" + sessionRoot.getName());
        ContentResolver resolver = context.getContentResolver();
        List<StagedFile> staged = new ArrayList<>();
        long total = 0;
        try {
            for (StorageRepository.FileEntry entry : entries) {
                if (entry == null || entry.directory) continue;
                if (entry.uri == null) throw new IOException("A selected document has no URI.");
                String relative = sanitizeRelativePath(entry.relativePath == null ? entry.name : entry.relativePath);
                StagedFile stagedFile = copyDocument(resolver, entry.uri, sessionRoot, relative, maxFileBytes,
                        maxTotalBytes - total, total, listener);
                total += stagedFile.sizeBytes;
                if (total > maxTotalBytes) throw new IOException("Staging size limit exceeded.");
                staged.add(stagedFile);
            }
            OAginLogger.info("FILE_STAGING_COMPLETE", "files=" + staged.size() + " bytes=" + total
                    + " target=" + sessionRoot.getName());
            return new StageResult(sessionRoot, staged, total);
        } catch (IOException | RuntimeException failure) {
            OAginLogger.error("FILE_STAGING_FAILED", "target=" + sessionRoot.getName(), failure);
            // Roll back only files written by this transaction. A persistent GZDoom profile may
            // already contain user_files/ saves and engine resources that must survive a failed import.
            for (StagedFile item : staged) {
                try {
                    if (item.file.exists() && !item.file.delete()) throw new IOException("Could not roll back " + item.relativePath);
                    pruneEmptyParents(item.file.getParentFile(), sessionRoot);
                } catch (IOException cleanupFailure) { failure.addSuppressed(cleanupFailure); }
            }
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not stage the selected game data.", failure);
        }
    }

    public static StagedFile stageSingle(Context context, Uri uri, String fileName, File sessionRoot,
                                         long maxFileBytes, long maxTotalBytes) throws IOException {
        validateSessionRoot(context, sessionRoot);
        String relative = sanitizeRelativePath(fileName);
        return copyDocument(context.getContentResolver(), uri, sessionRoot, relative,
                maxFileBytes, maxTotalBytes, 0, null);
    }

    public static void deleteSession(Context context, File sessionRoot) throws IOException {
        validateSessionRoot(context, sessionRoot);
        deleteRecursively(sessionRoot);
    }

    private static StagedFile copyDocument(ContentResolver resolver, Uri uri, File root, String relative,
                                           long maxFileBytes, long remainingTotal, long alreadyCopied,
                                           ProgressListener listener) throws IOException {
        if (maxFileBytes <= 0 || remainingTotal <= 0) throw new IOException("No staging capacity remains.");
        File rootCanonical = root.getCanonicalFile();
        File destination = new File(rootCanonical, relative);
        String rootPath = rootCanonical.getPath() + File.separator;
        String destinationPath = destination.getCanonicalPath();
        if (!destinationPath.startsWith(rootPath)) throw new IOException("Unsafe document path rejected.");

        File parent = destination.getParentFile();
        if (parent == null || (!parent.exists() && !parent.mkdirs())) throw new IOException("Could not create staging subdirectory.");
        String canonicalParent = parent.getCanonicalPath();
        if (!canonicalParent.equals(rootCanonical.getPath()) && !canonicalParent.startsWith(rootPath)) {
            throw new IOException("Staging path escaped its private directory.");
        }
        if (destination.isDirectory()) throw new IOException("A file path conflicts with an existing directory.");
        if (destination.exists()) throw new IOException("Duplicate staged path rejected: " + relative + ".");

        MessageDigest digest = sha256();
        InputStream rawInput = resolver.openInputStream(uri);
        if (rawInput == null) throw new IOException("Android could not open a selected document.");
        File temporary = new File(parent, destination.getName() + ".part-" + UUID.randomUUID());
        long copied = 0;
        try (InputStream input = new BufferedInputStream(rawInput);
             BufferedOutputStream output = new BufferedOutputStream(new FileOutputStream(temporary))) {
            byte[] buffer = new byte[BUFFER_SIZE];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                copied += count;
                if (copied > maxFileBytes || copied > remainingTotal) {
                    throw new IOException("File staging limit exceeded for " + relative + ".");
                }
                output.write(buffer, 0, count);
                digest.update(buffer, 0, count);
                if (listener != null) listener.onProgress(relative, copied, alreadyCopied + copied);
            }
            output.flush();
        } catch (IOException | RuntimeException e) {
            if (temporary.exists()) temporary.delete();
            if (e instanceof IOException) throw (IOException) e;
            throw new IOException("Could not stage " + relative + ".", e);
        }

        if (copied == 0) {
            temporary.delete();
            throw new IOException("Empty files cannot be staged: " + relative + ".");
        }

        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IOException("Could not finalize staged file " + relative + ".");
        }
        return new StagedFile(uri, relative, destination, copied, toHex(digest.digest()));
    }

    private static void validateSessionRoot(Context context, File root) throws IOException {
        if (root == null) throw new IOException("Staging directory is missing.");
        File cacheAllowed = new File(context.getCacheDir(), STAGING_RELATIVE_PATH).getCanonicalFile();
        File filesAllowed = new File(context.getFilesDir(), STAGING_RELATIVE_PATH).getCanonicalFile();
        File candidate = root.getCanonicalFile();
        String cachePrefix = cacheAllowed.getPath() + File.separator;
        String filesPrefix = filesAllowed.getPath() + File.separator;
        boolean insideCache = candidate.getPath().startsWith(cachePrefix);
        boolean insidePersistentFiles = candidate.getPath().startsWith(filesPrefix);
        if ((!insideCache && !insidePersistentFiles) || !candidate.isDirectory()) {
            throw new IOException("Staging session is outside OAgin's private runtime directories.");
        }
    }

    static String sanitizeRelativePath(String raw) throws IOException {
        if (raw == null || raw.trim().isEmpty()) throw new IOException("A selected file has no name.");
        if (raw.length() > MAX_RELATIVE_PATH_CHARS) throw new IOException("The selected relative path is too long.");
        String normalized = raw.replace('\\', '/');
        if (normalized.endsWith("/")) throw new IOException("A file path cannot end with a directory separator.");
        if (normalized.startsWith("/") || normalized.startsWith("~") || normalized.indexOf('\0') >= 0) {
            throw new IOException("Absolute or invalid paths are not allowed.");
        }
        String[] parts = normalized.split("/");
        if (parts.length > MAX_PATH_SEGMENTS) throw new IOException("The selected path has too many directory levels.");
        List<String> safe = new ArrayList<>();
        for (String part : parts) {
            if (part.isEmpty()) continue;
            if (".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) {
                throw new IOException("Unsafe path component rejected.");
            }
            safe.add(safeSegment(part));
        }
        if (safe.isEmpty()) throw new IOException("A selected file has no usable name.");
        StringBuilder result = new StringBuilder();
        for (String part : safe) {
            if (result.length() > 0) result.append(File.separator);
            result.append(part);
        }
        return result.toString();
    }

    private static String safeSegment(String value) {
        String clean = value.replaceAll("[^A-Za-z0-9._ -]", "_").trim();
        while (clean.startsWith(".")) clean = clean.substring(1);
        if (clean.isEmpty()) clean = "file";
        if (clean.length() > 120) clean = clean.substring(0, 120);
        return clean.toLowerCase(Locale.ROOT).equals("..") ? "file" : clean;
    }

    private static MessageDigest sha256() throws IOException {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return result.toString();
    }

    private static void pruneEmptyParents(File directory, File root) throws IOException {
        File canonicalRoot = root.getCanonicalFile();
        File current = directory;
        while (current != null && !current.getCanonicalFile().equals(canonicalRoot)
                && current.getCanonicalPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            String[] children = current.list();
            if (children != null && children.length > 0) break;
            if (current.exists() && !current.delete()) throw new IOException("Could not remove empty staging directory.");
            current = current.getParentFile();
        }
    }

    private static void deleteRecursively(File file) throws IOException {
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) for (File child : children) deleteRecursively(child);
        }
        if (file.exists() && !file.delete()) throw new IOException("Could not clean staged file: " + file.getName());
    }
}
