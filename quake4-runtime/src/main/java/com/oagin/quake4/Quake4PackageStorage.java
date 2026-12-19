package com.oagin.quake4;

import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Verifies the redistributable openQ4 overlay directly in the installed Quake 4 Engine Core.
 *
 * The overlay is intentionally not copied from APK assets: it is installed once by the
 * Core Store under files/oagin/engine-cores/quake4/<build>/payload. This avoids shipping
 * or duplicating the >700 MB runtime overlay in the base APK.
 */
final class Quake4PackageStorage {
    private static final String ENGINE_ID = "quake4";
    private static final String ENGINE_ASSET_ROOT = "quake4-runtime/src/main/assets";
    private static final String RUNTIME_MANIFEST =
            ENGINE_ASSET_ROOT + "/quake4/oagin-quake4-runtime.json";
    private static final long MAX_PACKAGE_BYTES = 4L * 1024 * 1024 * 1024;
    private static final int MAX_MANIFEST_BYTES = 1024 * 1024;
    private static final int MAX_METADATA_BYTES = 2 * 1024 * 1024;
    private static final int MAX_FILES = 4096;
    private static final int VERIFICATION_CACHE_SCHEMA = 1;
    private static final int MAX_VERIFICATION_CACHE_BYTES = 2 * 1024 * 1024;

    private static final class Entry {
        final String hash;
        final String name;
        final long size;

        Entry(String hash, long size, String name) {
            this.hash = hash;
            this.size = size;
            this.name = name;
        }
    }

    private Quake4PackageStorage() { }

    private static String hex(byte[] value) {
        StringBuilder text = new StringBuilder(value.length * 2);
        for (byte b : value) text.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        return text.toString();
    }

    private static MessageDigest digest() throws IOException {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (Exception e) {
            throw new IOException("SHA-256 is unavailable.", e);
        }
    }

    private static byte[] readFile(File file, int maximum) throws IOException {
        if (!file.isFile() || file.length() <= 0 || file.length() > maximum) {
            throw new IOException("Quake 4 Core metadata is missing or exceeds its size limit: " + file.getName());
        }
        checkNoLink(file);
        try (InputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > maximum - output.size()) {
                    throw new IOException("Quake 4 Core metadata exceeds its size limit: " + file.getName());
                }
                output.write(buffer, 0, count);
            }
            return output.toByteArray();
        }
    }

    private static String readUtf8(File file, int maximum) throws IOException {
        return new String(readFile(file, maximum), StandardCharsets.UTF_8);
    }

    private static JSONObject readJson(File file, int maximum, String description) throws IOException {
        try {
            return new JSONObject(readUtf8(file, maximum));
        } catch (org.json.JSONException failure) {
            throw new IOException("Invalid " + description + " in the installed Quake 4 Core.", failure);
        }
    }

    private static List<Entry> parse(byte[] manifest) throws IOException {
        for (byte value : manifest) {
            if (value < 0 || value == 0 || value == '\r') {
                throw new IOException("Invalid Quake 4 package manifest encoding.");
            }
        }
        String[] lines = new String(manifest, StandardCharsets.US_ASCII).split("\\n", -1);
        if (lines.length < 5 || lines.length > MAX_FILES + 2
                || !"openQ4-package-v1".equals(lines[0])
                || !lines[lines.length - 1].isEmpty()) {
            throw new IOException("Invalid Quake 4 package manifest.");
        }

        List<Entry> result = new ArrayList<>();
        Set<String> names = new HashSet<>();
        String previous = "";
        long total = 0;
        for (int i = 1; i < lines.length - 1; i++) {
            String[] fields = lines[i].split("\\t", -1);
            if (fields.length != 3 || !fields[0].matches("[0-9a-f]{64}")
                    || !fields[1].matches("0|[1-9][0-9]{0,9}")) {
                throw new IOException("Malformed Quake 4 package manifest entry.");
            }
            String name = fields[2];
            if (name.length() > 240
                    || !name.matches("[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")
                    || name.compareTo(previous) <= 0) {
                throw new IOException("Unsafe or unsorted Quake 4 package path.");
            }
            String[] components = name.split("/");
            if (components.length > 16) throw new IOException("Quake 4 package path is too deep.");
            for (String part : components) {
                if (".".equals(part) || "..".equals(part)) {
                    throw new IOException("Unsafe Quake 4 package path.");
                }
            }
            long size = Long.parseLong(fields[1]);
            if (size > 2L * 1024 * 1024 * 1024 || total > MAX_PACKAGE_BYTES - size) {
                throw new IOException("Quake 4 package content exceeds its limit.");
            }
            total += size;
            if (!names.add(name)) throw new IOException("Duplicate Quake 4 package path.");
            result.add(new Entry(fields[0], size, name));
            previous = name;
        }

        for (String required : new String[]{"mod.json", "pak0.pk4", "pak1.pk4", "pak2.pk4"}) {
            if (!names.contains(required)) {
                throw new IOException("Quake 4 openQ4 Core is missing " + required);
            }
        }
        return result;
    }

    private static File checkNoLink(File path) throws IOException {
        File absolute = path.getAbsoluteFile();
        File canonical = path.getCanonicalFile();
        if (!absolute.equals(canonical)) {
            throw new IOException("Quake 4 Core path contains a symbolic link: " + path.getName());
        }
        return canonical;
    }

    private static File resolveInside(File root, String relative, boolean allowRoot) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("Quake 4 Core contains an invalid relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Quake 4 Core contains an unsafe path component.");
            }
        }
        File canonicalRoot = checkNoLink(root);
        File candidate = checkNoLink(new File(canonicalRoot, relative));
        String prefix = canonicalRoot.getPath() + File.separator;
        if (allowRoot && candidate.equals(canonicalRoot)) return candidate;
        if (!candidate.getPath().startsWith(prefix)) {
            throw new IOException("Quake 4 Core path escapes its installed payload.");
        }
        return candidate;
    }

    private static boolean matches(File file, Entry entry) throws IOException {
        checkNoLink(file);
        if (!file.isFile() || file.length() != entry.size) return false;
        MessageDigest sha = digest();
        long count = 0;
        try (InputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[65536];
            int read;
            while ((read = input.read(buffer)) != -1) {
                count += read;
                if (count > entry.size) return false;
                sha.update(buffer, 0, read);
            }
        }
        return count == entry.size && hex(sha.digest()).equals(entry.hash);
    }

    /**
     * Verify the active Core pointer, runtime provenance, package revision and every
     * redistributable overlay file. Returns the assets root expected by OPENQ4_CONTENT_ROOT.
     * No files are copied: the engine reads directly from the installed Core payload.
     */
    static synchronized File verifyInstalledCoreContent(File filesDir, File cacheDirectory) throws IOException {
        if (filesDir == null || !filesDir.isDirectory()) {
            throw new IOException("OAgin private files directory is unavailable.");
        }
        File privateRoot = checkNoLink(filesDir);
        File coreRoot = resolveInside(privateRoot, "oagin/engine-cores/" + ENGINE_ID, false);
        File activeFile = new File(coreRoot, "active-core.json");
        JSONObject active = readJson(activeFile, 64 * 1024, "active Core pointer");
        String version = active.optString("version", "");
        long buildNumber = active.optLong("buildNumber", -1);
        if (!ENGINE_ID.equals(active.optString("engineId", ""))
                || !version.matches("[0-9]{1,20}") || buildNumber <= 0
                || !version.equals(Long.toString(buildNumber))) {
            throw new IOException("Quake 4 active Core pointer is invalid.");
        }

        File versionDirectory = resolveInside(coreRoot, version, false);
        File installedFile = new File(versionDirectory, "installed-core.json");
        JSONObject installed = readJson(installedFile, 1024 * 1024, "installed Core metadata");
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || installed.optLong("buildNumber", -1) != buildNumber
                || !"arm64-v8a".equals(installed.optString("abi", ""))
                || !installed.optString("archiveSha256", "").matches("(?i)[0-9a-f]{64}")) {
            throw new IOException("Installed Quake 4 Core metadata does not match the active pointer.");
        }

        File payload = resolveInside(versionDirectory, "payload", false);
        if (!payload.isDirectory()) throw new IOException("Installed Quake 4 Core payload is missing.");
        String runtimeManifestPath = installed.optString("runtimeManifest", "");
        if (!RUNTIME_MANIFEST.equals(runtimeManifestPath)) {
            throw new IOException("Installed Quake 4 Core points to an unexpected runtime manifest.");
        }
        File runtimeManifestFile = resolveInside(payload, runtimeManifestPath, false);
        JSONObject runtime = readJson(runtimeManifestFile, MAX_METADATA_BYTES, "Quake 4 runtime provenance");
        if (!"arm64-v8a".equals(runtime.optString("nativeBuildAbi", ""))
                || !runtime.optBoolean("nativeBuildCompleted", false)
                || !runtime.optBoolean("native16kAligned", false)
                || runtime.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("Quake 4 Core provenance does not attest a verified ARM64 runtime.");
        }

        File assetsRoot = resolveInside(payload, ENGINE_ASSET_ROOT, false);
        if (!assetsRoot.isDirectory()) throw new IOException("Quake 4 Core assets directory is missing.");
        File versionFile = resolveInside(assetsRoot, "openq4-package-version.txt", false);
        File manifestFile = resolveInside(assetsRoot, "openq4-package-manifest.txt", false);
        byte[] versionBytes = readFile(versionFile, 64);
        String packageVersion = new String(versionBytes, StandardCharsets.US_ASCII);
        if (!packageVersion.matches("[0-9a-f]{64}")) {
            throw new IOException("Quake 4 Core package revision is invalid.");
        }
        byte[] manifestBytes = readFile(manifestFile, MAX_MANIFEST_BYTES);
        String manifestHash = hex(digest().digest(manifestBytes));
        if (!manifestHash.equals(packageVersion)) {
            throw new IOException("Quake 4 Core package manifest does not match its revision.");
        }

        JSONObject assetHashes = runtime.optJSONObject("engineAssetSha256");
        JSONArray engineAssets = runtime.optJSONArray("engineAssets");
        if (assetHashes == null || engineAssets == null || engineAssets.length() == 0
                || !manifestHash.equalsIgnoreCase(assetHashes.optString("openq4-package-manifest.txt", ""))
                || !hex(digest().digest(versionBytes)).equalsIgnoreCase(
                        assetHashes.optString("openq4-package-version.txt", ""))) {
            throw new IOException("Quake 4 Core asset provenance does not cover its package manifests.");
        }

        List<Entry> entries = parse(manifestBytes);
        File base = resolveInside(assetsRoot, "baseoq4", false);
        if (!base.isDirectory()) throw new IOException("Quake 4 Core baseoq4 overlay directory is missing.");

        File verificationCache = null;
        try {
            verificationCache = verificationCacheFile(cacheDirectory, version);
        } catch (IOException cacheUnavailable) {
            Log.w("OAgin-Quake4", "Overlay verification cache is unavailable; verifying Core assets directly.", cacheUnavailable);
        }
        boolean overlayVerified = verificationCache != null && isOverlayVerificationCached(
                verificationCache, version, buildNumber,
                installed.optString("archiveSha256", ""), manifestHash, entries, base);
        if (overlayVerified) {
            Log.i("OAgin-Quake4", "QUAKE4_OVERLAY_VALIDATION_CACHE_HIT build=" + version
                    + " files=" + entries.size());
        } else {
            Log.i("OAgin-Quake4", "QUAKE4_OVERLAY_VALIDATION_CACHE_MISS build=" + version
                    + " files=" + entries.size());
        }

        for (Entry entry : entries) {
            String expectedAssetHash = assetHashes.optString("baseoq4/" + entry.name, "");
            if (!entry.hash.equalsIgnoreCase(expectedAssetHash)) {
                throw new IOException("Quake 4 Core package manifest differs from runtime provenance: " + entry.name);
            }
            File asset = resolveInside(base, entry.name, false);
            if (!overlayVerified && !matches(asset, entry)) {
                throw new IOException("Quake 4 Core overlay asset is missing or failed SHA-256 verification: " + entry.name);
            }
        }
        if (!overlayVerified && verificationCache != null) {
            try {
                writeOverlayVerificationCache(verificationCache, version, buildNumber,
                        installed.optString("archiveSha256", ""), manifestHash, entries, base);
            } catch (IOException cacheFailure) {
                Log.w("OAgin-Quake4", "QUAKE4_OVERLAY_VALIDATION_CACHE_WRITE_FAILED", cacheFailure);
            }
        }
        return assetsRoot;
    }

    private static File verificationCacheFile(File cacheDirectory, String version) throws IOException {
        if (cacheDirectory == null || !cacheDirectory.isDirectory()) {
            throw new IOException("Quake 4 private cache directory is unavailable.");
        }
        File cacheRoot = checkNoLink(cacheDirectory);
        File oagin = ensureCacheDirectory(cacheRoot, "oagin");
        File verification = ensureCacheDirectory(oagin, "quake4-overlay-verification");
        return resolveInside(verification, version + ".json", false);
    }

    private static File ensureCacheDirectory(File parent, String name) throws IOException {
        File candidate = new File(parent, name).getAbsoluteFile();
        File canonicalParent = checkNoLink(parent);
        File canonical = candidate.getCanonicalFile();
        if (!canonical.getPath().startsWith(canonicalParent.getPath() + File.separator)
                || !candidate.equals(canonical)) {
            throw new IOException("Quake 4 verification cache directory contains an unsafe path.");
        }
        if (!canonical.isDirectory() && !canonical.mkdirs() && !canonical.isDirectory()) {
            throw new IOException("Could not create Quake 4 overlay verification cache directory.");
        }
        return checkNoLink(canonical);
    }

    private static boolean isOverlayVerificationCached(File cacheFile, String version,
                                                         long buildNumber, String archiveSha256,
                                                         String manifestSha256, List<Entry> entries,
                                                         File base) throws IOException {
        if (!cacheFile.isFile()) return false;
        JSONObject cached;
        try {
            cached = readJson(cacheFile, MAX_VERIFICATION_CACHE_BYTES, "Quake 4 overlay verification cache");
        } catch (IOException malformedCache) {
            return false;
        }
        if (cached.optInt("schemaVersion", -1) != VERIFICATION_CACHE_SCHEMA
                || !ENGINE_ID.equals(cached.optString("engineId", ""))
                || !version.equals(cached.optString("version", ""))
                || cached.optLong("buildNumber", -1L) != buildNumber
                || !archiveSha256.equalsIgnoreCase(cached.optString("archiveSha256", ""))
                || !manifestSha256.equalsIgnoreCase(cached.optString("packageManifestSha256", ""))) {
            return false;
        }
        JSONArray inventory = cached.optJSONArray("files");
        if (inventory == null || inventory.length() != entries.size()) return false;
        for (int i = 0; i < entries.size(); i++) {
            Entry expected = entries.get(i);
            JSONObject item = inventory.optJSONObject(i);
            if (item == null || !expected.name.equals(item.optString("path", ""))
                    || !expected.hash.equals(item.optString("sha256", ""))
                    || expected.size != item.optLong("size", -1L)) return false;
            File asset = resolveInside(base, expected.name, false);
            if (!asset.isFile() || asset.length() != expected.size
                    || asset.lastModified() <= 0L
                    || asset.lastModified() != item.optLong("lastModified", -1L)) return false;
        }
        return true;
    }

    private static void writeOverlayVerificationCache(File cacheFile, String version,
                                                       long buildNumber, String archiveSha256,
                                                       String manifestSha256, List<Entry> entries,
                                                       File base) throws IOException {
        JSONObject cached = new JSONObject();
        JSONArray inventory = new JSONArray();
        try {
            cached.put("schemaVersion", VERIFICATION_CACHE_SCHEMA);
            cached.put("engineId", ENGINE_ID);
            cached.put("version", version);
            cached.put("buildNumber", buildNumber);
            cached.put("archiveSha256", archiveSha256);
            cached.put("packageManifestSha256", manifestSha256);
            cached.put("verifiedAt", System.currentTimeMillis());
            for (Entry entry : entries) {
                File asset = resolveInside(base, entry.name, false);
                if (!asset.isFile() || asset.length() != entry.size || asset.lastModified() <= 0L) {
                    throw new IOException("Quake 4 overlay changed while its verification cache was being written: " + entry.name);
                }
                JSONObject item = new JSONObject();
                item.put("path", entry.name);
                item.put("sha256", entry.hash);
                item.put("size", entry.size);
                item.put("lastModified", asset.lastModified());
                inventory.put(item);
            }
            cached.put("files", inventory);
        } catch (JSONException failure) {
            throw new IOException("Could not create the Quake 4 overlay verification cache.", failure);
        }

        File parent = cacheFile.getParentFile();
        File temporary = new File(parent, cacheFile.getName() + ".tmp-" + android.os.SystemClock.elapsedRealtime());
        try {
            try (FileOutputStream output = new FileOutputStream(temporary)) {
                output.write(cached.toString().getBytes(StandardCharsets.UTF_8));
                output.flush();
                output.getFD().sync();
            }
            Files.move(temporary.toPath(), cacheFile.toPath(),
                    StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } catch (java.nio.file.AtomicMoveNotSupportedException unsupported) {
            try {
                Files.move(temporary.toPath(), cacheFile.toPath(), StandardCopyOption.REPLACE_EXISTING);
            } catch (IOException failure) {
                throw new IOException("Could not activate the Quake 4 overlay verification cache.", failure);
            }
        } finally {
            if (temporary.exists() && !temporary.delete()) {
                Log.w("OAgin-Quake4", "Could not remove temporary overlay verification metadata.");
            }
        }
    }
}
