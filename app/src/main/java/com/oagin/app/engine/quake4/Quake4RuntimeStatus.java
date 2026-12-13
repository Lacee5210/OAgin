package com.oagin.app.engine.quake4;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.os.Build;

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
import java.util.zip.ZipFile;

/** Fail-closed runtime gate for the isolated openQ4 Android process. */
public final class Quake4RuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private Quake4RuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static Quake4RuntimeStatus inspect(Context context) {
        List<String> errors = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            errors.add("Android application context is not initialized.");
            return new Quake4RuntimeStatus(errors, warnings, "");
        }
        if (Build.VERSION.SDK_INT < Quake4RuntimeSpec.MIN_ANDROID_API) {
            errors.add("openQ4 requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) arm64 |= "arm64-v8a".equals(abi);
        if (!arm64) errors.add("openQ4 requires an arm64-v8a device.");
        if (!activityAvailable(context)) errors.add("openQ4 SDL3 Activity is missing or not isolated.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            errors.add("openQ4 runtime provenance manifest is missing or invalid.");
            return new Quake4RuntimeStatus(errors, warnings, context.getApplicationInfo().nativeLibraryDir);
        }
        require(manifest.optInt("schemaVersion", -1) == 1, errors, "Unsupported openQ4 provenance schema.");
        require(Quake4RuntimeSpec.SOURCE_REPOSITORY.equals(manifest.optString("sourceRepository", "")) &&
                Quake4RuntimeSpec.SOURCE_TAG.equals(manifest.optString("sourceTag", "")) &&
                Quake4RuntimeSpec.SOURCE_COMMIT.equalsIgnoreCase(manifest.optString("sourceCommit", "")),
                errors, "openQ4 source provenance does not match the reviewed v0.15.0 pin.");
        require(Quake4RuntimeSpec.NDK_VERSION.equals(manifest.optString("ndkVersion", "")) &&
                manifest.optInt("androidApi", -1) == 29, errors, "openQ4 NDK/API build pin mismatch.");
        require(Quake4RuntimeSpec.SDL_VERSION.equals(manifest.optString("sdlVersion", "")) &&
                Quake4RuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", "")) &&
                Quake4RuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", "")) &&
                Quake4RuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", "")) &&
                manifest.optBoolean("sdlJavaJniNamespaceRelocated", false),
                errors, "SDL3 Java/JNI namespace or SONAME is not verified.");
        require(Quake4RuntimeSpec.OPENAL_SOFT_VERSION.equals(manifest.optString("openalSoftVersion", "")) &&
                Quake4RuntimeSpec.OPENAL_SOFT_SHA256.equalsIgnoreCase(manifest.optString("openalSoftSha256", "")),
                errors, "OpenAL Soft source provenance mismatch.");
        require(Quake4RuntimeSpec.CXX_RUNTIME_SONAME.equals(manifest.optString("cxxRuntimeSoname", "")) &&
                !manifest.optBoolean("usesSharedOaginLibcxxSoname", true),
                errors, "openQ4 C++ runtime SONAME is not isolated.");
        require("GLES3".equals(manifest.optString("rendererBackend", "")), errors, "GLES3 renderer is not declared.");
        require(manifest.optBoolean("nativeBuildCompleted", false) &&
                "arm64-v8a".equals(manifest.optString("nativeBuildAbi", "")) &&
                manifest.optBoolean("native16kAligned", false) &&
                manifest.optBoolean("androidApi29BuildVerified", false) &&
                manifest.optBoolean("nativeSonameInventoryVerified", false) &&
                manifest.optBoolean("nativeEntryPointVerified", false),
                errors, "openQ4 ARM64 native build, entry point or 16 KB alignment has not passed verification.");
        require(!manifest.optBoolean("commercialGameDataBundled", true), errors,
                "Commercial Quake 4 retail archives must not be bundled.");
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES) ||
                !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            errors.add("openQ4 native ARM64 library inventory is incomplete.");
        }
        if (manifest.optBoolean("nativeBuildCompleted", false)) verifyLibraries(context, manifest, errors);
        verifySupportAssets(context, manifest, errors);
        if (!manifest.optBoolean("androidDeviceSmokeTested", false)) {
            warnings.add("Physical-device rendering, audio, touch, save/load and lifecycle checks are still pending.");
        }
        return new Quake4RuntimeStatus(errors, warnings, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "openQ4 Android ARM64/GLES3 package checks passed"
                : "openQ4 runtime not ready: " + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static void require(boolean value, List<String> errors, String message) {
        if (!value) errors.add(message);
    }

    private static boolean activityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(Quake4RuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> game = Class.forName(Quake4RuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !sdl.isAssignableFrom(game)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, Quake4RuntimeSpec.GAME_ACTIVITY), 0);
            return !info.exported && (context.getPackageName() + ":openq4").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException |
                 LinkageError | SecurityException failure) {
            return false;
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Quake4RuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > 0) output.write(buffer, 0, count);
                if (output.size() > 1024 * 1024) return null;
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception failure) {
            return null;
        }
    }

    private static void verifyLibraries(Context context, JSONObject manifest, List<String> errors) {
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            errors.add("openQ4 native SHA-256 inventory is incomplete.");
            return;
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        for (String name : Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            String expected = hashes.optString(name, "");
            if (!expected.matches("(?i)[0-9a-f]{64}")) {
                errors.add("Invalid native SHA-256 entry for " + name);
                continue;
            }
            try {
                if (!isArm64Library(context, nativeDir, name)) {
                    errors.add("Missing or non-AArch64 native library: " + name);
                } else if (!expected.equalsIgnoreCase(librarySha256(context, nativeDir, name))) {
                    errors.add("Native library SHA-256 mismatch: " + name);
                }
            } catch (IOException failure) {
                errors.add("Could not verify " + name + ": " + failure.getMessage());
            }
        }
    }

    private static boolean isArm64Library(Context context, String directory, String name) throws IOException {
        File file = directory == null ? null : new File(directory, name);
        if (file != null && file.isFile()) return NativeElfInspector.isAarch64Elf(file);
        try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
            java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
            if (entry == null) return false;
            try (InputStream input = apk.getInputStream(entry)) {
                return NativeElfInspector.isAarch64Elf(input);
            }
        }
    }

    private static String librarySha256(Context context, String directory, String name) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            File file = directory == null ? null : new File(directory, name);
            if (file != null && file.isFile()) {
                try (InputStream input = new FileInputStream(file)) { update(input, digest); }
            } else {
                try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                    java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                    if (entry == null) throw new IOException("Missing APK library: " + name);
                    try (InputStream input = apk.getInputStream(entry)) { update(input, digest); }
                }
            }
            return hex(digest.digest());
        } catch (java.security.NoSuchAlgorithmException failure) {
            throw new IOException("SHA-256 is unavailable.", failure);
        }
    }

    private static void verifySupportAssets(Context context, JSONObject manifest, List<String> errors) {
        JSONArray names = manifest.optJSONArray("engineAssets");
        JSONObject hashes = manifest.optJSONObject("engineAssetSha256");
        if (names == null || hashes == null || hashes.length() != names.length()) {
            errors.add("openQ4 support-asset checksum inventory is incomplete.");
            return;
        }
        for (int i = 0; i < names.length(); i++) {
            String name = names.optString(i, "");
            String expected = hashes.optString(name, "");
            if (name.isEmpty() || !expected.matches("(?i)[0-9a-f]{64}")) {
                errors.add("Invalid openQ4 support-asset checksum entry.");
                continue;
            }
            try (InputStream input = context.getAssets().open("openq4/" + name)) {
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                update(input, digest);
                if (!expected.equalsIgnoreCase(hex(digest.digest()))) errors.add("Support asset checksum mismatch: " + name);
            } catch (Exception failure) {
                errors.add("Missing/unreadable openQ4 support asset: " + name);
            }
        }
        try {
            byte[] contentManifest = readAsset(context, Quake4RuntimeSpec.PACKAGE_MANIFEST_ASSET);
            String expected = readAssetText(context, Quake4RuntimeSpec.PACKAGE_VERSION_ASSET).trim();
            String actual = hex(MessageDigest.getInstance("SHA-256").digest(contentManifest));
            if (!expected.matches("(?i)[0-9a-f]{64}") || !expected.equalsIgnoreCase(actual)) {
                errors.add("openQ4 engine support-content manifest hash mismatch.");
            }
        } catch (Exception failure) {
            errors.add("openQ4 engine support-content package metadata is missing.");
        }
    }

    private static byte[] readAsset(Context context, String name) throws IOException {
        try (InputStream input = context.getAssets().open(name);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) output.write(buffer, 0, n);
            return output.toByteArray();
        }
    }

    private static String readAssetText(Context context, String name) throws IOException {
        return new String(readAsset(context, name), java.nio.charset.StandardCharsets.US_ASCII);
    }

    private static void update(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[65536];
        int n;
        while ((n = input.read(buffer)) != -1) if (n > 0) digest.update(buffer, 0, n);
    }

    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) out.append(String.format(Locale.ROOT, "%02x", b & 0xff));
        return out.toString();
    }

    private static boolean sameInventory(JSONArray actual, List<String> expected) {
        if (actual == null || actual.length() != expected.size()) return false;
        Set<String> values = new HashSet<>();
        for (int i = 0; i < actual.length(); i++) {
            if (!values.add(actual.optString(i, ""))) return false;
        }
        return values.equals(new HashSet<>(expected));
    }
}
