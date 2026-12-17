package com.oagin.outlast;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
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
 * Loads the verified Outlast ARM64 Engine Core in the isolated :outlast process.
 * The APK owns the stable SDL Activity/JNI bridge; the versioned native libraries
 * and runtime manifest are installed under app-private Engine Core storage.
 */
public final class OutlastCoreLoader {
    private static final String ENGINE_ID = "outlast";
    private static final String UPSTREAM_COMMIT = "92f2795cac9b265b83dd58441b2623380ec7436d";
    private static final Set<String> REQUIRED_LIBRARIES = new LinkedHashSet<>(
            Arrays.asList("libSDL2.so", "libmain.so"));
    private static final Map<String, String> LOADED_LIBRARY_HASHES = new HashMap<>();

    private OutlastCoreLoader() { }

    public static synchronized LoadedCore load(Context context) throws IOException {
        if (context == null) throw new IOException("Outlast application context is missing.");

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File engineRoot = new File(filesRoot, "oagin/engine-cores/" + ENGINE_ID).getCanonicalFile();
        requireInside(filesRoot, engineRoot, "Outlast Core root");
        if (!engineRoot.isDirectory()) {
            throw new IOException("Outlast Engine Core is not installed. Open the CORES tab to download it.");
        }

        JSONObject active = readJson(resolveInside(engineRoot, "active-core.json"), 64 * 1024);
        String version = active.optString("version", "");
        long buildNumber = active.optLong("buildNumber", -1L);
        if (!ENGINE_ID.equals(active.optString("engineId", ""))
                || !version.matches("[0-9]{1,20}")
                || buildNumber <= 0 || !version.equals(Long.toString(buildNumber))) {
            throw new IOException("Active Outlast Core pointer is invalid.");
        }

        File versionRoot = resolveInside(engineRoot, version);
        JSONObject installed = readJson(resolveInside(versionRoot, "installed-core.json"), 1024 * 1024);
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || installed.optLong("buildNumber", -1L) != buildNumber
                || !"arm64-v8a".equals(installed.optString("abi", ""))
                || !installed.optBoolean("native16kAligned", false)) {
            throw new IOException("Installed Outlast Core identity, ABI or 16 KB attestation is invalid.");
        }

        File payload = resolveInside(versionRoot, "payload");
        if (!payload.isDirectory()) throw new IOException("Installed Outlast Core payload is missing.");
        File manifestFile = resolveInside(payload, installed.optString("runtimeManifest", ""));
        JSONObject manifest = readJson(manifestFile, 2 * 1024 * 1024);
        validateManifest(manifest);

        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        JSONArray libraryEntries = installed.optJSONArray("libraries");
        if (manifestHashes == null || manifestHashes.length() != REQUIRED_LIBRARIES.size()
                || libraryEntries == null || libraryEntries.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("Outlast Core native-library inventory is incomplete.");
        }

        Map<String, File> libraries = new LinkedHashMap<>();
        Map<String, String> hashes = new LinkedHashMap<>();
        String nativeDirectory = null;
        for (int i = 0; i < libraryEntries.length(); i++) {
            JSONObject item = libraryEntries.optJSONObject(i);
            if (item == null) throw new IOException("Outlast Core installed library metadata is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            if (!REQUIRED_LIBRARIES.contains(name) || libraries.containsKey(name)
                    || !expectedHash.matches("[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("Outlast Core library entry is invalid: " + name);
            }

            File library = resolveInside(payload, relative);
            if (!library.isFile() || library.length() <= 0L || !isArm64Elf(library)) {
                throw new IOException("Outlast Core library is missing or is not ELF64/AArch64: " + name);
            }
            String actualHash = sha256(library);
            if (!expectedHash.equals(actualHash)) {
                throw new IOException("Outlast Core SHA-256 mismatch: " + name);
            }
            String parent = library.getParentFile().getCanonicalPath();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("Outlast Core libraries are not in one native directory.");
            }

            String previous = LOADED_LIBRARY_HASHES.get(name);
            if (previous != null && !previous.equals(actualHash)) {
                throw new IOException("A different " + name + " is already loaded. Force-stop OAgin before updating Outlast.");
            }
            libraries.put(name, library);
            hashes.put(name, actualHash);
        }

        if (!libraries.keySet().equals(REQUIRED_LIBRARIES) || nativeDirectory == null) {
            throw new IOException("Outlast Core does not contain its exact required native-library inventory.");
        }
        // libmain.so has DT_NEEDED=libSDL2.so. Installer metadata must be dependency ordered.
        if (!"libSDL2.so".equals(libraryEntries.optJSONObject(0).optString("name", ""))
                || !"libmain.so".equals(libraryEntries.optJSONObject(1).optString("name", ""))) {
            throw new IOException("Outlast Core load order is invalid; SDL2 must load before libmain.so.");
        }

        // All files are validated before mapping any of them into this process.
        for (String name : REQUIRED_LIBRARIES) {
            if (LOADED_LIBRARY_HASHES.containsKey(name)) continue;
            try {
                System.load(libraries.get(name).getAbsolutePath());
                LOADED_LIBRARY_HASHES.put(name, hashes.get(name));
            } catch (UnsatisfiedLinkError error) {
                throw new IOException("Android could not load Outlast Core library " + name
                        + ": " + safeMessage(error.getMessage()), error);
            }
        }
        return new LoadedCore(version, new File(nativeDirectory), libraries.get("libmain.so"));
    }

    private static void validateManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !ENGINE_ID.equals(manifest.optString("engine", ""))
                || !UPSTREAM_COMMIT.equals(manifest.optString("upstreamCommit", ""))) {
            throw new IOException("Outlast Core source provenance or manifest schema is unsupported.");
        }
        if (!manifest.optBoolean("sourceTreeImported", false)
                || !manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !"27.3.13750724".equals(manifest.optString("nativeBuildNdkVersion", ""))
                || !manifest.optBoolean("oaginNetworkPolicyCompiledOut", false)
                || manifest.optBoolean("networkingSupported", true)
                || manifest.optBoolean("multiplayerSupported", true)
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("Outlast Core native provenance or offline/user-owned-data policy is incomplete.");
        }
        // Do not copy upstream's app-wide android:allowNativeHeapPointerTagging=false.
        // Launch stays fail-closed until a process-scoped security review is recorded.
        if (manifest.optBoolean("nativeHeapPointerTaggingSecurityReviewRequired", true)) {
            throw new IOException("Outlast launch is blocked pending a reviewed process-scoped native heap pointer-tagging solution.");
        }
        if (manifest.optBoolean("guestElfLoaderSecurityReviewRequired", true)) {
            throw new IOException("Outlast launch is blocked pending the guest ELF loader address-space and W^X security review.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                || !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"))) {
            throw new IOException("Outlast Core manifest has an unexpected native-library inventory.");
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

    private static JSONObject readJson(File file, long maxBytes) throws IOException {
        if (!file.isFile() || file.length() <= 0L || file.length() > maxBytes) {
            throw new IOException("Outlast Core metadata is missing or exceeds its size limit.");
        }
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        } catch (org.json.JSONException error) {
            throw new IOException("Outlast Core metadata contains invalid JSON.", error);
        }
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("Outlast Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Outlast Core contains a path traversal component.");
            }
        }
        File candidate = new File(root, relative);
        if (Files.isSymbolicLink(candidate.toPath())) throw new IOException("Outlast Core symlink paths are not accepted.");
        File canonicalRoot = root.getCanonicalFile();
        File resolved = candidate.getCanonicalFile();
        requireInside(canonicalRoot, resolved, "Outlast Core path");
        return resolved;
    }

    private static void requireInside(File root, File child, String label) throws IOException {
        String base = root.getCanonicalPath() + File.separator;
        String path = child.getCanonicalPath();
        if (!path.startsWith(base)) throw new IOException(label + " escaped app-private Core storage.");
    }

    private static boolean isArm64Elf(File file) throws IOException {
        try (FileInputStream input = new FileInputStream(file)) {
            byte[] header = new byte[20];
            if (input.read(header) != header.length) return false;
            return header[0] == 0x7f && header[1] == 'E' && header[2] == 'L' && header[3] == 'F'
                    && header[4] == 2 && header[5] == 1
                    && (header[18] & 0xff) == 183 && header[19] == 0;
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
            StringBuilder result = new StringBuilder(64);
            for (byte value : digest.digest()) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (java.security.NoSuchAlgorithmException error) {
            throw new IOException("SHA-256 is unavailable.", error);
        }
    }

    private static String safeMessage(String value) {
        if (value == null || value.trim().isEmpty()) return "native loader returned no details";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    public static final class LoadedCore {
        public final String version;
        public final File nativeLibraryDirectory;
        public final File engineLibrary;
        LoadedCore(String version, File nativeDirectory, File engine) {
            this.version = version;
            this.nativeLibraryDirectory = nativeDirectory;
            this.engineLibrary = engine;
        }
    }
}
