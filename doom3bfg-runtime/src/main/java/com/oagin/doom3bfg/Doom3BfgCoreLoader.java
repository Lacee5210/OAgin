package com.oagin.doom3bfg;

import android.content.Context;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Loads the installed DOOM 3 BFG Engine Core inside the isolated :doom3bfg process.
 *
 * The Core Store installs and verifies the package in app-private storage. This
 * host-side loader deliberately has no dependency on the app module, because
 * Android native libraries must be mapped in the process that uses the JNI API.
 */
public final class Doom3BfgCoreLoader {
    public static final String ENGINE_ID = "doom3bfg";

    private static final Set<String> REQUIRED_LIBRARIES = new LinkedHashSet<>(Arrays.asList(
            "libc++_shared.so",
            "libq3eloader.so",
            "libRBDoom3BFG.so"
    ));
    private static final Map<String, String> LOADED_LIBRARY_HASHES = new HashMap<>();
    private static String loadedVersion;
    private static final int MAX_HASH_CACHE_BYTES = 512 * 1024;

    private Doom3BfgCoreLoader() { }

    public static synchronized LoadedCore load(Context context) throws IOException {
        if (context == null) throw new IOException("DOOM 3 BFG application context is missing.");

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File coreRoot = new File(filesRoot, "oagin/engine-cores/" + ENGINE_ID).getCanonicalFile();
        if (!coreRoot.getPath().startsWith(filesRoot.getPath() + File.separator)
                || !coreRoot.isDirectory()) {
            throw new IOException("DOOM 3 BFG Engine Core is not installed in app-private storage.");
        }
        File activeFile = child(coreRoot, "active-core.json");
        JSONObject active = readJson(activeFile, 64 * 1024);
        String version = active.optString("version", "");
        long activeBuild = active.optLong("buildNumber", -1L);
        if (!ENGINE_ID.equals(active.optString("engineId", ""))
                || !version.matches("[0-9]{1,20}")
                || activeBuild <= 0L || !version.equals(Long.toString(activeBuild))) {
            throw new IOException("DOOM 3 BFG active Core pointer is invalid.");
        }
        if (loadedVersion != null && !loadedVersion.equals(version)) {
            throw new IOException("A newer DOOM 3 BFG Core is installed. Restart OAgin to activate it.");
        }

        File versionRoot = child(coreRoot, version);
        JSONObject installed = readJson(child(versionRoot, "installed-core.json"));
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || activeBuild != installed.optLong("buildNumber", -1L)
                || !"arm64-v8a".equals(installed.optString("abi", ""))
                || !installed.optBoolean("native16kAligned", false)) {
            throw new IOException("Installed DOOM 3 BFG Core metadata does not match the active version.");
        }

        File payload = child(versionRoot, "payload");
        if (!payload.isDirectory()) throw new IOException("DOOM 3 BFG Core payload directory is missing.");
        String manifestRelative = installed.optString("runtimeManifest", "");
        File manifestFile = resolveInside(payload, manifestRelative);
        JSONObject manifest = readJson(manifestFile, 2 * 1024 * 1024);
        validateManifest(manifest);

        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        JSONArray libraryEntries = installed.optJSONArray("libraries");
        if (manifestHashes == null || libraryEntries == null
                || libraryEntries.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("DOOM 3 BFG Core native-library inventory is incomplete.");
        }

        Map<String, File> libraries = new LinkedHashMap<>();
        String nativeDirectory = null;
        for (int i = 0; i < libraryEntries.length(); i++) {
            JSONObject item = libraryEntries.optJSONObject(i);
            if (item == null) throw new IOException("DOOM 3 BFG Core library metadata is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            if (!REQUIRED_LIBRARIES.contains(name) || libraries.containsKey(name)
                    || !expectedHash.matches("[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("DOOM 3 BFG Core library entry is invalid: " + name);
            }

            File library = resolveInside(payload, relative);
            if (!library.isFile() || library.length() <= 0L) {
                throw new IOException("DOOM 3 BFG Core library is missing: " + name);
            }
            String actualHash = verifyCachedLibraryHash(context, library, expectedHash);
            if (!expectedHash.equals(actualHash)) {
                throw new IOException("DOOM 3 BFG Core library checksum mismatch: " + name);
            }
            String parent = library.getParentFile().getCanonicalPath();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("DOOM 3 BFG Core libraries are not in one native directory.");
            }

            String previouslyLoaded = LOADED_LIBRARY_HASHES.get(name);
            if (previouslyLoaded != null) {
                if (!previouslyLoaded.equals(actualHash)) {
                    throw new IOException("A different " + name + " is already loaded. Restart OAgin before updating the Core.");
                }
            } else {
                try {
                    // installed-core.json is written in dependency order by CoreInstaller.
                    System.load(library.getAbsolutePath());
                    LOADED_LIBRARY_HASHES.put(name, actualHash);
                } catch (UnsatisfiedLinkError error) {
                    throw new IOException("Android could not load DOOM 3 BFG Core library "
                            + name + ": " + safeMessage(error.getMessage()), error);
                }
            }
            libraries.put(name, library);
        }

        if (!libraries.keySet().equals(REQUIRED_LIBRARIES)) {
            throw new IOException("DOOM 3 BFG Core does not contain the exact required native-library set.");
        }
        loadedVersion = version;
        File engine = libraries.get("libRBDoom3BFG.so");
        if (engine == null || nativeDirectory == null) {
            throw new IOException("DOOM 3 BFG Core is missing its engine entry point.");
        }

        return new LoadedCore(version, engine, new File(nativeDirectory));
    }

    private static String verifyCachedLibraryHash(Context context, File library,
                                                  String expectedHash) throws IOException {
        File canonical = library.getCanonicalFile();
        if (!library.getAbsoluteFile().equals(canonical) || !canonical.isFile()
                || canonical.length() <= 0L) {
            throw new IOException("DOOM 3 BFG Core library has an unsafe path or invalid size: " + library.getName());
        }
        long size = canonical.length();
        long modified = canonical.lastModified();
        File cacheFile = null;
        JSONObject root = new JSONObject();
        try {
            cacheFile = hashCacheFile(context);
            root = readHashCache(cacheFile);
        } catch (IOException cacheUnavailable) {
            Log.w("OAgin-BFG", "BFG Core hash cache is unavailable; verifying the native library directly.", cacheUnavailable);
        }
        JSONObject entries = root.optJSONObject("files");
        JSONObject previous = entries == null ? null : entries.optJSONObject(canonical.getAbsolutePath());
        if (modified > 0L && previous != null
                && size == previous.optLong("size", -1L)
                && modified == previous.optLong("lastModified", -1L)
                && expectedHash.equalsIgnoreCase(previous.optString("sha256", ""))) {
            Log.i("OAgin-BFG", "BFG_CORE_HASH_CACHE_HIT library=" + canonical.getName());
            return expectedHash;
        }

        String actualHash = sha256(canonical);
        if (!expectedHash.equalsIgnoreCase(actualHash)) {
            throw new IOException("DOOM 3 BFG Core library checksum mismatch: " + canonical.getName());
        }
        Log.i("OAgin-BFG", "BFG_CORE_HASH_CACHE_MISS library=" + canonical.getName());
        if (modified <= 0L || cacheFile == null) return actualHash;
        try {
            if (entries == null) entries = new JSONObject();
            JSONObject value = new JSONObject();
            value.put("size", size);
            value.put("lastModified", modified);
            value.put("sha256", expectedHash.toLowerCase(Locale.ROOT));
            entries.put(canonical.getAbsolutePath(), value);
            root.put("schemaVersion", 1);
            root.put("engineId", ENGINE_ID);
            root.put("files", entries);
            writeHashCache(cacheFile, root);
        } catch (org.json.JSONException | IOException cacheFailure) {
            // The library hash has already been checked. Failure to persist the optimization
            // must not prevent a verified Core from starting.
            Log.w("OAgin-BFG", "Could not persist BFG Core hash verification cache.", cacheFailure);
        }
        return actualHash;
    }

    private static File hashCacheFile(Context context) throws IOException {
        if (context == null || context.getCacheDir() == null) {
            throw new IOException("DOOM 3 BFG private cache directory is unavailable.");
        }
        File cacheRoot = context.getCacheDir().getCanonicalFile();
        if (!context.getCacheDir().getAbsoluteFile().equals(cacheRoot)) {
            throw new IOException("DOOM 3 BFG cache directory contains a symbolic link.");
        }
        File appDirectory = ensureCacheDirectory(cacheRoot, "oagin");
        File verificationDirectory = ensureCacheDirectory(appDirectory, "native-artifact-verification");
        File result = new File(verificationDirectory, "doom3bfg-coreloader.json");
        if (!result.getAbsoluteFile().equals(result.getCanonicalFile())) {
            throw new IOException("DOOM 3 BFG hash-cache file contains a symbolic link.");
        }
        return result;
    }

    private static File ensureCacheDirectory(File parent, String name) throws IOException {
        File absolute = new File(parent, name).getAbsoluteFile();
        File canonical = absolute.getCanonicalFile();
        if (!absolute.equals(canonical)
                || !canonical.getPath().startsWith(parent.getCanonicalPath() + File.separator)) {
            throw new IOException("DOOM 3 BFG hash-cache path is unsafe.");
        }
        if (!canonical.isDirectory() && !canonical.mkdirs() && !canonical.isDirectory()) {
            throw new IOException("Could not create DOOM 3 BFG hash-cache directory.");
        }
        if (Files.isSymbolicLink(canonical.toPath())) {
            throw new IOException("DOOM 3 BFG hash-cache directory is a symbolic link.");
        }
        return canonical;
    }

    private static JSONObject readHashCache(File file) {
        if (!file.isFile() || file.length() <= 0L || file.length() > MAX_HASH_CACHE_BYTES
                || Files.isSymbolicLink(file.toPath())) return new JSONObject();
        try {
            JSONObject value = readJson(file, MAX_HASH_CACHE_BYTES);
            if (value.optInt("schemaVersion", -1) != 1
                    || !ENGINE_ID.equals(value.optString("engineId", ""))
                    || value.optJSONObject("files") == null) return new JSONObject();
            return value;
        } catch (IOException failure) {
            return new JSONObject();
        }
    }

    private static void writeHashCache(File target, JSONObject content) throws IOException {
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
                Log.w("OAgin-BFG", "Could not remove temporary BFG hash-cache metadata.");
            }
        }
    }

    private static void validateManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !"1.4.0".equals(manifest.optString("upstreamVersion",
                        manifest.optString("upstreamBfgVersion", "")))) {
            throw new IOException("DOOM 3 BFG Core provenance version is unsupported.");
        }
        if (!manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !manifest.optBoolean("nativeSonameInventoryVerified", false)
                || !"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersion", ""))
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("DOOM 3 BFG Core native provenance is incomplete or unsafe.");
        }
        if (!manifest.optBoolean("q3eJniNamespaceRelocated", false)
                || !"com.oagin.doom3bfg.runtime".equals(manifest.optString("q3eJniPackage", ""))) {
            throw new IOException("DOOM 3 BFG Core Q3E JNI namespace is not OAgin-isolated.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                || !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"))) {
            throw new IOException("DOOM 3 BFG Core manifest has an unexpected native-library inventory.");
        }
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("DOOM 3 BFG Core manifest has an incomplete SHA-256 inventory.");
        }
        for (String name : REQUIRED_LIBRARIES) {
            if (!hashes.optString(name, "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("DOOM 3 BFG Core manifest has an invalid SHA-256 for " + name);
            }
        }
    }

    private static boolean sameInventory(JSONArray values) {
        if (values == null || values.length() != REQUIRED_LIBRARIES.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < values.length(); i++) {
            if (!actual.add(values.optString(i, ""))) return false;
        }
        return actual.equals(REQUIRED_LIBRARIES);
    }

    private static File child(File root, String name) throws IOException {
        return resolveInside(root, name);
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("DOOM 3 BFG Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("DOOM 3 BFG Core contains a path traversal component.");
            }
        }
        File canonicalRoot = root.getCanonicalFile();
        File resolved = new File(canonicalRoot, relative).getCanonicalFile();
        if (!resolved.getPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("DOOM 3 BFG Core path escapes its private install directory.");
        }
        return resolved;
    }

    private static JSONObject readJson(File file) throws IOException {
        return readJson(file, 1024 * 1024);
    }

    private static JSONObject readJson(File file, int maximumBytes) throws IOException {
        if (!file.isFile() || file.length() <= 0L || file.length() > maximumBytes) {
            throw new IOException("DOOM 3 BFG Core metadata is missing or exceeds its size limit.");
        }
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count <= 0) continue;
                if (output.size() > maximumBytes - count) {
                    throw new IOException("DOOM 3 BFG Core metadata exceeds its size limit.");
                }
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        } catch (org.json.JSONException error) {
            throw new IOException("DOOM 3 BFG Core metadata is not valid JSON.", error);
        }
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (FileInputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count > 0) digest.update(buffer, 0, count);
                }
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) {
                output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            }
            return output.toString();
        } catch (IOException error) {
            throw error;
        } catch (Exception error) {
            throw new IOException("Could not verify a DOOM 3 BFG Core library.", error);
        }
    }

    private static String safeMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown linker error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    public static final class LoadedCore {
        public final String version;
        public final File engineLibrary;
        public final File nativeLibraryDirectory;

        private LoadedCore(String version, File engineLibrary, File nativeLibraryDirectory) {
            this.version = version;
            this.engineLibrary = engineLibrary;
            this.nativeLibraryDirectory = nativeLibraryDirectory;
        }
    }
}
