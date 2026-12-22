package com.oagin.app.engine.rtcw;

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
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Fail-closed readiness check for the independently installed RTCW Engine Core. */
public final class RtcwRuntimeStatus {
    private static final String NDK_VERSION = "28.2.13676358";

    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;
    public final String coreVersion;

    private RtcwRuntimeStatus(List<String> errors, List<String> notices, String nativeDir, String version) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
        coreVersion = version == null ? "" : version;
    }

    public static RtcwRuntimeStatus inspect(Context context) {
        List<String> errors = new ArrayList<>();
        List<String> notices = new ArrayList<>();
        if (context == null) {
            errors.add("RTCW application context is not initialized.");
            return new RtcwRuntimeStatus(errors, notices, "", "");
        }
        if (Build.VERSION.SDK_INT < 29) errors.add("RTCW requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) errors.add("RTCW requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) {
            errors.add("RTCW SDL Activity/JNI namespace or isolated :rtcw process is not packaged correctly.");
        }

        EngineCoreInstaller.InstalledCore installed = EngineCoreInstaller.readInstalled(context, RtcwRuntimeSpec.ENGINE_ID);
        if (installed == null) {
            errors.add("RTCW Engine Core is not installed. Open the CORES store and install the Return to Castle Wolfenstein Core.");
            return new RtcwRuntimeStatus(errors, notices, "", "");
        }

        String nativeDirectory = "";
        try {
            nativeDirectory = verifyInstalledCore(context, installed, notices);
        } catch (Exception failure) {
            errors.add("RTCW Engine Core verification failed: " + safeMessage(failure.getMessage()));
        }
        return new RtcwRuntimeStatus(errors, notices, nativeDirectory, installed.version);
    }

    public String summary() {
        return ready ? "Return to Castle Wolfenstein Core " + coreVersion + " verified"
                : "RTCW runtime not ready: " + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(RtcwRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> launch = Class.forName(RtcwRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(launch)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, RtcwRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":rtcw").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException error) {
            return false;
        }
    }

    private static String verifyInstalledCore(Context context, EngineCoreInstaller.InstalledCore core,
                                              List<String> notices) throws Exception {
        if (!RtcwRuntimeSpec.ENGINE_ID.equals(core.engineId)
                || core.buildNumber <= 0L
                || !core.version.equals(Long.toString(core.buildNumber))
                || !("oagin-engine-rtcw-" + core.buildNumber).equals(core.releaseTag)
                || !core.archiveSha256.matches("(?i)[0-9a-f]{64}")) {
            throw new IOException("Installed Core identity, Release tag or archive checksum is invalid.");
        }

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File coreRoot = resolveInside(filesRoot, "oagin/engine-cores/rtcw");
        File versionRoot = core.versionDirectory.getCanonicalFile();
        if (!versionRoot.isDirectory() || Files.isSymbolicLink(versionRoot.toPath())
                || !versionRoot.getPath().startsWith(coreRoot.getPath() + File.separator)) {
            throw new IOException("Installed RTCW Core path is outside app-private storage.");
        }
        JSONObject metadata = core.metadata;
        if (!"arm64-v8a".equals(metadata.optString("abi", ""))
                || !metadata.optBoolean("native16kAligned", false)
                || core.buildNumber != metadata.optLong("buildNumber", -1L)
                || !core.archiveSha256.equalsIgnoreCase(metadata.optString("archiveSha256", ""))) {
            throw new IOException("Installed RTCW Core metadata does not attest ARM64 and 16 KB alignment.");
        }

        File payload = resolveInside(versionRoot, "payload");
        String manifestRelative = metadata.optString("runtimeManifest", "");
        JSONObject manifest = readJson(resolveInside(payload, manifestRelative), 2 * 1024 * 1024);
        validateManifest(manifest);

        JSONArray entries = metadata.optJSONArray("libraries");
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (entries == null || hashes == null || entries.length() != RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()
                || hashes.length() != RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            throw new IOException("RTCW Core native-library inventory is incomplete.");
        }

        Set<String> seen = new HashSet<>();
        String nativeDirectory = null;
        for (int i = 0; i < entries.length(); i++) {
            JSONObject item = entries.optJSONObject(i);
            if (item == null) throw new IOException("RTCW installed library entry is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expected = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            if (!RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.contains(name) || !seen.add(name)
                    || !expected.matches("[0-9a-f]{64}")
                    || !expected.equalsIgnoreCase(hashes.optString(name, ""))) {
                throw new IOException("RTCW installed library metadata is invalid: " + name);
            }
            File library = resolveInside(payload, relative);
            if (!library.isFile() || Files.isSymbolicLink(library.toPath()) || library.length() <= 0L
                    || !NativeElfInspector.isAarch64Elf(library)) {
                throw new IOException("RTCW native library is missing, unsafe or not ELF64/AArch64: " + name);
            }
            if (!expected.equals(sha256(library))) throw new IOException("RTCW native library SHA-256 mismatch: " + name);
            String parent = library.getParentFile().getCanonicalPath();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("RTCW native libraries must share one Core directory.");
            }
        }
        if (!seen.equals(new HashSet<>(RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES))) {
            throw new IOException("RTCW Core does not contain the exact required native-library set.");
        }
        if (!manifest.optBoolean("nativeDeviceSmokeTested", false)) {
            notices.add("RTCW native build is structurally verified; physical-device gameplay/audio/input testing is still pending.");
        }
        return nativeDirectory == null ? "" : nativeDirectory;
    }

    private static void validateManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !RtcwRuntimeSpec.ENGINE_ID.equals(manifest.optString("engineId", ""))
                || !RtcwRuntimeSpec.SOURCE_COMMIT.equals(manifest.optString("upstreamCommit", ""))
                || !RtcwRuntimeSpec.IORTCW_COMMIT.equals(manifest.optString("iortcwCommit", ""))
                || !RtcwRuntimeSpec.SDL_COMMIT.equals(manifest.optString("sdlCommit", ""))
                || !RtcwRuntimeSpec.GL4ES_COMMIT.equals(manifest.optString("gl4esCommit", ""))
                || !("3drtcw:" + RtcwRuntimeSpec.SOURCE_COMMIT).equals(manifest.optString("sourceRevision", ""))) {
            throw new IOException("RTCW pinned source provenance does not match.");
        }
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !NDK_VERSION.equals(manifest.optString("nativeBuildNdkVersion", ""))
                || !manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !manifest.optBoolean("nativeLibrariesPackagedVerified", false)
                || !manifest.optBoolean("nativeCorePackage", false)
                || !"POSIX-USTAR".equals(manifest.optString("nativeCorePackageFormat", ""))
                || manifest.optBoolean("nativeCorePackageIncludesGameData", true)
                || !manifest.optBoolean("androidApi29BuildVerified", false)
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("RTCW Core ARM64/NDK/16 KB provenance is incomplete or unsafe.");
        }
        if (!"libRTCWSL.so".equals(manifest.optString("sdlSoname", ""))
                || !"RTCWSL".equals(manifest.optString("sdlLoadLibraryName", ""))
                || !"com.oagin.rtcw.sdl".equals(manifest.optString("sdlJavaPackage", ""))
                || !manifest.optBoolean("androidActivityImported", false)
                || !manifest.optBoolean("androidSdlHostVerified", false)
                || !"com.oagin.rtcw.sdl".equals(manifest.optString("androidSdlJavaPackageVerified", ""))) {
            throw new IOException("RTCW SDL2/JNI namespace or Android host integration is not attested.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                || !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"))) {
            throw new IOException("RTCW Core manifest has an unexpected native-library inventory.");
        }
    }

    private static boolean sameInventory(JSONArray values) {
        if (values == null || values.length() != RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < values.length(); i++) {
            if (!actual.add(values.optString(i, ""))) return false;
        }
        return actual.equals(new HashSet<>(RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES));
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("RTCW Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("RTCW Core contains a path traversal component.");
            }
        }
        File canonicalRoot = root.getCanonicalFile();
        File resolved = new File(canonicalRoot, relative).getCanonicalFile();
        if (!resolved.getPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("RTCW Core path escapes its app-private storage.");
        }
        return resolved;
    }

    private static JSONObject readJson(File file, int maximumBytes) throws IOException {
        if (!file.isFile() || Files.isSymbolicLink(file.toPath())
                || file.length() <= 0L || file.length() > maximumBytes) {
            throw new IOException("RTCW Core metadata is missing, unsafe or too large.");
        }
        try (InputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count <= 0) continue;
                if (output.size() > maximumBytes - count) throw new IOException("RTCW Core metadata exceeds its size limit.");
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        } catch (org.json.JSONException error) {
            throw new IOException("RTCW Core metadata is not valid JSON.", error);
        }
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            }
            StringBuilder result = new StringBuilder(64);
            for (byte value : digest.digest()) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (Exception error) {
            if (error instanceof IOException) throw (IOException) error;
            throw new IOException("Could not verify RTCW Core library SHA-256.", error);
        }
    }

    private static String safeMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown verification error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}