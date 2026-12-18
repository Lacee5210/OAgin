package com.oagin.app.engine.yamagi;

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
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Verifies the separately installed Yamagi Core before its APK-owned SDL host can launch. */
public final class YamagiRuntimeStatus {
    private static final long MAX_MANIFEST_BYTES = 2L * 1024L * 1024L;

    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;
    public final String[] libraryLoadOrder;
    public final long coreBuildNumber;

    private YamagiRuntimeStatus(List<String> errors, List<String> notices, String nativeDir,
                                List<String> loadOrder, long buildNumber) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
        libraryLoadOrder = loadOrder == null ? new String[0] : loadOrder.toArray(new String[0]);
        coreBuildNumber = buildNumber;
    }

    public static YamagiRuntimeStatus inspect(Context context) {
        List<String> errors = new ArrayList<>();
        List<String> notices = new ArrayList<>();
        List<String> loadOrder = new ArrayList<>();
        if (context == null) {
            errors.add("Android application context is not initialized.");
            return new YamagiRuntimeStatus(errors, notices, "", loadOrder, 0);
        }
        if (Build.VERSION.SDK_INT < 29) errors.add("Yamagi requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) errors.add("Yamagi requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) errors.add("Yamagi SDL Activity/JNI namespace or isolated process is not packaged correctly.");

        EngineCoreInstaller.InstalledCore installed =
                EngineCoreInstaller.readInstalled(context, YamagiRuntimeSpec.ENGINE_ID);
        if (installed == null) {
            errors.add("Yamagi Quake II Core is not installed. Open CORES to download the yamagi Core.");
            return new YamagiRuntimeStatus(errors, notices, "", loadOrder, 0);
        }

        JSONObject manifest = null;
        try {
            manifest = readManifest(installed);
        } catch (IOException failure) {
            errors.add("Yamagi Core provenance manifest is missing or unsafe: " + safeMessage(failure.getMessage()));
        }
        if (manifest == null) {
            if (errors.isEmpty() || !containsPrefix(errors, "Yamagi Core provenance")) {
                errors.add("Yamagi Core runtime provenance manifest is missing or invalid.");
            }
            return new YamagiRuntimeStatus(errors, notices, "", loadOrder, installed.buildNumber);
        }

        if (manifest.optInt("schemaVersion", -1) != 1) errors.add("Yamagi Core provenance schema is unsupported.");
        if (!YamagiRuntimeSpec.ENGINE_ID.equals(manifest.optString("engineId", ""))) {
            errors.add("Yamagi Core engine ID does not match the installed Core.");
        }
        if (!YamagiRuntimeSpec.UPSTREAM_VERSION.equals(manifest.optString("upstreamVersion", ""))) {
            errors.add("Yamagi upstream source version is not the reviewed 8.70 source.");
        }
        if (!YamagiRuntimeSpec.SOURCE_ARCHIVE_SHA256.equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
            errors.add("Yamagi source archive SHA-256 provenance does not match.");
        }
        if (!YamagiRuntimeSpec.SDL_VERSION.equals(manifest.optString("sdlVersion", ""))
                || !YamagiRuntimeSpec.SDL_ARCHIVE_SHA256.equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
            errors.add("Yamagi SDL 2.32.10 source provenance does not match.");
        }
        if (!YamagiRuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                || !YamagiRuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                || !YamagiRuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
            errors.add("Yamagi SDL SONAME, loader name or relocated Java/JNI namespace is incorrect.");
        }
        if (!manifest.optBoolean("sdlJavaJniNamespaceRelocated", false)) errors.add("Yamagi SDL Java/JNI namespace relocation has not been verified.");
        if (!manifest.optBoolean("sourceCmakePatched", false)) errors.add("Yamagi Android CMake integration has not been verified.");
        if (!manifest.optBoolean("androidGles3RendererConfigured", false)) errors.add("Yamagi GLES3 renderer configuration has not been verified.");
        if (!"GLES3".equals(manifest.optString("renderer", ""))) errors.add("Yamagi renderer must be the GLES3 backend.");
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) errors.add("Yamagi Core is not built for arm64-v8a.");
        if (!manifest.optBoolean("nativeBuildCompleted", false)) errors.add("Yamagi Android ARM64 native build has not completed and passed verification.");
        if (!manifest.optBoolean("native16kAligned", false)) errors.add("Yamagi Core libraries have not passed 16 KB ELF segment alignment checks.");
        if (!manifest.optBoolean("androidApi29BuildVerified", false)) errors.add("Yamagi API 29 Android NDK build has not been verified.");
        if (!manifest.optBoolean("nativeLibrariesPackagedVerified", false)) errors.add("Yamagi native libraries are not verified in the Core archive.");
        if (manifest.optBoolean("commercialGameDataBundled", true)) errors.add("Commercial Quake II game data must never be bundled with the runtime.");
        if (manifest.optBoolean("externalModsEnabled", true)) errors.add("External Yamagi mods must remain disabled until their path isolation is verified.");
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            errors.add("Yamagi expected native library inventory is incomplete or incorrect.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            errors.add("Yamagi Core packaged native-library inventory is incomplete.");
        }

        String nativeDirectory = verifyNativeLibraries(installed, manifest, errors, loadOrder);
        if (!manifest.optBoolean("androidDeviceSmokeTested", false)) {
            notices.add("Physical Android GLES3, audio, input and lifecycle smoke testing has not been recorded.");
        }
        return new YamagiRuntimeStatus(errors, notices, nativeDirectory, loadOrder, installed.buildNumber);
    }

    public String summary() {
        return ready ? "Yamagi Quake II Core verified · build #" + coreBuildNumber : "Yamagi runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(YamagiRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(YamagiRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(activity)
                    || !sdl.isAssignableFrom(activity)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, YamagiRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":yamagi").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException e) {
            return false;
        }
    }

    private static JSONObject readManifest(EngineCoreInstaller.InstalledCore installed) throws IOException {
        String relative = installed.metadata.optString("runtimeManifest", "");
        validateRelativePath(relative, "installed runtime manifest path");
        File versionRoot = installed.versionDirectory.getCanonicalFile();
        File payloadCandidate = new File(versionRoot, "payload");
        if (Files.isSymbolicLink(payloadCandidate.toPath())) {
            throw new IOException("Installed Core payload cannot be a symbolic link.");
        }
        File payload = payloadCandidate.getCanonicalFile();
        if (!payload.getPath().startsWith(versionRoot.getPath() + File.separator) || !payload.isDirectory()) {
            throw new IOException("Installed Core payload directory is missing or unsafe.");
        }
        File manifestCandidate = new File(payload, relative);
        if (Files.isSymbolicLink(manifestCandidate.toPath())) {
            throw new IOException("Installed Core runtime manifest cannot be a symbolic link.");
        }
        File manifestFile = manifestCandidate.getCanonicalFile();
        if (!manifestFile.getPath().startsWith(payload.getPath() + File.separator)
                || !manifestFile.isFile() || manifestFile.length() > MAX_MANIFEST_BYTES) {
            throw new IOException("Installed Core runtime manifest is missing or unsafe.");
        }
        try (InputStream input = new FileInputStream(manifestFile);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int total = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > MAX_MANIFEST_BYTES) throw new IOException("Installed Core runtime manifest exceeds the size limit.");
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), java.nio.charset.StandardCharsets.UTF_8));
        } catch (org.json.JSONException failure) {
            throw new IOException("Installed Yamagi Core runtime manifest is invalid JSON.", failure);
        }
    }

    private static String verifyNativeLibraries(EngineCoreInstaller.InstalledCore installed, JSONObject manifest,
                                                List<String> errors, List<String> loadOrder) {
        JSONArray libraries = installed.metadata.optJSONArray("libraries");
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (libraries == null || libraries.length() != YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()
                || hashes == null || hashes.length() != YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            errors.add("Yamagi installed Core native-library inventory or SHA-256 map is incomplete.");
            return "";
        }

        File payload;
        try {
            File versionRoot = installed.versionDirectory.getCanonicalFile();
            File payloadCandidate = new File(versionRoot, "payload");
            if (Files.isSymbolicLink(payloadCandidate.toPath())) {
                throw new IOException("Yamagi Core payload cannot be a symbolic link.");
            }
            payload = payloadCandidate.getCanonicalFile();
            if (!payload.getPath().startsWith(versionRoot.getPath() + File.separator) || !payload.isDirectory()) {
                throw new IOException("Yamagi Core payload directory is missing or unsafe.");
            }
        } catch (IOException failure) {
            errors.add("Yamagi Core payload path is unavailable.");
            return "";
        }
        Set<String> expectedNames = new HashSet<>(YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES);
        File commonDirectory = null;
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null) {
                errors.add("Yamagi installed Core library metadata is malformed.");
                continue;
            }
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String installedHash = item.optString("sha256", "");
            if (!expectedNames.remove(name) || !installedHash.matches("(?i)[0-9a-f]{64}")) {
                errors.add("Yamagi installed Core contains an unexpected library or invalid SHA-256: " + name);
                continue;
            }
            try {
                validateRelativePath(relative, "native library path");
                File libraryCandidate = new File(payload, relative);
                if (Files.isSymbolicLink(libraryCandidate.toPath())) {
                    errors.add("Yamagi Core library cannot be a symbolic link: " + name);
                    continue;
                }
                File library = libraryCandidate.getCanonicalFile();
                if (!library.getPath().startsWith(payload.getPath() + File.separator)
                        || !library.isFile() || !library.canRead()) {
                    errors.add("Yamagi Core library path is missing or unsafe: " + name);
                    continue;
                }
                File parent = library.getParentFile().getCanonicalFile();
                if (commonDirectory == null) commonDirectory = parent;
                else if (!commonDirectory.equals(parent)) {
                    errors.add("Yamagi Core native libraries are not in one shared load directory.");
                    continue;
                }
                String manifestHash = hashes.optString(name, "");
                if (!manifestHash.matches("(?i)[0-9a-f]{64}")
                        || !installedHash.equalsIgnoreCase(manifestHash)) {
                    errors.add("Yamagi Core manifest and installed metadata hashes disagree: " + name);
                    continue;
                }
                if (!NativeElfInspector.isAarch64Elf(library)) {
                    errors.add("Yamagi Core library is not ELF64/AArch64: " + name);
                    continue;
                }
                if (!manifestHash.equalsIgnoreCase(sha256(library))) {
                    errors.add("Yamagi Core library SHA-256 mismatch: " + name);
                    continue;
                }
                loadOrder.add(name);
            } catch (IOException failure) {
                errors.add("Could not verify Yamagi Core library " + name + ": " + safeMessage(failure.getMessage()));
            }
        }
        if (!expectedNames.isEmpty()) errors.add("Yamagi Core is missing native libraries: " + expectedNames);
        if (loadOrder.size() == YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()
                && loadOrder.containsAll(YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            // Preserve the order used by the upstream Android host. Generic ELF dependency
            // ordering is insufficient for the renderer/game plugin lookup contract.
            loadOrder.clear();
            loadOrder.addAll(YamagiRuntimeSpec.REQUIRED_NATIVE_LOAD_ORDER);
        } else {
            loadOrder.clear();
        }
        return commonDirectory == null ? "" : commonDirectory.getAbsolutePath();
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) if (!actual.add(array.optString(i, ""))) return false;
        return actual.equals(new HashSet<>(expected));
    }

    private static void validateRelativePath(String path, String label) throws IOException {
        if (path == null || path.isEmpty() || path.length() > 512 || path.startsWith("/")
                || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0) {
            throw new IOException("Yamagi " + label + " is not a safe relative path.");
        }
        String[] parts = path.split("/", -1);
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Yamagi " + label + " contains an unsafe path segment.");
            }
            for (int i = 0; i < part.length(); i++) {
                if (Character.isISOControl(part.charAt(i))) {
                    throw new IOException("Yamagi " + label + " contains a control character.");
                }
            }
        }
    }

    private static boolean containsPrefix(List<String> values, String prefix) {
        for (String value : values) if (value.startsWith(prefix)) return true;
        return false;
    }

    private static String safeMessage(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown verification error";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    private static String sha256(File file) throws IOException {
        try (InputStream in = new FileInputStream(file)) {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] buffer = new byte[16384];
            int count;
            while ((count = in.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IOException("SHA-256 is unavailable.", e);
        }
    }
}
