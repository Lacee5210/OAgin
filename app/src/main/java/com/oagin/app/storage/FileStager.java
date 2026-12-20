package com.oagin.app.storage;

import android.content.ContentResolver;
import android.content.Context;
import android.net.Uri;
import android.database.Cursor;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Locale;
import java.util.Set;
import java.util.LinkedHashSet;
import java.nio.file.StandardCopyOption;
import java.nio.file.Files;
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
        if (isLaunchCacheManaged(root, safeRelative)) {
            OAginLogger.info("ENGINE_LAUNCH_CACHE_PRESERVE", "profile=" + root.getName() + " path=" + safeRelative);
            return;
        }
        File target = new File(root, safeRelative).getCanonicalFile();
        if (target.equals(root) || !target.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("Unsafe staging cleanup path rejected.");
        }
        if (target.exists()) deleteRecursively(target);
    }

    private static boolean isLaunchCacheManaged(File sessionRoot, String relativePath) {
        JSONObject manifest = readLaunchCacheManifest(new File(sessionRoot, LAUNCH_CACHE_NAME));
        if (manifest == null) return false;
        JSONArray entries = manifest.optJSONArray("entries");
        if (entries == null) return false;
        for (int i = 0; i < entries.length(); i++) {
            JSONObject item = entries.optJSONObject(i);
            if (item == null) continue;
            try {
                if (topLevelSegment(item.optString("relativePath", "")).equals(relativePath)) return true;
            } catch (IOException ignored) { }
        }
        return false;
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

    private static final String LAUNCH_CACHE_NAME = ".oagin-launch-cache.json";
    private static final int MAX_LAUNCH_CACHE_BYTES = 32 * 1024 * 1024;

    /** Immutable source metadata used to decide whether a profile's staged launch payload is reusable. */
    static final class CacheSource {
        final String relativePath;
        final String sourceUri;
        final long sourceSize;
        final long sourceLastModified;

        CacheSource(String relativePath, String sourceUri, long sourceSize, long sourceLastModified) {
            this.relativePath = relativePath;
            this.sourceUri = sourceUri;
            this.sourceSize = sourceSize;
            this.sourceLastModified = sourceLastModified;
        }
    }

    private static final class FileSwap {
        final File live;
        final File backup;
        boolean backupMoved;
        boolean replacementMoved;

        FileSwap(File live, File backup) {
            this.live = live;
            this.backup = backup;
        }
    }

    /**
     * Stages game data into a persistent profile directory and reuses it on later launches.
     *
     * The cache key includes source URIs, source size/last-modified metadata and the library
     * scan revision. A cache hit validates every staged target's canonical path, length and
     * modification time without re-reading multi-gigabyte game archives. On a miss, new files
     * are copied into a private transaction directory and only then swapped into place; the
     * previous payload is restored if any replacement fails.
     */
    public static StageResult stageEntriesCached(Context context, List<StorageRepository.FileEntry> entries,
                                                  File sessionRoot, long sourceRevision,
                                                  long maxFileBytes, long maxTotalBytes,
                                                  ProgressListener listener) throws IOException {
        if (context == null || entries == null) throw new IOException("Cached game-data staging request is incomplete.");
        validateSessionRoot(context, sessionRoot);
        if (entries.size() > MAX_STAGED_FILES) throw new IOException("The selected file count exceeds OAgin's staging limit.");

        File root = sessionRoot.getCanonicalFile();
        List<CacheSource> sources = describeCacheSources(context, entries);
        String sourceKey = buildSourceCacheKey(sources, sourceRevision);
        File cacheFile = new File(root, LAUNCH_CACHE_NAME);
        JSONObject previousManifest = readLaunchCacheManifest(cacheFile);

        StageResult cached = restoreCachedStage(root, cacheFile, previousManifest, sources, sourceKey);
        if (cached != null) {
            OAginLogger.info("ENGINE_LAUNCH_CACHE_HIT",
                    "profile=" + root.getName() + " files=" + cached.files.size()
                            + " bytes=" + cached.totalBytes + " revision=" + sourceRevision);
            return cached;
        }

        OAginLogger.info("ENGINE_LAUNCH_CACHE_MISS",
                "profile=" + root.getName() + " files=" + sources.size()
                        + " revision=" + sourceRevision);

        File transaction = new File(root, ".oagin-stage-build-" + UUID.randomUUID());
        File payload = new File(transaction, "payload");
        File previous = new File(transaction, "previous");
        if (!transaction.mkdirs() || !payload.mkdir() || !previous.mkdir()) {
            deleteRecursively(transaction);
            throw new IOException("Could not create the private launch-cache transaction directory.");
        }

        List<FileSwap> swaps = new ArrayList<>();
        boolean committed = false;
        try {
            StageResult staged = stageEntries(context, entries, payload,
                    maxFileBytes, maxTotalBytes, listener);
            Map<String, StagedFile> stagedByPath = new java.util.LinkedHashMap<>();
            for (StagedFile item : staged.files) stagedByPath.put(item.relativePath, item);

            Set<String> currentPaths = new LinkedHashSet<>();
            for (CacheSource source : sources) currentPaths.add(source.relativePath.toLowerCase(Locale.ROOT));

            // Replace only files owned by the launch cache. Unknown files written by the engine
            // (including saves, config and user data) in the same game directory are preserved.
            for (CacheSource source : sources) {
                activateCachedFile(root, payload, previous, source.relativePath, swaps);
            }

            // Remove stale files only when a previous, valid cache manifest explicitly owned them.
            // If that manifest is absent or corrupt, leave all non-current files untouched.
            removeObsoleteCachedFiles(root, previous, previousManifest, currentPaths, swaps);

            List<StagedFile> finalFiles = new ArrayList<>(sources.size());
            long totalBytes = 0;
            for (CacheSource source : sources) {
                StagedFile original = stagedByPath.get(source.relativePath);
                if (original == null) throw new IOException("A staged file is missing from the launch-cache transaction.");
                File target = new File(root, source.relativePath).getCanonicalFile();
                ensureSafeChild(root, target);
                if (!target.isFile() || Files.isSymbolicLink(target.toPath())) {
                    throw new IOException("A committed launch-cache target is missing or unsafe: " + source.relativePath);
                }
                finalFiles.add(new StagedFile(original.sourceUri, source.relativePath,
                        target, target.length(), original.sha256));
                totalBytes += target.length();
            }

            // Write the manifest last. Until it is committed, any exception restores every
            // replaced/removed cached file and leaves the previous cache index active.
            JSONObject manifest = createLaunchCacheManifest(sources, stagedByPath, root, sourceKey, sourceRevision);
            writeLaunchCacheManifest(cacheFile, manifest);
            committed = true;

            OAginLogger.info("ENGINE_LAUNCH_CACHE_POPULATED",
                    "profile=" + root.getName() + " files=" + finalFiles.size()
                            + " bytes=" + totalBytes + " revision=" + sourceRevision);
            return new StageResult(root, finalFiles, totalBytes);
        } catch (IOException | RuntimeException failure) {
            if (!committed) {
                IOException rollbackFailure = rollbackFileSwaps(root, swaps);
                if (rollbackFailure != null) failure.addSuppressed(rollbackFailure);
            }
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not commit the cached game-data payload.", failure);
        } finally {
            try {
                deleteRecursively(transaction);
            } catch (IOException cleanupFailure) {
                OAginLogger.warn("ENGINE_LAUNCH_CACHE_CLEANUP_FAILED", cleanupFailure.getMessage());
            }
        }
    }

    private static List<CacheSource> describeCacheSources(Context context,
                                                           List<StorageRepository.FileEntry> entries) throws IOException {
        List<CacheSource> result = new ArrayList<>();
        Set<String> uniquePaths = new LinkedHashSet<>();
        ContentResolver resolver = context.getContentResolver();
        for (StorageRepository.FileEntry entry : entries) {
            if (entry == null || entry.directory) continue;
            if (entry.uri == null) throw new IOException("A selected document has no URI.");
            String rawPath = entry.relativePath == null ? entry.name : entry.relativePath;
            String relative = sanitizeRelativePath(rawPath);
            String rootName = topLevelSegment(relative);
            String reservedRoot = rootName.toLowerCase(Locale.ROOT);
            if (reservedRoot.equals(LAUNCH_CACHE_NAME)
                    || reservedRoot.startsWith(".oagin-stage-build")
                    || reservedRoot.startsWith(".oagin-launch-cache")) {
                throw new IOException("A selected game file uses a reserved OAgin launch-cache path.");
            }
            if (!uniquePaths.add(relative.toLowerCase(Locale.ROOT))) {
                throw new IOException("Duplicate or case-colliding launch-data destination: " + relative);
            }
            String uriValue = entry.uri.toString();
            long size = -1L;
            long modified = -1L;

            if ("file".equalsIgnoreCase(entry.uri.getScheme())) {
                String path = entry.uri.getPath();
                if (path != null) {
                    File source = new File(path);
                    if (source.isFile()) {
                        size = source.length();
                        modified = source.lastModified();
                    }
                }
            } else {
                try (Cursor cursor = resolver.query(entry.uri,
                        new String[]{OpenableColumns.SIZE, DocumentsContract.Document.COLUMN_LAST_MODIFIED},
                        null, null, null)) {
                    if (cursor != null && cursor.moveToFirst()) {
                        int sizeIndex = cursor.getColumnIndex(OpenableColumns.SIZE);
                        int modifiedIndex = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_LAST_MODIFIED);
                        if (sizeIndex >= 0 && !cursor.isNull(sizeIndex)) size = cursor.getLong(sizeIndex);
                        if (modifiedIndex >= 0 && !cursor.isNull(modifiedIndex)) modified = cursor.getLong(modifiedIndex);
                    }
                } catch (Exception ignored) {
                    // Providers differ in the metadata columns they expose. The explicit library
                    // scan revision still invalidates the cache after a user-requested rescan.
                }
            }
            result.add(new CacheSource(relative, uriValue, size, modified));
        }
        if (result.isEmpty()) throw new IOException("No regular game-data files were selected for launch.");
        return result;
    }

    static String buildSourceCacheKey(List<CacheSource> sources, long sourceRevision) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(("revision=" + sourceRevision + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
            for (CacheSource source : sources) {
                String value = source.relativePath + "\0" + source.sourceUri + "\0"
                        + source.sourceSize + "\0" + source.sourceLastModified + "\n";
                digest.update(value.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            }
            return toHex(digest.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IOException("SHA-256 is unavailable for launch-cache indexing.", e);
        }
    }

    private static JSONObject readLaunchCacheManifest(File file) {
        if (!file.isFile() || Files.isSymbolicLink(file.toPath())
                || file.length() <= 0 || file.length() > MAX_LAUNCH_CACHE_BYTES) return null;
        try (FileInputStream input = new FileInputStream(file);
             java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            int total = 0;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > MAX_LAUNCH_CACHE_BYTES) return null;
                output.write(buffer, 0, count);
            }
            JSONObject manifest = new JSONObject(output.toString(java.nio.charset.StandardCharsets.UTF_8.name()));
            return manifest.optInt("schemaVersion", 0) == 1 ? manifest : null;
        } catch (Exception ignored) {
            return null;
        }
    }

    private static StageResult restoreCachedStage(File root, File manifestFile, JSONObject manifest,
                                                    List<CacheSource> sources, String sourceKey) throws IOException {
        if (manifest == null || !sourceKey.equals(manifest.optString("sourceKey", ""))) return null;
        JSONArray stored = manifest.optJSONArray("entries");
        if (stored == null || stored.length() != sources.size()) return null;

        List<StagedFile> files = new ArrayList<>(sources.size());
        long totalBytes = 0;
        for (int i = 0; i < sources.size(); i++) {
            CacheSource source = sources.get(i);
            JSONObject item = stored.optJSONObject(i);
            if (item == null
                    || !source.relativePath.equals(item.optString("relativePath", ""))
                    || !source.sourceUri.equals(item.optString("sourceUri", ""))
                    || source.sourceSize != item.optLong("sourceSize", -2L)
                    || source.sourceLastModified != item.optLong("sourceLastModified", -2L)) return null;

            File target = new File(root, source.relativePath).getCanonicalFile();
            ensureSafeChild(root, target);
            if (!target.isFile() || Files.isSymbolicLink(target.toPath())) return null;
            long expectedSize = item.optLong("targetSize", -1L);
            long expectedModified = item.optLong("targetLastModified", -1L);
            String sha256 = item.optString("sha256", "");
            if (expectedSize < 0 || target.length() != expectedSize
                    || expectedModified < 0 || target.lastModified() != expectedModified
                    || !sha256.matches("(?i)[0-9a-f]{64}")) return null;

            files.add(new StagedFile(Uri.parse(source.sourceUri), source.relativePath, target, target.length(), sha256));
            totalBytes += target.length();
        }
        return new StageResult(root, files, totalBytes);
    }

    private static JSONObject createLaunchCacheManifest(List<CacheSource> sources,
                                                         Map<String, StagedFile> stagedByPath,
                                                         File root, String sourceKey,
                                                         long sourceRevision) throws IOException {
        try {
            JSONObject manifest = new JSONObject();
            manifest.put("schemaVersion", 1);
            manifest.put("sourceKey", sourceKey);
            manifest.put("sourceRevision", sourceRevision);
            manifest.put("createdAt", System.currentTimeMillis());
            JSONArray entries = new JSONArray();
            for (CacheSource source : sources) {
                StagedFile staged = stagedByPath.get(source.relativePath);
                if (staged == null) throw new IOException("Staged launch-cache entry is missing: " + source.relativePath);
                File target = new File(root, source.relativePath).getCanonicalFile();
                ensureSafeChild(root, target);
                JSONObject item = new JSONObject();
                item.put("relativePath", source.relativePath);
                item.put("sourceUri", source.sourceUri);
                item.put("sourceSize", source.sourceSize);
                item.put("sourceLastModified", source.sourceLastModified);
                item.put("targetSize", target.length());
                item.put("targetLastModified", target.lastModified());
                item.put("sha256", staged.sha256);
                entries.put(item);
            }
            manifest.put("entries", entries);
            return manifest;
        } catch (org.json.JSONException e) {
            throw new IOException("Could not serialize the cached launch payload metadata.", e);
        }
    }

    private static void writeLaunchCacheManifest(File destination, JSONObject manifest) throws IOException {
        File temporary = new File(destination.getParentFile(), LAUNCH_CACHE_NAME + ".tmp-" + UUID.randomUUID());
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            byte[] bytes = manifest.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);
            if (bytes.length > MAX_LAUNCH_CACHE_BYTES) throw new IOException("Launch-cache manifest exceeds its size limit.");
            output.write(bytes);
            output.flush();
            output.getFD().sync();
        } catch (IOException | RuntimeException failure) {
            //noinspection ResultOfMethodCallIgnored
            temporary.delete();
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not write launch-cache metadata.", failure);
        }
        try {
            Files.move(temporary.toPath(), destination.toPath(),
                    StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } catch (java.nio.file.AtomicMoveNotSupportedException unsupported) {
            if (!temporary.renameTo(destination)) {
                temporary.delete();
                throw new IOException("Could not finalize launch-cache metadata.", unsupported);
            }
        }
    }

    private static String topLevelSegment(String relative) throws IOException {
        String safe = sanitizeRelativePath(relative);
        int separator = safe.indexOf(File.separatorChar);
        return separator < 0 ? safe : safe.substring(0, separator);
    }

    private static void ensureSafeChild(File root, File candidate) throws IOException {
        File canonicalRoot = root.getCanonicalFile();
        File canonicalCandidate = candidate.getCanonicalFile();
        if (!canonicalCandidate.getPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("Cached game-data path escapes its private profile directory.");
        }
    }

    private static void activateCachedFile(File sessionRoot, File payloadRoot, File backupRoot,
                                            String relativePath, List<FileSwap> swaps) throws IOException {
        File live = new File(sessionRoot, relativePath);
        assertNoSymbolicLinkComponents(sessionRoot, live);
        live = live.getCanonicalFile();
        ensureSafeChild(sessionRoot, live);

        File prepared = new File(payloadRoot, relativePath);
        assertNoSymbolicLinkComponents(payloadRoot, prepared);
        prepared = prepared.getCanonicalFile();
        ensureSafeChild(payloadRoot, prepared);
        if (!prepared.isFile() || Files.isSymbolicLink(prepared.toPath())) {
            throw new IOException("The staged cache replacement is missing or unsafe: " + relativePath);
        }

        File backup = new File(backupRoot, relativePath).getCanonicalFile();
        ensureSafeChild(backupRoot, backup);
        ensureParentDirectory(sessionRoot, live.getParentFile());
        ensureParentDirectory(backupRoot, backup.getParentFile());

        FileSwap swap = new FileSwap(live, backup);
        swaps.add(swap);
        if (live.exists() || Files.isSymbolicLink(live.toPath())) {
            if (Files.isSymbolicLink(live.toPath()) || !live.isFile()) {
                throw new IOException("A cached destination is not a regular file: " + relativePath);
            }
            if (!live.renameTo(backup)) {
                throw new IOException("Could not preserve the previous cached file: " + relativePath);
            }
            swap.backupMoved = true;
        }
        if (!prepared.renameTo(live)) {
            throw new IOException("Could not activate the new cached file: " + relativePath);
        }
        swap.replacementMoved = true;
    }

    private static void removeObsoleteCachedFiles(File sessionRoot, File backupRoot,
                                                   JSONObject previousManifest, Set<String> currentPaths,
                                                   List<FileSwap> swaps) throws IOException {
        if (previousManifest == null) return;
        JSONArray oldEntries = previousManifest.optJSONArray("entries");
        if (oldEntries == null) return;
        Set<String> visited = new LinkedHashSet<>();
        for (int i = 0; i < oldEntries.length(); i++) {
            JSONObject item = oldEntries.optJSONObject(i);
            if (item == null) continue;
            String relative;
            try {
                relative = sanitizeRelativePath(item.optString("relativePath", ""));
            } catch (IOException unsafe) {
                continue;
            }
            String normalized = relative.toLowerCase(Locale.ROOT);
            if (currentPaths.contains(normalized) || !visited.add(normalized)) continue;

            File live = new File(sessionRoot, relative);
            assertNoSymbolicLinkComponents(sessionRoot, live);
            live = live.getCanonicalFile();
            ensureSafeChild(sessionRoot, live);
            if (!live.exists() && !Files.isSymbolicLink(live.toPath())) continue;
            if (Files.isSymbolicLink(live.toPath()) || !live.isFile()) {
                throw new IOException("An obsolete cached path is no longer a regular file: " + relative);
            }

            File backup = new File(backupRoot, relative).getCanonicalFile();
            ensureSafeChild(backupRoot, backup);
            ensureParentDirectory(backupRoot, backup.getParentFile());
            FileSwap swap = new FileSwap(live, backup);
            swaps.add(swap);
            if (!live.renameTo(backup)) {
                throw new IOException("Could not preserve an obsolete cached file before removal: " + relative);
            }
            swap.backupMoved = true;
        }
    }

    private static void ensureParentDirectory(File allowedRoot, File parent) throws IOException {
        if (parent == null) throw new IOException("Cached file has no parent directory.");
        File candidate = parent.getAbsoluteFile();
        File canonicalRoot = allowedRoot.getCanonicalFile();
        String candidatePath = candidate.getCanonicalPath();
        if (candidatePath.equals(canonicalRoot.getPath())) {
            if (!candidate.isDirectory() || Files.isSymbolicLink(candidate.toPath())) {
                throw new IOException("Cached parent root is missing or unsafe.");
            }
            return;
        }
        if (!candidatePath.startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("Cached parent directory escapes its allowed root.");
        }
        assertNoSymbolicLinkComponents(canonicalRoot, candidate);
        if (!candidate.exists() && !candidate.mkdirs()) {
            throw new IOException("Could not create cached game-data parent directory.");
        }
        if (!candidate.isDirectory()) throw new IOException("Cached game-data parent is not a directory.");
        ensureSafeChild(canonicalRoot, candidate.getCanonicalFile());
    }

    private static void assertNoSymbolicLinkComponents(File allowedRoot, File candidate) throws IOException {
        java.nio.file.Path rootPath = allowedRoot.getCanonicalFile().toPath().toAbsolutePath().normalize();
        java.nio.file.Path candidatePath = candidate.toPath().toAbsolutePath().normalize();
        if (!candidatePath.startsWith(rootPath)) {
            throw new IOException("Cached game-data path escapes its allowed root.");
        }
        java.nio.file.Path current = rootPath;
        java.nio.file.Path relative = rootPath.relativize(candidatePath);
        for (java.nio.file.Path component : relative) {
            current = current.resolve(component);
            if (Files.isSymbolicLink(current)) {
                throw new IOException("Symbolic links are not allowed in cached game-data paths.");
            }
        }
    }

    private static IOException rollbackFileSwaps(File sessionRoot, List<FileSwap> swaps) {
        IOException failure = null;
        for (int i = swaps.size() - 1; i >= 0; i--) {
            FileSwap swap = swaps.get(i);
            try {
                if (swap.replacementMoved && (swap.live.exists() || Files.isSymbolicLink(swap.live.toPath()))) {
                    deleteRecursively(swap.live);
                }
                if (swap.backupMoved && swap.backup.exists()) {
                    ensureParentDirectory(sessionRoot, swap.live.getParentFile());
                    if (!swap.backup.renameTo(swap.live)) {
                        throw new IOException("Could not restore a previous cached file: " + swap.live.getName());
                    }
                }
            } catch (IOException cleanup) {
                if (failure == null) failure = cleanup;
                else failure.addSuppressed(cleanup);
            }
        }
        return failure;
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
        if (!file.exists() && !Files.isSymbolicLink(file.toPath())) return;
        if (!Files.isSymbolicLink(file.toPath()) && file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) for (File child : children) deleteRecursively(child);
        }
        if ((file.exists() || Files.isSymbolicLink(file.toPath())) && !file.delete()) {
            throw new IOException("Could not clean staged file: " + file.getName());
        }
    }
}
