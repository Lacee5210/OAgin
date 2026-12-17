package com.oagin.app.engine.doom3bfg;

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
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Verifies the Java host plus the separately installed DOOM 3 BFG Engine Core.
 * The BFG native libraries and provenance manifest are never read from the APK.
 */
public final class Doom3BfgRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;
    public final String coreVersion;

    private Doom3BfgRuntimeStatus(List<String> errors, List<String> notices,
                                  String nativeDir, String version) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
        coreVersion = version == null ? "" : version;
    }

    public static Doom3BfgRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new Doom3BfgRuntimeStatus(blockers, warnings, "", "");
        }
        if (Build.VERSION.SDK_INT < Doom3BfgRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("DOOM 3 BFG requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("DOOM 3 BFG requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) {
            blockers.add("The OAgin-owned BFG Activity/JNI host is missing or is not isolated in :doom3bfg.");
        }

        String nativeDirectory = "";
        String coreVersion = "";
        EngineCoreInstaller.InstalledCore core =
                EngineCoreInstaller.readInstalled(context, Doom3BfgRuntimeSpec.ENGINE_ID);
        if (core == null) {
            blockers.add("DOOM 3 BFG Engine Core is not installed. Open the CORES tab to download it.");
        } else {
            coreVersion = core.version;
            try {
                CoreFiles files = verifyInstalledCore(context, core);
                nativeDirectory = files.nativeLibraryDirectory.getAbsolutePath();
                if (!files.manifest.optBoolean("androidDeviceSmokeTested", false)) {
                    warnings.add("Physical ARM64 launch, GLES3, audio, touch and suspend/resume smoke testing has not been recorded.");
                }
            } catch (Exception error) {
                blockers.add("Installed DOOM 3 BFG Core failed verification: " + safeMessage(error));
            }
        }

        return new Doom3BfgRuntimeStatus(blockers, warnings, nativeDirectory, coreVersion);
    }

    public String summary() {
        return ready ? "DOOM 3 BFG Engine Core " + coreVersion + " verified"
                : "DOOM 3 BFG runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static CoreFiles verifyInstalledCore(Context context,
                                                  EngineCoreInstaller.InstalledCore core) throws Exception {
        if (!Doom3BfgRuntimeSpec.ENGINE_ID.equals(core.engineId)
                || !core.version.matches("[0-9]{1,20}")
                || !core.archiveSha256.matches("(?i)[0-9a-f]{64}")
                || !Doom3BfgRuntimeSpec.ENGINE_ID.equals(core.metadata.optString("engineId", ""))
                || !core.version.equals(core.metadata.optString("version", ""))
                || !"arm64-v8a".equals(core.metadata.optString("abi", ""))
                || !core.metadata.optBoolean("native16kAligned", false)
                || core.metadata.optLong("buildNumber", -1L) != Long.parseLong(core.version)) {
            throw new IOException("Active Core identity, ABI, alignment or archive checksum is invalid.");
        }

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File engineRoot = new File(filesRoot,
                "oagin/engine-cores/" + Doom3BfgRuntimeSpec.ENGINE_ID).getCanonicalFile();
        requireInside(filesRoot, engineRoot, "Core installation root");
        File versionRoot = core.versionDirectory.getCanonicalFile();
        requireInside(engineRoot, versionRoot, "Core version directory");
        File payload = resolveInside(versionRoot, "payload");
        if (!payload.isDirectory()) throw new IOException("Core payload directory is missing.");

        String manifestRelative = core.metadata.optString("runtimeManifest", "");
        File manifestFile = resolveInside(payload, manifestRelative);
        JSONObject manifest = readJson(manifestFile, 2 * 1024 * 1024);
        verifyManifest(manifest);

        JSONArray libraries = core.metadata.optJSONArray("libraries");
        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        if (libraries == null || libraries.length() != Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()
                || manifestHashes == null) {
            throw new IOException("Core installed native-library inventory is incomplete.");
        }

        Set<String> seen = new HashSet<>();
        File engineLibrary = null;
        File nativeDirectory = null;
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null) throw new IOException("Core library metadata entry is invalid.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "");
            if (!Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.contains(name)
                    || !seen.add(name)
                    || !expectedHash.matches("(?i)[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("Core library metadata does not match the BFG manifest: " + name);
            }

            File library = resolveInside(payload, relative);
            if (!library.isFile() || library.length() <= 0L
                    || !NativeElfInspector.isAarch64Elf(library)) {
                throw new IOException("Core library is missing or is not ELF64/AArch64: " + name);
            }
            if (!expectedHash.equalsIgnoreCase(sha256(library))) {
                throw new IOException("Core library SHA-256 mismatch: " + name);
            }

            File parent = library.getParentFile().getCanonicalFile();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("BFG Core libraries are not in the same native directory.");
            }
            if ("libRBDoom3BFG.so".equals(name)) engineLibrary = library;
        }

        if (!seen.equals(new HashSet<>(Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES))) {
            throw new IOException("Installed BFG Core does not contain its exact required native-library set.");
        }
        if (engineLibrary == null || nativeDirectory == null) {
            throw new IOException("Installed BFG Core is missing its engine entry point.");
        }
        return new CoreFiles(manifest, engineLibrary, nativeDirectory);
    }

    private static void verifyManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1) {
            throw new IOException("BFG Core provenance schema is unsupported.");
        }
        String upstreamVersion = manifest.optString("upstreamVersion",
                manifest.optString("upstreamBfgVersion", ""));
        if (!"1.4.0".equals(upstreamVersion)) {
            throw new IOException("BFG Core source version differs from the reviewed RBDoom3BFG 1.4.0 tree.");
        }
        if (!"com.oagin.doom3bfg.runtime".equals(manifest.optString("q3eJniPackage", ""))
                || !manifest.optBoolean("q3eJniNamespaceRelocated", false)) {
            throw new IOException("BFG Core JNI exports are not relocated to the OAgin-owned package.");
        }
        if (!manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !manifest.optBoolean("nativeSonameInventoryVerified", false)) {
            throw new IOException("BFG Core native build, SONAME or 16 KB alignment is not attested.");
        }
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersion", ""))) {
            throw new IOException("BFG Core ABI or verified NDK version is unexpected.");
        }
        if (manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("Commercial DOOM 3 BFG game data must not be bundled.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                || !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"))) {
            throw new IOException("BFG Core expected/packaged native-library inventory is incomplete.");
        }
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            throw new IOException("BFG Core native SHA-256 inventory is incomplete.");
        }
        for (String name : Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            if (!hashes.optString(name, "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("BFG Core manifest has an invalid hash for " + name);
            }
        }
    }

    private static boolean sameInventory(JSONArray array) {
        if (array == null || array.length() != Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) {
            if (!actual.add(array.optString(i, ""))) return false;
        }
        return actual.equals(new HashSet<>(Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> activityClass = Class.forName(Doom3BfgRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            Class<?> jniClass = Class.forName("com.oagin.doom3bfg.runtime.Q3EJNI", false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(activityClass) || jniClass.getDeclaredMethods().length < 20) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, Doom3BfgRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + Doom3BfgRuntimeSpec.PROCESS_SUFFIX).equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException error) {
            return false;
        }
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("BFG Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("BFG Core contains a path traversal component.");
            }
        }
        File canonicalRoot = root.getCanonicalFile();
        File resolved = new File(canonicalRoot, relative).getCanonicalFile();
        requireInside(canonicalRoot, resolved, "BFG Core file");
        return resolved;
    }

    private static void requireInside(File root, File child, String label) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!child.getCanonicalPath().startsWith(prefix)) {
            throw new IOException(label + " escapes its private Core directory.");
        }
    }

    private static JSONObject readJson(File file, int maximumBytes) throws IOException {
        if (!file.isFile() || file.length() <= 0L || file.length() > maximumBytes) {
            throw new IOException("BFG Core metadata is missing or exceeds its size limit.");
        }
        try (InputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count <= 0) continue;
                if (output.size() > maximumBytes - count) {
                    throw new IOException("BFG Core metadata exceeds its size limit.");
                }
                output.write(buffer, 0, count);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (org.json.JSONException error) {
            throw new IOException("BFG Core metadata is not valid JSON.", error);
        }
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (IOException error) {
            throw error;
        } catch (Exception error) {
            throw new IOException("SHA-256 is unavailable for a BFG Core library.", error);
        }
    }

    private static String safeMessage(Throwable error) {
        String message = error.getMessage();
        if (message == null || message.trim().isEmpty()) message = error.getClass().getSimpleName();
        return message.replace('\n', ' ').replace('\r', ' ');
    }

    private static final class CoreFiles {
        final JSONObject manifest;
        final File engineLibrary;
        final File nativeLibraryDirectory;

        CoreFiles(JSONObject manifest, File engineLibrary, File nativeLibraryDirectory) {
            this.manifest = manifest;
            this.engineLibrary = engineLibrary;
            this.nativeLibraryDirectory = nativeLibraryDirectory;
        }
    }
}
