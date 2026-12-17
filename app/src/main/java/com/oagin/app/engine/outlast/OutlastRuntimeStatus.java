package com.oagin.app.engine.outlast;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.os.Build;

import com.oagin.app.cores.EngineCoreInstaller;
import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Fail-closed verifier for the Outlast SDL host and separately installed ARM64 Engine Core. */
public final class OutlastRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;
    public final String coreVersion;

    private OutlastRuntimeStatus(List<String> errors, List<String> notices, String nativeDir, String version) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
        coreVersion = version == null ? "" : version;
    }

    public static OutlastRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new OutlastRuntimeStatus(blockers, warnings, "", "");
        }
        if (Build.VERSION.SDK_INT < OutlastRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("Outlast requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("Outlast requires an arm64-v8a Android device.");
        if (!isActivityAvailable(context)) {
            blockers.add("The OAgin-owned Outlast SDL Activity is missing or is not isolated in :outlast.");
        }

        String nativeDirectory = "";
        String version = "";
        EngineCoreInstaller.InstalledCore core =
                EngineCoreInstaller.readInstalled(context, OutlastRuntimeSpec.ENGINE_ID);
        if (core == null) {
            blockers.add("Outlast Engine Core is not installed. Open the CORES tab to download it.");
        } else {
            version = core.version;
            try {
                CoreFiles files = verifyInstalledCore(context, core);
                nativeDirectory = files.nativeLibraryDirectory.getAbsolutePath();
                if (!files.manifest.optBoolean("androidDeviceSmokeTested", false)) {
                    warnings.add("Physical ARM64 launch, GLES3, audio, touch and suspend/resume tests have not been recorded.");
                }
                JSONObject profiles = files.manifest.optJSONObject("gameDataProfiles");
                JSONObject dlc = profiles == null ? null
                        : profiles.optJSONObject(OutlastRuntimeSpec.WHISTLEBLOWER_GAME_ID);
                if (dlc == null || !dlc.optBoolean("launchActivationVerified", false)) {
                    warnings.add("Whistleblower campaign activation is not verified and remains blocked.");
                }
            } catch (Exception error) {
                blockers.add("Installed Outlast Engine Core failed verification: " + safeMessage(error));
            }
        }
        return new OutlastRuntimeStatus(blockers, warnings, nativeDirectory, version);
    }

    public String summary() {
        return ready ? "Outlast Engine Core " + coreVersion + " verified; device gameplay test pending"
                : "Outlast runtime not ready: " + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static CoreFiles verifyInstalledCore(Context context,
                                                  EngineCoreInstaller.InstalledCore core) throws Exception {
        if (!OutlastRuntimeSpec.ENGINE_ID.equals(core.engineId)
                || !core.version.matches("[0-9]{1,20}")
                || !core.archiveSha256.matches("(?i)[0-9a-f]{64}")
                || !OutlastRuntimeSpec.ENGINE_ID.equals(core.metadata.optString("engineId", ""))
                || !core.version.equals(core.metadata.optString("version", ""))
                || core.metadata.optLong("buildNumber", -1L) != Long.parseLong(core.version)
                || !"arm64-v8a".equals(core.metadata.optString("abi", ""))
                || !core.metadata.optBoolean("native16kAligned", false)) {
            throw new IOException("Active Outlast Core identity, ABI, alignment or archive checksum is invalid.");
        }

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File engineRoot = new File(filesRoot,
                "oagin/engine-cores/" + OutlastRuntimeSpec.ENGINE_ID).getCanonicalFile();
        requireInside(filesRoot, engineRoot, "Outlast Core installation root");
        File versionRoot = core.versionDirectory.getCanonicalFile();
        requireInside(engineRoot, versionRoot, "Outlast Core version directory");
        File payload = resolveInside(versionRoot, "payload");
        if (!payload.isDirectory()) throw new IOException("Outlast Core payload directory is missing.");

        String manifestRelative = core.metadata.optString("runtimeManifest", "");
        File manifestFile = resolveInside(payload, manifestRelative);
        JSONObject manifest = readJson(manifestFile, 2 * 1024 * 1024);
        verifyManifest(manifest);

        JSONArray libraries = core.metadata.optJSONArray("libraries");
        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        if (libraries == null || libraries.length() != OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()
                || manifestHashes == null
                || manifestHashes.length() != OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            throw new IOException("Outlast Core installed native-library inventory is incomplete.");
        }

        Set<String> seen = new HashSet<>();
        File nativeDirectory = null;
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null) throw new IOException("Outlast Core installed library entry is invalid.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "");
            if (!OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.contains(name)
                    || !seen.add(name)
                    || !expectedHash.matches("(?i)[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("Outlast Core library metadata does not match the runtime manifest: " + name);
            }

            File library = resolveInside(payload, relative);
            if (!library.isFile() || library.length() <= 0L
                    || !NativeElfInspector.isAarch64Elf(library)) {
                throw new IOException("Outlast Core library is missing or is not ELF64/AArch64: " + name);
            }
            if (!expectedHash.equalsIgnoreCase(sha256(library))) {
                throw new IOException("Outlast Core library SHA-256 mismatch: " + name);
            }
            File parent = library.getParentFile().getCanonicalFile();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("Outlast Core libraries are not in the same native directory.");
            }
        }

        if (!seen.equals(new HashSet<>(OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) || nativeDirectory == null) {
            throw new IOException("Outlast Core does not contain its exact required native-library set.");
        }
        // The metadata must respect DT_NEEDED order so SDL2 is loaded before libmain.so.
        if (!"libSDL2.so".equals(libraries.optJSONObject(0).optString("name", ""))
                || !"libmain.so".equals(libraries.optJSONObject(1).optString("name", ""))) {
            throw new IOException("Outlast Core load order is invalid; SDL2 must load before libmain.so.");
        }
        return new CoreFiles(manifest, nativeDirectory);
    }

    private static void verifyManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !OutlastRuntimeSpec.ENGINE_ID.equals(manifest.optString("engine", ""))
                || !OutlastRuntimeSpec.REQUIRED_UPSTREAM_COMMIT.equals(manifest.optString("upstreamCommit", ""))) {
            throw new IOException("Outlast Core source provenance or manifest schema is unsupported.");
        }
        if (!manifest.optBoolean("sourceTreeImported", false)
                || !manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !OutlastRuntimeSpec.REQUIRED_NDK.equals(manifest.optString("nativeBuildNdkVersion", ""))
                || !manifest.optBoolean("oaginNetworkPolicyCompiledOut", false)) {
            throw new IOException("Outlast Core ARM64 build, source or offline policy attestation is incomplete.");
        }
        if (manifest.optBoolean("networkingSupported", true)
                || manifest.optBoolean("multiplayerSupported", true)
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("Outlast Core violates the offline and user-owned game-data policy.");
        }
        // Do not copy upstream's app-wide android:allowNativeHeapPointerTagging=false.
        // Launch stays blocked until a safe process-scoped security review is committed.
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
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            throw new IOException("Outlast Core manifest SHA-256 inventory is incomplete.");
        }
        for (String name : OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            if (!hashes.optString(name, "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Outlast Core manifest has an invalid SHA-256 for " + name);
            }
        }
    }

    private static boolean sameInventory(JSONArray array) {
        if (array == null || array.length() != OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) {
            if (!actual.add(array.optString(i, ""))) return false;
        }
        return actual.equals(new HashSet<>(OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, OutlastRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            Class<?> activity = Class.forName(OutlastRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            String expectedProcess = context.getPackageName() + OutlastRuntimeSpec.PROCESS_SUFFIX;
            return Activity.class.isAssignableFrom(activity)
                    && info.enabled && !info.exported && expectedProcess.equals(info.processName);
        } catch (Exception error) {
            return false;
        }
    }

    private static JSONObject readJson(File file, long maxBytes) throws IOException {
        if (!file.isFile() || file.length() <= 0L || file.length() > maxBytes) {
            throw new IOException("Outlast Core metadata is missing or exceeds its size limit.");
        }
        try (InputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (org.json.JSONException error) {
            throw new IOException("Outlast Core metadata is invalid JSON.", error);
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
        if (java.nio.file.Files.isSymbolicLink(candidate.toPath())) {
            throw new IOException("Outlast Core symbolic links are not allowed.");
        }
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

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[64 * 1024];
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

    private static String safeMessage(Exception error) {
        String message = error.getMessage();
        if (message == null || message.trim().isEmpty()) message = error.getClass().getSimpleName();
        return message.replace('\n', ' ').replace('\r', ' ').trim();
    }

    private static final class CoreFiles {
        final JSONObject manifest;
        final File nativeLibraryDirectory;
        CoreFiles(JSONObject manifest, File nativeDirectory) {
            this.manifest = manifest;
            this.nativeLibraryDirectory = nativeDirectory;
        }
    }
}
