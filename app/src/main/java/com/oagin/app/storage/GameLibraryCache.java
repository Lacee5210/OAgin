package com.oagin.app.storage;

import android.content.Context;
import android.net.Uri;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.catalog.GameDetectionResult;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

/** Durable cache of scanned file entries and detected game profiles. */
public final class GameLibraryCache {
    private static final String CACHE_NAME = "game-library-index-v1.json.gz";
    private static final int MAX_CACHE_BYTES = 128 * 1024 * 1024;
    // The public OAgin folder and one SAF tree can each contribute up to 50,000 entries.
    private static final int MAX_ENTRIES = 110000;

    private GameLibraryCache() { }

    public static final class Snapshot {
        public final String sourceKey;
        public final long scannedAt;
        public final List<StorageRepository.FileEntry> files;
        public final Map<String, String> detectedGames;
        public final Map<String, GameDetectionResult> detectionResults;
        public final String scanError;
        public final String detectionWarning;
        public final int regularFileCount;
        public final int directoryCount;
        public final int manualFileCount;

        public Snapshot(String sourceKey, long scannedAt, List<StorageRepository.FileEntry> files,
                        Map<String, String> detectedGames, Map<String, GameDetectionResult> detectionResults,
                        String scanError, String detectionWarning, int regularFileCount,
                        int directoryCount, int manualFileCount) {
            this.sourceKey = sourceKey;
            this.scannedAt = scannedAt;
            this.files = new ArrayList<>(files);
            this.detectedGames = new LinkedHashMap<>(detectedGames);
            this.detectionResults = new LinkedHashMap<>(detectionResults);
            this.scanError = scanError;
            this.detectionWarning = detectionWarning;
            this.regularFileCount = regularFileCount;
            this.directoryCount = directoryCount;
            this.manualFileCount = manualFileCount;
        }
    }

    public static Snapshot load(Context context, String expectedSourceKey) {
        File cache = cacheFile(context);
        if (!cache.isFile() || cache.length() <= 0 || cache.length() > MAX_CACHE_BYTES) return null;
        try (FileInputStream file = new FileInputStream(cache);
             GZIPInputStream gzip = new GZIPInputStream(new BufferedInputStream(file));
             java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[32 * 1024];
            int count;
            int total = 0;
            while ((count = gzip.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > MAX_CACHE_BYTES) throw new IOException("Game library cache expanded beyond its safety limit.");
                output.write(buffer, 0, count);
            }
            JSONObject root = new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
            if (root.optInt("schemaVersion", 0) != 1
                    || !expectedSourceKey.equals(root.optString("sourceKey", ""))) return null;
            JSONArray entries = root.optJSONArray("entries");
            if (entries == null || entries.length() > MAX_ENTRIES) return null;
            List<StorageRepository.FileEntry> files = new ArrayList<>(entries.length());
            for (int i = 0; i < entries.length(); i++) {
                JSONObject item = entries.optJSONObject(i);
                if (item == null) return null;
                String name = item.optString("name", "");
                String path = item.optString("relativePath", "");
                String uriValue = item.optString("uri", "");
                boolean directory = item.optBoolean("directory", false);
                if (name.length() > 1024 || path.length() > 4096 || uriValue.length() > 8192) return null;
                Uri uri = uriValue.isEmpty() ? null : Uri.parse(uriValue);
                files.add(new StorageRepository.FileEntry(name, path, uri, directory));
            }
            JSONArray detections = root.optJSONArray("detections");
            if (detections == null) return null;
            List<GameDetectionResult> detailed = new ArrayList<>();
            for (int i = 0; i < detections.length(); i++) {
                JSONObject item = detections.optJSONObject(i);
                if (item == null) continue;
                GameDefinition game = GameCatalog.byId(item.optString("gameId", ""));
                if (game == null) continue;
                GameDetectionResult.Status status;
                try { status = GameDetectionResult.Status.valueOf(item.optString("status", "NOT_DETECTED")); }
                catch (IllegalArgumentException ignored) { status = GameDetectionResult.Status.NOT_DETECTED; }
                JSONArray matches = item.optJSONArray("matchedFiles");
                List<String> matched = new ArrayList<>();
                if (matches != null) {
                    for (int j = 0; j < matches.length() && j < MAX_ENTRIES; j++) {
                        String match = matches.optString(j, "");
                        if (!match.isEmpty()) matched.add(match);
                    }
                }
                detailed.add(new GameDetectionResult(game, status, matched, item.optString("note", "")));
            }
            Map<String, GameDetectionResult> byId = new LinkedHashMap<>();
            for (GameDetectionResult item : detailed) byId.put(item.game.id, item);
            Map<String, String> detected = GameCatalog.detectFromResults(detailed);
            return new Snapshot(expectedSourceKey, root.optLong("scannedAt", 0L), files,
                    detected, byId, nullable(root, "scanError"), nullable(root, "detectionWarning"),
                    root.optInt("regularFileCount", 0), root.optInt("directoryCount", 0),
                    root.optInt("manualFileCount", 0));
        } catch (Exception failure) {
            // A corrupt/stale cache is ignored; the caller will rebuild it on a worker thread.
            return null;
        }
    }

    public static void save(Context context, Snapshot snapshot) throws IOException {
        if (snapshot == null || snapshot.files.size() > MAX_ENTRIES) {
            throw new IOException("Game library snapshot exceeds the entry limit.");
        }
        try {
            JSONObject root = new JSONObject();
            root.put("schemaVersion", 1);
            root.put("sourceKey", snapshot.sourceKey);
            root.put("scannedAt", snapshot.scannedAt);
            root.put("regularFileCount", snapshot.regularFileCount);
            root.put("directoryCount", snapshot.directoryCount);
            root.put("manualFileCount", snapshot.manualFileCount);
            if (snapshot.scanError != null) root.put("scanError", snapshot.scanError);
            if (snapshot.detectionWarning != null) root.put("detectionWarning", snapshot.detectionWarning);

            JSONArray entries = new JSONArray();
            for (StorageRepository.FileEntry file : snapshot.files) {
                if (file == null) continue;
                JSONObject item = new JSONObject();
                item.put("name", file.name);
                item.put("relativePath", file.relativePath);
                item.put("uri", file.uri == null ? "" : file.uri.toString());
                item.put("directory", file.directory);
                entries.put(item);
            }
            root.put("entries", entries);

            JSONArray detections = new JSONArray();
            for (GameDetectionResult detection : snapshot.detectionResults.values()) {
                JSONObject item = new JSONObject();
                item.put("gameId", detection.game.id);
                item.put("status", detection.status.name());
                item.put("note", detection.note == null ? "" : detection.note);
                JSONArray matches = new JSONArray();
                for (String match : detection.matchedFiles) matches.put(match);
                item.put("matchedFiles", matches);
                detections.put(item);
            }
            root.put("detections", detections);

            File destination = cacheFile(context);
            File parent = destination.getParentFile();
            if (parent == null || (!parent.isDirectory() && !parent.mkdirs())) {
                throw new IOException("Could not create game library cache folder.");
            }
            File temporary = new File(parent, CACHE_NAME + ".tmp");
            try (FileOutputStream file = new FileOutputStream(temporary, false);
                 GZIPOutputStream gzip = new GZIPOutputStream(new BufferedOutputStream(file))) {
                byte[] json = root.toString().getBytes(StandardCharsets.UTF_8);
                if (json.length > MAX_CACHE_BYTES) {
                    throw new IOException("Game library cache exceeds the expanded size limit.");
                }
                gzip.write(json);
                gzip.finish();
                gzip.flush();
                file.getFD().sync();
            }
            try {
                java.nio.file.Files.move(temporary.toPath(), destination.toPath(),
                        java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                        java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            } catch (java.nio.file.AtomicMoveNotSupportedException unsupported) {
                if (!temporary.renameTo(destination)) {
                    throw new IOException("Could not save the game library cache.", unsupported);
                }
            }
        } catch (JSONException e) {
            throw new IOException("Could not serialize the game library cache.", e);
        }
    }

    public static void invalidate(Context context) {
        File cache = cacheFile(context);
        if (cache.exists()) {
            //noinspection ResultOfMethodCallIgnored
            cache.delete();
        }
    }

    private static File cacheFile(Context context) {
        return new File(new File(context.getFilesDir(), "oagin/cache"), CACHE_NAME);
    }

    private static String nullable(JSONObject object, String key) {
        return object.has(key) && !object.isNull(key) ? object.optString(key, null) : null;
    }
}
