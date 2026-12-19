package com.oagin.app.storage;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.provider.DocumentsContract;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

/**
 * Transactional per-profile cache for large retail game-data staging.
 *
 * The cache is deliberately independent of engine binaries. Source size and
 * modification metadata form the reuse key; providers that cannot supply
 * reliable metadata safely fall back to a fresh copy. A failed refresh never
 * deletes the previously committed game-incoming directory.
 */
public final class PersistentGameDataCache {
    private static final String DATA_DIRECTORY = "game-incoming";
    private static final String MANIFEST_NAME = ".oagin-game-data-cache.json";
    private static final int SCHEMA_VERSION = 1;

    private PersistentGameDataCache() { }

    public interface ProgressListener {
        void onProgress(String relativePath, long bytesCopied, long totalBytesCopied);
    }

    public static final class Result {
        public final File dataDirectory;
        public final boolean reused;
        public final boolean cacheable;
        public final int fileCount;
        public final long totalBytes;
        public final String sourceFingerprint;

        private Result(File dataDirectory, boolean reused, boolean cacheable,
                       int fileCount, long totalBytes, String sourceFingerprint) {
            this.dataDirectory = dataDirectory;
            this.reused = reused;
            this.cacheable = cacheable;
            this.fileCount = fileCount;
            this.totalBytes = totalBytes;
            this.sourceFingerprint = sourceFingerprint;
        }
    }

    private static final class SourceEntry {
        final StorageRepository.FileEntry entry;
        final String relativePath;
        final long sourceSize;
        final long sourceModified;
        final boolean metadataKnown;

        SourceEntry(StorageRepository.FileEntry entry, String relativePath,
                    long sourceSize, long sourceModified, boolean metadataKnown) {
            this.entry = entry;
            this.relativePath = relativePath;
            this.sourceSize = sourceSize;
            this.sourceModified = sourceModified;
            this.metadataKnown = metadataKnown;
        }
    }

    public static Result stageOrReuse(Context context, File sessionRoot, String engineId,
                                      List<StorageRepository.FileEntry> entries,
                                      long maxFileBytes, long maxTotalBytes,
                                      ProgressListener listener, String... allowedExtraRelativePaths) throws IOException {
        if (context == null || sessionRoot == null || engineId == null || engineId.trim().isEmpty()) {
            throw new IOException("Game-data cache requires an application context, profile and engine ID.");
        }
        if (entries == null || entries.isEmpty()) throw new IOException("No game-data files were supplied for staging.");
        if (maxFileBytes <= 0L || maxTotalBytes <= 0L) throw new IOException("Game-data staging limits must be positive.");

        File session = sessionRoot.getCanonicalFile();
        validateSessionRoot(context, session);
        File target = child(session, DATA_DIRECTORY);
        List<SourceEntry> sources = describeSources(context.getContentResolver(), entries);
        String fingerprint = fingerprint(engineId, sources);
        boolean cacheable = allSourceMetadataKnown(sources);
        JSONObject previous = readManifest(new File(session, MANIFEST_NAME));

        if (cacheable && isReusable(previous, engineId, fingerprint, target, sources, allowedExtraRelativePaths)) {
            long bytes = totalSourceBytes(sources);
            OAginLogger.info("GAME_DATA_CACHE_HIT", "engineId=" + engineId
                    + " files=" + sources.size() + " bytes=" + bytes
                    + " profile=" + session.getName());
            return new Result(target, true, true, sources.size(), bytes, fingerprint);
        }

        OAginLogger.info("GAME_DATA_CACHE_MISS", "engineId=" + engineId
                + " files=" + sources.size() + " cacheable=" + cacheable
                + " reason=" + (cacheable ? "missing-or-changed" : "source-metadata-unavailable")
                + " profile=" + session.getName());

        File staging = child(session, ".game-incoming-staging-" + UUID.randomUUID());
        if (!staging.mkdirs()) throw new IOException("Could not create temporary game-data staging directory.");
        File temporaryManifest = child(session, MANIFEST_NAME + ".tmp-" + UUID.randomUUID());
        File backup = child(session, ".game-incoming-backup-" + UUID.randomUUID());
        File backupManifest = child(session, MANIFEST_NAME + ".backup-" + UUID.randomUUID());
        boolean movedOldData = false;
        boolean movedOldManifest = false;
        boolean installedNewData = false;
        boolean installedNewManifest = false;
        long startedAt = android.os.SystemClock.elapsedRealtime();
        try {
            List<StorageRepository.FileEntry> rewritten = new ArrayList<>(sources.size());
            for (SourceEntry source : sources) {
                rewritten.add(new StorageRepository.FileEntry(source.entry.name,
                        source.relativePath, source.entry.uri, false));
            }
            FileStager.StageResult staged = FileStager.stageEntries(
                    context, rewritten, staging, maxFileBytes, maxTotalBytes,
                    listener == null ? null : listener::onProgress);
            if (staged.files.size() != sources.size()) {
                throw new IOException("The staged game-data file count does not match the selected source set.");
            }

            boolean stagedCacheable = cacheable && sourceSizesMatch(sources, staged);
            JSONObject manifest = createManifest(engineId, fingerprint, stagedCacheable, sources, staged);
            writeSynced(temporaryManifest, manifest.toString(2));

            if (target.exists()) {
                if (!target.renameTo(backup)) throw new IOException("Could not preserve the previous game-data cache before refresh.");
                movedOldData = true;
            }
            File currentManifest = new File(session, MANIFEST_NAME);
            if (currentManifest.exists()) {
                if (!currentManifest.renameTo(backupManifest)) {
                    throw new IOException("Could not preserve the previous game-data cache index before refresh.");
                }
                movedOldManifest = true;
            }
            if (!staging.renameTo(target)) {
                throw new IOException("Could not atomically activate the refreshed game-data directory.");
            }
            installedNewData = true;
            if (!temporaryManifest.renameTo(currentManifest)) {
                throw new IOException("Could not atomically activate the refreshed game-data cache index.");
            }
            installedNewManifest = true;

            if (stagedCacheable && !isReusable(readManifest(currentManifest), engineId, fingerprint, target, sources, allowedExtraRelativePaths)) {
                throw new IOException("The refreshed game-data cache failed its post-commit verification.");
            }
            deleteTreeQuietly(backup);
            deleteTreeQuietly(backupManifest);
            OAginLogger.info("GAME_DATA_CACHE_REFRESHED", "engineId=" + engineId
                    + " files=" + staged.files.size() + " bytes=" + staged.totalBytes
                    + " cacheable=" + cacheable
                    + " elapsedMs=" + (android.os.SystemClock.elapsedRealtime() - startedAt)
                    + " profile=" + session.getName());
            return new Result(target, false, stagedCacheable, staged.files.size(), staged.totalBytes, fingerprint);
        } catch (IOException | RuntimeException failure) {
            if (installedNewManifest) {
                try { deleteTree(new File(session, MANIFEST_NAME)); }
                catch (IOException cleanupError) { failure.addSuppressed(cleanupError); }
            }
            if (installedNewData) {
                try { deleteTree(target); }
                catch (IOException cleanupError) { failure.addSuppressed(cleanupError); }
            }
            if (movedOldData && backup.exists() && !backup.renameTo(target)) {
                failure.addSuppressed(new IOException("Could not restore the previous game-data directory."));
            }
            if (movedOldManifest && backupManifest.exists()
                    && !backupManifest.renameTo(new File(session, MANIFEST_NAME))) {
                failure.addSuppressed(new IOException("Could not restore the previous game-data cache index."));
            }
            OAginLogger.error("GAME_DATA_CACHE_REFRESH_FAILED",
                    "engineId=" + engineId + " profile=" + session.getName(), failure);
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not prepare the private game-data cache.", failure);
        } finally {
            deleteTreeQuietly(staging);
            deleteTreeQuietly(temporaryManifest);
            // Backups are removed only after a successful swap; on rollback a failed rename is retained for recovery.
            if (!movedOldData || !backup.exists()) deleteTreeQuietly(backup);
            if (!movedOldManifest || !backupManifest.exists()) deleteTreeQuietly(backupManifest);
        }
    }

    /** Returns true only for a cache whose current private files still match its committed inventory. */
    public static boolean isValidationCached(File dataDirectory, String validator, int version,
                                             String... allowedExtraRelativePaths) {
        try {
            if (dataDirectory == null || validator == null || validator.trim().isEmpty() || version <= 0) return false;
            File data = dataDirectory.getCanonicalFile();
            if (!DATA_DIRECTORY.equals(data.getName())) return false;
            File session = data.getParentFile();
            if (session == null) return false;
            JSONObject manifest = readManifest(new File(session, MANIFEST_NAME));
            if (manifest == null || !manifest.optBoolean("cacheable", false)
                    || !isManifestContentCurrent(manifest, data, allowedExtraRelativePaths)) return false;
            JSONObject validators = manifest.optJSONObject("validators");
            return validators != null && validators.optInt(validator, -1) == version;
        } catch (Exception ignored) {
            return false;
        }
    }

    /** Marks an expensive successful validator only against the currently committed cache inventory. */
    public static void markValidationCached(File dataDirectory, String validator, int version,
                                            String... allowedExtraRelativePaths) throws IOException {
        if (dataDirectory == null || validator == null || validator.trim().isEmpty() || version <= 0) {
            throw new IOException("A game-data validation cache key and version are required.");
        }
        File data = dataDirectory.getCanonicalFile();
        if (!DATA_DIRECTORY.equals(data.getName())) throw new IOException("Validation cache directory is not game-incoming.");
        File session = data.getParentFile();
        if (session == null) throw new IOException("Validation cache profile directory is missing.");
        File manifestFile = new File(session, MANIFEST_NAME);
        JSONObject manifest = readManifest(manifestFile);
        if (manifest == null || !manifest.optBoolean("cacheable", false)
                || !isManifestContentCurrent(manifest, data, allowedExtraRelativePaths)) {
            return; // A provider without reliable metadata must never receive a persistent validation stamp.
        }
        JSONObject validators = manifest.optJSONObject("validators");
        if (validators == null) validators = new JSONObject();
        try {
            validators.put(validator, version);
            manifest.put("validators", validators);
            File temporary = new File(session, MANIFEST_NAME + ".tmp-" + UUID.randomUUID());
            try {
                writeSynced(temporary, manifest.toString(2));
                if (!temporary.renameTo(manifestFile)) throw new IOException("Could not atomically update game-data validation metadata.");
            } finally {
                deleteTree(temporary);
            }
            OAginLogger.info("GAME_DATA_VALIDATION_CACHED", "validator=" + validator
                    + " version=" + version + " profile=" + session.getName());
        } catch (JSONException error) {
            throw new IOException("Could not update game-data validation metadata.", error);
        }
    }

    private static List<SourceEntry> describeSources(ContentResolver resolver,
                                                      List<StorageRepository.FileEntry> entries) throws IOException {
        List<SourceEntry> result = new ArrayList<>(entries.size());
        for (StorageRepository.FileEntry entry : entries) {
            if (entry == null || entry.directory || entry.uri == null) throw new IOException("A selected game-data file is invalid.");
            String relative = normalizeIncomingPath(entry.relativePath == null ? entry.name : entry.relativePath);
            long[] metadata = querySourceMetadata(resolver, entry.uri);
            result.add(new SourceEntry(entry, relative, metadata[0], metadata[1],
                    metadata[0] >= 0L && metadata[1] > 0L));
        }
        result.sort(Comparator.comparing(item -> item.relativePath.toLowerCase(Locale.ROOT)));
        for (int i = 1; i < result.size(); i++) {
            if (result.get(i - 1).relativePath.equalsIgnoreCase(result.get(i).relativePath)) {
                throw new IOException("Duplicate case-insensitive game-data destination: " + result.get(i).relativePath);
            }
        }
        return result;
    }

    private static String normalizeIncomingPath(String raw) throws IOException {
        if (raw == null) throw new IOException("A game-data destination path is missing.");
        String normalized = raw.replace('\\', '/');
        if (!normalized.startsWith(DATA_DIRECTORY + "/")) {
            throw new IOException("A game-data destination must remain below game-incoming/.");
        }
        // The helper stages into a temporary directory that becomes game-incoming itself,
        // so paths stored underneath that root must not repeat the game-incoming prefix.
        String relative = normalized.substring(DATA_DIRECTORY.length() + 1);
        if (relative.isEmpty() || relative.startsWith("/") || relative.indexOf('\0') >= 0) {
            throw new IOException("A game-data destination path is invalid.");
        }
        for (String part : relative.split("/", -1)) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) {
                throw new IOException("A game-data destination contains an unsafe path component.");
            }
        }
        return relative;
    }

    private static long[] querySourceMetadata(ContentResolver resolver, Uri uri) {
        if (uri == null) return new long[]{-1L, -1L};
        try {
            if ("file".equalsIgnoreCase(uri.getScheme())) {
                File source = new File(uri.getPath());
                if (source.isFile() && source.canRead()) return new long[]{source.length(), source.lastModified()};
                return new long[]{-1L, -1L};
            }
            if (!"content".equalsIgnoreCase(uri.getScheme())) return new long[]{-1L, -1L};
            try (Cursor cursor = resolver.query(uri,
                    new String[]{OpenableColumns.SIZE, DocumentsContract.Document.COLUMN_LAST_MODIFIED}, null, null, null)) {
                if (cursor == null || !cursor.moveToFirst()) return new long[]{-1L, -1L};
                int sizeColumn = cursor.getColumnIndex(OpenableColumns.SIZE);
                int modifiedColumn = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_LAST_MODIFIED);
                if (sizeColumn < 0 || modifiedColumn < 0 || cursor.isNull(sizeColumn) || cursor.isNull(modifiedColumn)) {
                    return new long[]{-1L, -1L};
                }
                return new long[]{cursor.getLong(sizeColumn), cursor.getLong(modifiedColumn)};
            }
        } catch (Exception ignored) {
            return new long[]{-1L, -1L};
        }
    }

    private static boolean allSourceMetadataKnown(List<SourceEntry> sources) {
        for (SourceEntry item : sources) if (!item.metadataKnown) return false;
        return !sources.isEmpty();
    }

    private static long totalSourceBytes(List<SourceEntry> sources) {
        long total = 0L;
        for (SourceEntry item : sources) {
            if (item.sourceSize < 0L || total > Long.MAX_VALUE - item.sourceSize) return -1L;
            total += item.sourceSize;
        }
        return total;
    }

    private static boolean sourceSizesMatch(List<SourceEntry> sources, FileStager.StageResult staged) {
        if (sources.size() != staged.files.size()) return false;
        for (int i = 0; i < sources.size(); i++) {
            if (sources.get(i).sourceSize != staged.files.get(i).sizeBytes) return false;
        }
        return true;
    }

    private static String fingerprint(String engineId, List<SourceEntry> sources) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            updateDigest(digest, engineId);
            updateDigest(digest, Integer.toString(sources.size()));
            for (SourceEntry source : sources) {
                updateDigest(digest, source.relativePath);
                updateDigest(digest, source.entry.uri.toString());
                updateDigest(digest, Long.toString(source.sourceSize));
                updateDigest(digest, Long.toString(source.sourceModified));
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (NoSuchAlgorithmException error) {
            throw new IOException("SHA-256 is unavailable for game-data cache fingerprints.", error);
        }
    }

    private static void updateDigest(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update((byte) (bytes.length >>> 24));
        digest.update((byte) (bytes.length >>> 16));
        digest.update((byte) (bytes.length >>> 8));
        digest.update((byte) bytes.length);
        digest.update(bytes);
    }

    private static boolean isReusable(JSONObject manifest, String engineId, String fingerprint,
                                      File target, List<SourceEntry> sources,
                                      String... allowedExtraRelativePaths) throws IOException {
        if (manifest == null || manifest.optInt("schemaVersion", -1) != SCHEMA_VERSION
                || !engineId.equals(manifest.optString("engineId", ""))
                || !manifest.optBoolean("cacheable", false)
                || !fingerprint.equals(manifest.optString("sourceFingerprint", ""))) return false;
        JSONArray files = manifest.optJSONArray("files");
        if (files == null || files.length() != sources.size()) return false;
        for (int i = 0; i < files.length(); i++) {
            JSONObject item = files.optJSONObject(i);
            SourceEntry source = sources.get(i);
            if (item == null || !source.relativePath.equals(item.optString("sourcePath", ""))
                    || source.sourceSize != item.optLong("sourceSize", -2L)
                    || source.sourceModified != item.optLong("sourceModified", -2L)) return false;
        }
        return isManifestContentCurrent(manifest, target, allowedExtraRelativePaths);
    }

    private static JSONObject createManifest(String engineId, String fingerprint, boolean cacheable,
                                             List<SourceEntry> sources, FileStager.StageResult staged)
            throws IOException {
        try {
            JSONObject manifest = new JSONObject();
            manifest.put("schemaVersion", SCHEMA_VERSION);
            manifest.put("engineId", engineId);
            manifest.put("cacheable", cacheable);
            manifest.put("sourceFingerprint", fingerprint);
            manifest.put("createdAt", System.currentTimeMillis());
            JSONArray files = new JSONArray();
            for (int i = 0; i < sources.size(); i++) {
                SourceEntry source = sources.get(i);
                FileStager.StagedFile result = staged.files.get(i);
                JSONObject item = new JSONObject();
                item.put("path", result.relativePath);
                item.put("sourcePath", source.relativePath);
                item.put("sourceUri", source.entry.uri.toString());
                item.put("sourceSize", source.sourceSize);
                item.put("sourceModified", source.sourceModified);
                item.put("size", result.sizeBytes);
                item.put("lastModified", result.file.lastModified());
                files.put(item);
            }
            manifest.put("files", files);
            manifest.put("validators", new JSONObject());
            return manifest;
        } catch (JSONException error) {
            throw new IOException("Could not create the game-data cache manifest.", error);
        }
    }

    private static boolean isManifestContentCurrent(JSONObject manifest, File data,
                                                     String... allowedExtraRelativePaths) throws IOException {
        if (manifest == null || !data.isDirectory() || !manifest.optBoolean("cacheable", false)) return false;
        JSONArray files = manifest.optJSONArray("files");
        if (files == null || files.length() == 0) return false;
        File root = data.getCanonicalFile();
        java.util.Set<String> expected = new java.util.HashSet<>();
        for (int i = 0; i < files.length(); i++) {
            JSONObject item = files.optJSONObject(i);
            if (item == null) return false;
            String relative = item.optString("path", "");
            File staged = resolveInside(root, relative);
            if (!expected.add(relative.toLowerCase(Locale.ROOT))
                    || Files.isSymbolicLink(staged.toPath())
                    || !staged.isFile() || staged.length() != item.optLong("size", -1L)
                    || staged.lastModified() != item.optLong("lastModified", -1L)) return false;
        }

        java.util.Set<String> allowedExtra = new java.util.HashSet<>();
        if (allowedExtraRelativePaths != null) {
            for (String value : allowedExtraRelativePaths) {
                if (value != null && !value.isEmpty()) allowedExtra.add(normalizeRelativeFile(value).toLowerCase(Locale.ROOT));
            }
        }
        java.util.Set<String> actual = new java.util.HashSet<>();
        if (!collectFiles(root, root, actual, allowedExtra)) return false;
        allowedExtra.removeAll(expected);
        actual.removeAll(allowedExtra);
        return actual.equals(expected);
    }

    private static boolean collectFiles(File root, File directory, java.util.Set<String> files,
                                        java.util.Set<String> allowedExtra) throws IOException {
        File[] children = directory.listFiles();
        if (children == null) return false;
        for (File child : children) {
            if (Files.isSymbolicLink(child.toPath())) return false;
            String relative = root.toPath().relativize(child.toPath()).toString().replace('\\', '/');
            if (child.isDirectory()) {
                if (!collectFiles(root, child, files, allowedExtra)) return false;
            } else if (child.isFile()) {
                String key = relative.toLowerCase(Locale.ROOT);
                if (!allowedExtra.contains(key) && !files.add(key)) return false;
                if (allowedExtra.contains(key)) files.add(key);
            } else {
                return false;
            }
        }
        return true;
    }

    private static String normalizeRelativeFile(String raw) throws IOException {
        String value = raw.replace('\\', '/');
        if (value.startsWith("/") || value.isEmpty()) throw new IOException("Invalid allowed extra game-data file.");
        for (String component : value.split("/", -1)) {
            if (component.isEmpty() || ".".equals(component) || "..".equals(component) || component.indexOf(':') >= 0) {
                throw new IOException("Invalid allowed extra game-data file.");
            }
        }
        return value;
    }

    private static File resolveInside(File root, String relative) throws IOException {
        String safe = normalizeRelativeFile(relative);
        File resolved = new File(root, safe).getCanonicalFile();
        if (!resolved.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("Cached game-data path escapes its private profile.");
        }
        return resolved;
    }

    private static JSONObject readManifest(File file) {
        if (file == null || !file.isFile() || file.length() <= 0L || file.length() > 8L * 1024L * 1024L) return null;
        try (java.io.FileInputStream input = new java.io.FileInputStream(file)) {
            byte[] buffer = new byte[(int) file.length()];
            int offset = 0;
            while (offset < buffer.length) {
                int count = input.read(buffer, offset, buffer.length - offset);
                if (count < 0) return null;
                if (count == 0) continue;
                offset += count;
            }
            return new JSONObject(new String(buffer, StandardCharsets.UTF_8));
        } catch (IOException | JSONException error) {
            return null;
        }
    }

    private static void writeSynced(File file, String text) throws IOException {
        try (FileOutputStream output = new FileOutputStream(file)) {
            output.write(text.getBytes(StandardCharsets.UTF_8));
            output.flush();
            output.getFD().sync();
        }
    }

    private static void deleteTreeQuietly(File file) {
        try {
            deleteTree(file);
        } catch (IOException error) {
            OAginLogger.warn("GAME_DATA_CACHE_CLEANUP_FAILED", "path=" + (file == null ? "" : file.getName()));
        }
    }

    private static void validateSessionRoot(Context context, File session) throws IOException {
        File allowed = new File(context.getFilesDir(), "oagin/runtime-staging").getCanonicalFile();
        String prefix = allowed.getPath() + File.separator;
        if (!session.isDirectory() || !session.getPath().startsWith(prefix)) {
            throw new IOException("Game-data cache profile is outside OAgin private runtime storage.");
        }
    }

    private static File child(File root, String name) throws IOException {
        File canonicalRoot = root.getCanonicalFile();
        File candidate = new File(canonicalRoot, name).getCanonicalFile();
        if (!candidate.getPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("Game-data cache path escaped its profile directory.");
        }
        return candidate;
    }

    private static void deleteTree(File file) throws IOException {
        if (file == null || !file.exists()) return;
        if (Files.isSymbolicLink(file.toPath())) {
            if (!file.delete()) throw new IOException("Could not remove a symlinked temporary game-data path.");
            return;
        }
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children == null) throw new IOException("Could not enumerate temporary game-data directory.");
            for (File child : children) deleteTree(child);
        }
        if (!file.delete() && file.exists()) throw new IOException("Could not remove temporary game-data file: " + file.getName());
    }
}
