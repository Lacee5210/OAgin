package com.oagin.app.engine.gzdoom;

import android.content.Context;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import org.json.JSONException;
import org.json.JSONObject;

/** Copies the engine's own support archives into the session's res/ directory atomically. */
public final class GzdoomRuntimeInstaller {
    private static final long MAX_SINGLE_ASSET_BYTES = 256L * 1024L * 1024L;
    private static final long MAX_TOTAL_ASSET_BYTES = 512L * 1024L * 1024L;
    private static final int BUFFER_SIZE = 64 * 1024;

    private GzdoomRuntimeInstaller() { }

    public static File prepareGameDirectory(Context context, File sessionRoot) throws IOException {
        if (context == null || sessionRoot == null) throw new IOException("GZDoom runtime staging context is missing.");
        File cacheRoot = new File(context.getCacheDir(), "oagin/runtime-staging").getCanonicalFile();
        File persistentRoot = new File(context.getFilesDir(), "oagin/runtime-staging").getCanonicalFile();
        File root = sessionRoot.getCanonicalFile();
        boolean underCache = root.getPath().startsWith(cacheRoot.getPath() + File.separator);
        boolean underPersistent = root.getPath().startsWith(persistentRoot.getPath() + File.separator);
        if (!root.isDirectory() || (!underCache && !underPersistent)) {
            throw new IOException("Game directory must be inside OAgin's private runtime staging area.");
        }
        File resources = new File(root, "res");
        if (!resources.exists() && !resources.mkdirs()) throw new IOException("Could not create GZDoom resource directory.");
        File canonicalResources = resources.getCanonicalFile();
        if (!canonicalResources.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("GZDoom resource directory escapes the private session directory.");
        }
        long copied = 0;
        for (String asset : GzdoomRuntimeSpec.REQUIRED_ENGINE_ASSETS) {
            String expectedSha256 = expectedAssetSha256(context, asset);
            long size = copyAsset(context, asset, new File(canonicalResources, asset), expectedSha256,
                    MAX_SINGLE_ASSET_BYTES, MAX_TOTAL_ASSET_BYTES - copied);
            copied += size;
        }
        File userFiles = new File(root, "user_files");
        if (!userFiles.exists() && !userFiles.mkdirs()) throw new IOException("Could not create GZDoom user files directory.");
        if (!userFiles.getCanonicalPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("GZDoom user files directory escapes the private session directory.");
        }
        return root;
    }

    private static long copyAsset(Context context, String assetName, File destination, String expectedSha256,
                                  long maxFile, long remainingTotal) throws IOException {
        File parent = destination.getParentFile();
        if (parent == null || (!parent.exists() && !parent.mkdirs())) throw new IOException("Could not create engine asset directory.");
        File canonicalParent = parent.getCanonicalFile();
        if (!destination.getCanonicalPath().startsWith(canonicalParent.getPath() + File.separator)) {
            throw new IOException("Unsafe engine resource destination rejected.");
        }
        // Engine support archives can be large. Reuse a previous copy only after hashing
        // the complete file; never trust filename/length/mtime as an integrity signal.
        long verifiedExisting = verifiedExistingAssetSize(destination, expectedSha256, maxFile, remainingTotal);
        if (verifiedExisting >= 0) return verifiedExisting;

        File temporary = new File(parent, destination.getName() + ".part");
        long copied = 0;
        MessageDigest digest;
        try { digest = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is not available on this Android device.", e); }
        try (InputStream input = context.getAssets().open(assetName);
             FileOutputStream output = new FileOutputStream(temporary, false)) {
            byte[] buffer = new byte[BUFFER_SIZE];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                copied += count;
                if (copied > maxFile || copied > remainingTotal) throw new IOException("Engine asset size limit exceeded: " + assetName);
                output.write(buffer, 0, count);
                digest.update(buffer, 0, count);
            }
            output.flush();
            output.getFD().sync();
        } catch (IOException | RuntimeException failure) {
            if (temporary.exists()) temporary.delete();
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not install engine resource " + assetName, failure);
        }
        if (copied == 0) { temporary.delete(); throw new IOException("Engine resource asset is empty: " + assetName); }
        String actualSha256 = toHex(digest.digest());
        if (!actualSha256.equalsIgnoreCase(expectedSha256)) {
            temporary.delete();
            throw new IOException("Engine resource checksum does not match the imported source manifest: " + assetName);
        }
        try {
            try {
                Files.move(temporary.toPath(), destination.toPath(), StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException e) {
                Files.move(temporary.toPath(), destination.toPath(), StandardCopyOption.REPLACE_EXISTING);
            }
        } catch (IOException e) {
            temporary.delete();
            throw new IOException("Could not atomically install engine resource " + assetName, e);
        }
        return copied;
    }

    private static long verifiedExistingAssetSize(File file, String expectedSha256,
                                                  long maxFile, long remainingTotal) throws IOException {
        if (!file.isFile()) return -1L;
        long length = file.length();
        if (length <= 0) return -1L;
        if (length > maxFile || length > remainingTotal) {
            throw new IOException("Existing engine asset exceeds the configured size limit: " + file.getName());
        }
        MessageDigest digest;
        try { digest = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is not available on this Android device.", e); }
        try (InputStream input = new java.io.FileInputStream(file)) {
            byte[] buffer = new byte[BUFFER_SIZE];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > 0) digest.update(buffer, 0, count);
            }
        }
        return toHex(digest.digest()).equalsIgnoreCase(expectedSha256) ? length : -1L;
    }

    private static String expectedAssetSha256(Context context, String assetName) throws IOException {
        try (InputStream input = context.getAssets().open("oagin-gzdoom-runtime.json");
             java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            int total = 0;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > 64 * 1024) throw new IOException("Runtime provenance manifest is too large.");
                output.write(buffer, 0, count);
            }
            JSONObject manifest = new JSONObject(output.toString("UTF-8"));
            JSONObject hashes = manifest.optJSONObject("engineAssetSha256");
            String hash = hashes == null ? "" : hashes.optString(assetName, "");
            if (!hash.matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Runtime provenance has no valid SHA-256 for engine asset " + assetName);
            }
            return hash.toLowerCase(Locale.ROOT);
        } catch (JSONException e) {
            throw new IOException("Runtime provenance manifest is invalid.", e);
        }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return result.toString();
    }
}
