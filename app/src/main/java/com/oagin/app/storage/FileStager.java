package com.oagin.app.storage;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import org.json.JSONArray;
import org.json.JSONObject;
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
    private static final String LAUNCH_CACHE_NAME = ".oagin-launch-stage-cache-v1.json";
    private static final int MAX_LAUNCH_CACHE_BYTES = 16 * 1024 * 1024;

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


    /**
     * Reuses immutable game-data staging for a persistent engine/game/profile session.
     *
     * The cache key contains the source URI, relative destination, source size and source
     * last-modified timestamp for every staged document. Sources whose provider does not
     * expose a trustworthy timestamp deliberately bypass the cache and are copied again.
     * Each cache hit also verifies that every private staged file still exists and has the
     * expected size. Engine-specific final validation still runs after this method returns.
     *
     * Only the explicitly listed top-level staging directories are managed. Savegames,
     * configuration, user_files and engine-owned data outside those directories are kept.
     */
    public static StageResult stageEntriesCached(Context context, List<StorageRepository.FileEntry> entries,
                                                  File sessionRoot, long maxFileBytes, long maxTotalBytes,
                                                  ProgressListener listener,
                                                  String... managedSubdirectories) throws IOException {
        if (entries == null) throw new IOException("No source entries were provided.");
        if (maxFileBytes <= 0L || maxTotalBytes <= 0L) {
            throw new IOException("Staging limits must be positive.");
        }
        validateSessionRoot(context, sessionRoot);
        File cacheFile = new File(sessionRoot, LAUNCH_CACHE_NAME);
        LaunchCacheRequest request = buildLaunchCacheRequest(context, entries);

        if (request != null) {
            StageResult cached = readLaunchStageCache(sessionRoot, cacheFile, request);
            boolean withinLimits = cached != null && cached.totalBytes <= maxTotalBytes;
            if (withinLimits) {
                for (StagedFile file : cached.files) {
                    if (file.sizeBytes > maxFileBytes) {
                        withinLimits = false;
                        break;
                    }
                }
            }
            if (withinLimits) {
                OAginLogger.info("FILE_STAGING_CACHE_HIT",
                        "files=" + cached.files.size() + " bytes=" + cached.totalBytes
                                + " session=" + sessionRoot.getName());
                return cached;
            }
        } else {
            OAginLogger.info("FILE_STAGING_CACHE_BYPASS",
                    "reason=source_size_or_last_modified_unavailable session=" + sessionRoot.getName());
        }

        if (cacheFile.exists() && !cacheFile.delete()) {
            OAginLogger.warn("FILE_STAGING_CACHE_INVALIDATE_FAILED",
                    "Could not remove stale launch cache for " + sessionRoot.getName());
        }

        if (managedSubdirectories != null) {
            for (String directory : managedSubdirectories) {
                if (directory == null || directory.trim().isEmpty()) continue;
                String safe = sanitizeRelativePath(directory);
                if (safe.indexOf('/') >= 0 || safe.indexOf(File.separatorChar) >= 0) {
                    throw new IOException("Only top-level staging directories may be managed by the launch cache.");
                }
                clearStagingSubdirectory(context, sessionRoot, safe);
            }
        }

        OAginLogger.info("FILE_STAGING_CACHE_MISS",
                "files=" + (request == null ? entries.size() : request.sources.length())
                        + " session=" + sessionRoot.getName());
        StageResult staged = stageEntries(context, entries, sessionRoot, maxFileBytes, maxTotalBytes, listener);
        if (request != null) {
            try {
                writeLaunchStageCache(cacheFile, request, staged);
                OAginLogger.info("FILE_STAGING_CACHE_SAVED",
                        "files=" + staged.files.size() + " bytes=" + staged.totalBytes
                                + " session=" + sessionRoot.getName());
            } catch (Exception cacheFailure) {
                OAginLogger.warn("FILE_STAGING_CACHE_SAVE_FAILED",
                        "session=" + sessionRoot.getName() + " reason=" + safeCacheError(cacheFailure));
            }
        }
        return staged;
    }

    private static final class LaunchCacheRequest {
        final JSONArray sources;
        final String fingerprint;

        LaunchCacheRequest(JSONArray sources, String fingerprint) {
            this.sources = sources;
            this.fingerprint = fingerprint;
        }
    }

    private static LaunchCacheRequest buildLaunchCacheRequest(Context context,
                                                               List<StorageRepository.FileEntry> entries) {
        if (entries == null || entries.isEmpty() || entries.size() > MAX_STAGED_FILES) return null;
        JSONArray sources = new JSONArray();
        try {
            for (StorageRepository.FileEntry entry : entries) {
                if (entry == null || entry.directory) continue;
                if (entry.uri == null) return null;
                String relative = sanitizeRelativePath(
                        entry.relativePath == null ? entry.name : entry.relativePath);
                JSONObject source = sourceFingerprint(context, entry, relative);
                if (source == null) return null;
                sources.put(source);
            }
            if (sources.length() == 0) return null;
            return new LaunchCacheRequest(sources, sha256Hex(sources.toString()));
        } catch (Exception unsafeOrUnavailableSource) {
            return null;
        }
    }

    /**
     * Returns null unless the source has stable, queryable size and modification metadata.
     * Never assumes a content URI is immutable merely because its URI string did not change.
     */
    private static JSONObject sourceFingerprint(Context context, StorageRepository.FileEntry entry,
                                                String relativePath) {
        if (entry == null || entry.uri == null) return null;
        Uri uri = entry.uri;
        long size = -1L;
        long modified = -1L;
        String scheme = uri.getScheme();
        try {
            if ("file".equalsIgnoreCase(scheme)) {
                String path = uri.getPath();
                if (path == null || path.isEmpty()) return null;
                File source = new File(path);
                if (Files.isSymbolicLink(source.toPath()) || !source.isFile() || !source.canRead()) return null;
                size = source.length();
                modified = source.lastModified();
            } else if ("content".equalsIgnoreCase(scheme)) {
                String[] projection = {
                        OpenableColumns.DISPLAY_NAME,
                        OpenableColumns.SIZE,
                        DocumentsContract.Document.COLUMN_LAST_MODIFIED
                };
                try (Cursor cursor = context.getContentResolver().query(uri, projection, null, null, null)) {
                    if (cursor == null || !cursor.moveToFirst()) return null;
                    int sizeColumn = cursor.getColumnIndex(OpenableColumns.SIZE);
                    int modifiedColumn = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_LAST_MODIFIED);
                    if (sizeColumn < 0 || modifiedColumn < 0
                            || cursor.isNull(sizeColumn) || cursor.isNull(modifiedColumn)) return null;
                    size = cursor.getLong(sizeColumn);
                    modified = cursor.getLong(modifiedColumn);
                }
            } else {
                return null;
            }
            if (size <= 0L || modified <= 0L) return null;
            JSONObject value = new JSONObject();
            value.put("sourceUri", uri.toString());
            value.put("relativePath", relativePath);
            value.put("name", entry.name == null ? "" : entry.name);
            value.put("size", size);
            value.put("lastModified", modified);
            return value;
        } catch (Exception unavailableMetadata) {
            return null;
        }
    }

    private static StageResult readLaunchStageCache(File sessionRoot, File cacheFile,
                                                    LaunchCacheRequest request) {
        if (sessionRoot == null || cacheFile == null || request == null
                || !cacheFile.isFile() || cacheFile.length() <= 0L
                || cacheFile.length() > MAX_LAUNCH_CACHE_BYTES) return null;
        try {
            byte[] bytes;
            try (FileInputStream input = new FileInputStream(cacheFile);
                 ByteArrayOutputStream output = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[8192];
                int count;
                int total = 0;
                while ((count = input.read(buffer)) != -1) {
                    total += count;
                    if (total > MAX_LAUNCH_CACHE_BYTES) return null;
                    output.write(buffer, 0, count);
                }
                bytes = output.toByteArray();
            }
            JSONObject root = new JSONObject(new String(bytes, StandardCharsets.UTF_8));
            if (root.optInt("schemaVersion", 0) != 1
                    || !request.fingerprint.equals(root.optString("fingerprint", ""))) return null;

            JSONArray expectedSources = request.sources;
            JSONArray cachedFiles = root.optJSONArray("files");
            if (cachedFiles == null || cachedFiles.length() != expectedSources.length()) return null;

            File canonicalRoot = sessionRoot.getCanonicalFile();
            String rootPrefix = canonicalRoot.getPath() + File.separator;
            List<StagedFile> staged = new ArrayList<>();
            long totalBytes = 0L;
            for (int i = 0; i < cachedFiles.length(); i++) {
                JSONObject cached = cachedFiles.optJSONObject(i);
                JSONObject source = expectedSources.optJSONObject(i);
                if (cached == null || source == null) return null;
                String relative = source.optString("relativePath", "");
                if (relative.isEmpty()
                        || !relative.equals(cached.optString("relativePath", ""))) return null;

                File requested = new File(canonicalRoot, relative);
                if (hasSymbolicLinkComponent(canonicalRoot, relative)) return null;
                File destination = requested.getCanonicalFile();
                if (!destination.getPath().startsWith(rootPrefix)
                        || !destination.isFile() || !destination.canRead()) return null;

                long expectedSize = source.optLong("size", -1L);
                long stagedSize = cached.optLong("stagedSize", -1L);
                if (expectedSize <= 0L || stagedSize != expectedSize
                        || destination.length() != stagedSize) return null;

                String sourceUri = source.optString("sourceUri", "");
                String sha256 = cached.optString("sha256", "");
                if (sourceUri.isEmpty() || sha256.length() != 64) return null;
                staged.add(new StagedFile(Uri.parse(sourceUri), relative, destination,
                        stagedSize, sha256));
                totalBytes += stagedSize;
            }
            return staged.isEmpty() ? null : new StageResult(sessionRoot, staged, totalBytes);
        } catch (Exception corruptCache) {
            return null;
        }
    }

    private static void writeLaunchStageCache(File cacheFile, LaunchCacheRequest request,
                                              StageResult staged) throws IOException {
        if (cacheFile == null || request == null || staged == null
                || staged.files.size() != request.sources.length()) {
            throw new IOException("Launch cache does not match the staged file inventory.");
        }
        try {
            JSONObject root = new JSONObject();
            root.put("schemaVersion", 1);
            root.put("fingerprint", request.fingerprint);
            root.put("createdAt", System.currentTimeMillis());
            JSONArray files = new JSONArray();
            for (StagedFile item : staged.files) {
                JSONObject file = new JSONObject();
                file.put("relativePath", item.relativePath);
                file.put("stagedSize", item.sizeBytes);
                file.put("sha256", item.sha256);
                files.put(file);
            }
            root.put("files", files);
            byte[] bytes = root.toString().getBytes(StandardCharsets.UTF_8);
            if (bytes.length > MAX_LAUNCH_CACHE_BYTES) {
                throw new IOException("Launch cache metadata exceeds its size limit.");
            }
            File temporary = new File(cacheFile.getParentFile(), cacheFile.getName() + ".tmp");
            try (FileOutputStream output = new FileOutputStream(temporary, false)) {
                output.write(bytes);
                output.flush();
                output.getFD().sync();
            }
            if (cacheFile.exists() && !cacheFile.delete()) {
                temporary.delete();
                throw new IOException("Could not replace the previous launch cache.");
            }
            if (!temporary.renameTo(cacheFile)) {
                temporary.delete();
                throw new IOException("Could not atomically finalize the launch cache.");
            }
        } catch (org.json.JSONException invalidMetadata) {
            throw new IOException("Could not encode launch-cache metadata.", invalidMetadata);
        }
    }

    private static boolean hasSymbolicLinkComponent(File root, String relativePath) {
        if (root == null || relativePath == null || relativePath.isEmpty()) return true;
        File current = root;
        for (String part : relativePath.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) return true;
            current = new File(current, part);
            if (Files.isSymbolicLink(current.toPath())) return true;
        }
        return false;
    }

    private static String sha256Hex(String value) throws IOException {
        MessageDigest digest = sha256();
        byte[] bytes = digest.digest(value.getBytes(StandardCharsets.UTF_8));
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) result.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        return result.toString();
    }

    private static String safeCacheError(Exception failure) {
        if (failure == null || failure.getMessage() == null) return "cache metadata operation failed";
        String message = failure.getMessage().replaceAll("[\\r\\n\\t]", " ").trim();
        return message.length() > 160 ? message.substring(0, 160) : message;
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
