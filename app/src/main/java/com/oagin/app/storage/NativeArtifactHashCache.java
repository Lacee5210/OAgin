package com.oagin.app.storage;

import android.content.Context;
import android.util.Log;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.Locale;

/**
 * Persists successful native-library hash checks for immutable app/Core files.
 *
 * The cache key includes the canonical file path, expected SHA-256, byte length
 * and modification time. The first inspection still performs a full SHA-256;
 * later launches skip that large read only while the file metadata and expected
 * provenance remain unchanged. Missing/corrupt cache metadata is a cache miss.
 */
public final class NativeArtifactHashCache {
    private static final String TAG = "OAgin.NativeCache";
    private static final int SCHEMA_VERSION = 1;
    private static final int MAX_CACHE_BYTES = 1024 * 1024;

    private NativeArtifactHashCache() { }

    public static synchronized void verify(Context context, String engineId,
                                            File file, String expectedSha256) throws IOException {
        if (context == null || engineId == null || !engineId.matches("[a-z0-9_-]{1,48}")) {
            throw new IOException("Native artifact verification requires a valid engine ID and context.");
        }
        if (expectedSha256 == null || !expectedSha256.matches("(?i)[0-9a-f]{64}")) {
            throw new IOException("Native artifact provenance SHA-256 is missing or malformed.");
        }
        if (file == null) throw new IOException("Native artifact file is missing.");
        File canonical = file.getCanonicalFile();
        if (!file.getAbsoluteFile().equals(canonical) || Files.isSymbolicLink(canonical.toPath())
                || !canonical.isFile() || canonical.length() <= 0L) {
            throw new IOException("Native artifact is missing or has an unsafe path: " + file.getName());
        }
        long size = canonical.length();
        long modified = canonical.lastModified();
        String expected = expectedSha256.toLowerCase(Locale.ROOT);
        File metadata = null;
        JSONObject root = new JSONObject();
        try {
            metadata = cacheFile(context, engineId);
            root = readCache(metadata, engineId);
        } catch (IOException cacheUnavailable) {
            Log.w(TAG, "Native artifact cache is unavailable; verifying the library directly.", cacheUnavailable);
        }
        JSONObject files = root.optJSONObject("files");
        JSONObject previous = files == null ? null : files.optJSONObject(canonical.getAbsolutePath());
        if (modified > 0L && previous != null
                && size == previous.optLong("size", -1L)
                && modified == previous.optLong("lastModified", -1L)
                && expected.equals(previous.optString("sha256", ""))) {
            Log.i(TAG, "NATIVE_ARTIFACT_HASH_CACHE_HIT engine=" + engineId + " file=" + canonical.getName());
            return;
        }

        String actual = sha256(canonical);
        if (!expected.equals(actual)) {
            throw new IOException("Native artifact SHA-256 mismatch: " + canonical.getName());
        }
        Log.i(TAG, "NATIVE_ARTIFACT_HASH_CACHE_MISS engine=" + engineId + " file=" + canonical.getName());
        if (modified <= 0L || metadata == null) return; // Cannot safely reuse an absent timestamp or unavailable cache.

        try {
            if (files == null) files = new JSONObject();
            JSONObject item = new JSONObject();
            item.put("size", size);
            item.put("lastModified", modified);
            item.put("sha256", expected);
            files.put(canonical.getAbsolutePath(), item);
            root.put("schemaVersion", SCHEMA_VERSION);
            root.put("engineId", engineId);
            root.put("files", files);
            writeCache(metadata, root);
        } catch (JSONException failure) {
            Log.w(TAG, "Could not update native artifact verification cache.", failure);
        } catch (IOException failure) {
            // Integrity was verified successfully. A failed optimization write must not block launch.
            Log.w(TAG, "Could not persist native artifact verification cache.", failure);
        }
    }

    private static File cacheFile(Context context, String engineId) throws IOException {
        File cacheRoot = context.getCacheDir().getCanonicalFile();
        if (!context.getCacheDir().getAbsoluteFile().equals(cacheRoot)) {
            throw new IOException("Native artifact cache root contains a symbolic link.");
        }
        File oagin = ensureDirectory(cacheRoot, "oagin");
        File verification = ensureDirectory(oagin, "native-artifact-verification");
        File result = new File(verification, engineId + ".json");
        if (!result.getAbsoluteFile().equals(result.getCanonicalFile())) {
            throw new IOException("Native artifact cache file contains a symbolic link.");
        }
        return result;
    }

    private static File ensureDirectory(File parent, String name) throws IOException {
        File result = new File(parent, name).getAbsoluteFile();
        File canonical = result.getCanonicalFile();
        if (!result.equals(canonical)
                || !canonical.getPath().startsWith(parent.getCanonicalPath() + File.separator)) {
            throw new IOException("Native artifact cache path is unsafe.");
        }
        if (!canonical.isDirectory() && !canonical.mkdirs() && !canonical.isDirectory()) {
            throw new IOException("Could not create native artifact cache directory.");
        }
        if (Files.isSymbolicLink(canonical.toPath())) {
            throw new IOException("Native artifact cache directory is a symbolic link.");
        }
        return canonical;
    }

    private static JSONObject readCache(File file, String engineId) {
        if (!file.isFile() || file.length() <= 0L || file.length() > MAX_CACHE_BYTES
                || Files.isSymbolicLink(file.toPath())) return new JSONObject();
        try (FileInputStream input = new FileInputStream(file)) {
            byte[] data = new byte[(int) file.length()];
            int offset = 0;
            while (offset < data.length) {
                int count = input.read(data, offset, data.length - offset);
                if (count < 0) return new JSONObject();
                if (count == 0) continue;
                offset += count;
            }
            JSONObject root = new JSONObject(new String(data, StandardCharsets.UTF_8));
            if (root.optInt("schemaVersion", -1) != SCHEMA_VERSION
                    || !engineId.equals(root.optString("engineId", ""))
                    || root.optJSONObject("files") == null) return new JSONObject();
            return root;
        } catch (IOException | JSONException failure) {
            return new JSONObject();
        }
    }

    private static void writeCache(File target, JSONObject content) throws IOException {
        File temporary = new File(target.getParentFile(),
                target.getName() + ".tmp-" + android.os.SystemClock.elapsedRealtime());
        try {
            try (FileOutputStream output = new FileOutputStream(temporary)) {
                output.write(content.toString().getBytes(StandardCharsets.UTF_8));
                output.flush();
                output.getFD().sync();
            }
            try {
                Files.move(temporary.toPath(), target.toPath(),
                        StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            } catch (java.nio.file.AtomicMoveNotSupportedException unsupported) {
                Files.move(temporary.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            if (temporary.exists() && !temporary.delete()) {
                Log.w(TAG, "Could not remove temporary native artifact cache metadata.");
            }
        }
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (FileInputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (java.security.NoSuchAlgorithmException failure) {
            throw new IOException("SHA-256 is unavailable for native artifact verification.", failure);
        }
    }
}
