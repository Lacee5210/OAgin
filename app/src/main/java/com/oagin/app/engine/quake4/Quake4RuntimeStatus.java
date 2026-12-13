package com.oagin.app.engine.quake4;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.os.Build;

import com.oagin.app.engine.gzdoom.NativeElfInspector;
import com.oagin.quake4.Quake4RuntimeSpec;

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
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Runtime readiness is fail-closed until all seven native libraries are attested. */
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
        List<String> notices = new ArrayList<>();
        if (context == null) {
            errors.add("Android application context is not initialized.");
            return new Quake4RuntimeStatus(errors, notices, "");
        }
        if (Build.VERSION.SDK_INT < 29) errors.add("Quake 4 requires Android 10 (API 29) or newer in OAgin.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) errors.add("Quake 4 requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) errors.add("The isolated SDL3 Quake 4 Activity or Java/JNI package is unavailable.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            errors.add("Quake 4 runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) errors.add("Quake 4 provenance schema is unsupported.");
            if (!Quake4RuntimeSpec.UPSTREAM_VERSION.equals(manifest.optString("upstreamVersion", "")) ||
                    !Quake4RuntimeSpec.UPSTREAM_COMMIT.equals(manifest.optString("sourceCommit", ""))) {
                errors.add("Quake 4 upstream source version or pinned commit does not match.");
            }
            if (!Quake4RuntimeSpec.SDL_VERSION.equals(manifest.optString("sdlVersion", "")) ||
                    !Quake4RuntimeSpec.SDL_ARCHIVE_SHA256.equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                errors.add("Quake 4 SDL3 source provenance does not match the pinned SDL 3.4.18 source.");
            }
            if (!Quake4RuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", "")) ||
                    !Quake4RuntimeSpec.SDL_JNI_PREFIX.equals(manifest.optString("sdlNativeJniPrefix", ""))) {
                errors.add("Quake 4 SDL3 Java and JNI namespaces are not isolated from the other OAgin engines.");
            }
            if (!manifest.optString("sdlNativeSourceSha256", "").matches("(?i)[0-9a-f]{64}") ||
                    !manifest.optString("sdlJavaSourceSha256", "").matches("(?i)[0-9a-f]{64}")) {
                errors.add("Quake 4 SDL3 Java/JNI namespace patch provenance hashes are missing.");
            }
            if (!Quake4RuntimeSpec.OPENAL_VERSION.equals(manifest.optString("openalVersion", "")) ||
                    !Quake4RuntimeSpec.OPENAL_ARCHIVE_SHA256.equalsIgnoreCase(manifest.optString("openalSourceArchiveSha256", ""))) {
                errors.add("Quake 4 OpenAL Soft source provenance does not match the pinned 1.25.2 source.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) errors.add("Quake 4 ARM64 ABI is not recorded.");
            if (!"30.0.16248370".equals(manifest.optString("ndkVersion", ""))) errors.add("Quake 4 build is not recorded against the pinned NDK r30.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) errors.add("Quake 4 native compilation has not passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) errors.add("Quake 4 native libraries have not passed 16 KB ELF segment alignment checks.");
            if (!manifest.optBoolean("nativeLibrariesPackagedVerified", false)) errors.add("Quake 4 native libraries are not attested in the Android package.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) errors.add("Commercial Quake 4 retail game data must never be bundled.");
            if (!manifest.optBoolean("singlePlayerAvailable", false) || !manifest.optBoolean("multiplayerAvailable", false)) {
                errors.add("Quake 4 single-player and multiplayer support is not recorded.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                errors.add("Quake 4 expected native library inventory is incomplete or incorrect.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                errors.add("Quake 4 packaged ARM64 native library inventory is incomplete.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false) && manifest.optBoolean("nativeLibrariesPackagedVerified", false)) {
                verifyNativeLibraries(context, manifest, errors);
                verifyEngineAssets(context, manifest, errors);
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) {
                notices.add("Physical Android GLES3, audio, SP/MP and touch-control smoke testing has not been recorded.");
            }
        }
        return new Quake4RuntimeStatus(errors, notices, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "Quake 4 openQ4 ARM64 GLES3 runtime verified"
                : "Quake 4 runtime not ready: " + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(Quake4RuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> game = Class.forName(Quake4RuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(game) || !sdl.isAssignableFrom(game)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, Quake4RuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":quake4").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException failure) {
            return false;
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Quake4RuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception failure) { return null; }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) if (!actual.add(array.optString(i, ""))) return false;
        return actual.equals(new HashSet<>(expected));
    }

    private static void verifyEngineAssets(Context context, JSONObject manifest, List<String> errors) {
        JSONArray assets = manifest.optJSONArray("engineAssets");
        JSONObject hashes = manifest.optJSONObject("engineAssetSha256");
        if (assets == null || assets.length() == 0 || hashes == null || hashes.length() != assets.length()) {
            errors.add("Quake 4 runtime asset SHA-256 inventory is incomplete.");
            return;
        }
        Set<String> seen = new HashSet<>();
        for (int i = 0; i < assets.length(); i++) {
            String name = assets.optString(i, "");
            if (name.isEmpty() || !name.matches("[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")) {
                errors.add("Quake 4 runtime asset manifest contains an unsafe path.");
                continue;
            }
            boolean safe = true;
            for (String part : name.split("/")) {
                if (".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) safe = false;
            }
            if (!safe || !seen.add(name)) {
                errors.add("Quake 4 runtime asset manifest contains an unsafe or duplicate path: " + name);
                continue;
            }
            String expected = hashes.optString(name, "");
            if (!expected.matches("(?i)[0-9a-f]{64}")) {
                errors.add("Quake 4 runtime asset has no valid SHA-256: " + name);
                continue;
            }
            try (InputStream input = context.getAssets().open(name, android.content.res.AssetManager.ACCESS_STREAMING)) {
                String actual = sha256(input);
                if (!expected.equalsIgnoreCase(actual)) {
                    errors.add("Quake 4 runtime asset SHA-256 mismatch: " + name);
                }
            } catch (IOException failure) {
                errors.add("Quake 4 runtime asset is missing or unreadable: " + name);
            }
        }
    }

    private static void verifyNativeLibraries(Context context, JSONObject manifest, List<String> errors) {
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            errors.add("Quake 4 native library SHA-256 inventory is incomplete.");
            return;
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        for (String name : Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            String expected = hashes.optString(name, "");
            if (!expected.matches("(?i)[0-9a-f]{64}")) {
                errors.add("Quake 4 manifest has an invalid SHA-256 for " + name);
                continue;
            }
            try {
                File file = nativeDir == null ? null : new File(nativeDir, name);
                if (file != null && file.isFile()) {
                    if (!NativeElfInspector.isAarch64Elf(file)) errors.add("Quake 4 library is not ELF64/AArch64: " + name);
                    else if (!expected.equalsIgnoreCase(sha256(file))) errors.add("Quake 4 library SHA-256 mismatch: " + name);
                } else {
                    try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                        ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                        if (entry == null) { errors.add("Quake 4 library is missing from the APK: " + name); continue; }
                        try (InputStream input = apk.getInputStream(entry)) {
                            if (!NativeElfInspector.isAarch64Elf(input)) errors.add("Quake 4 APK library is not ELF64/AArch64: " + name);
                        }
                        try (InputStream input = apk.getInputStream(entry)) {
                            if (!expected.equalsIgnoreCase(sha256(input))) errors.add("Quake 4 APK library SHA-256 mismatch: " + name);
                        }
                    }
                }
            } catch (IOException failure) { errors.add("Could not verify Quake 4 native library: " + name); }
        }
    }

    private static String sha256(File file) throws IOException {
        try (InputStream input = new FileInputStream(file)) { return sha256(input); }
    }

    private static String sha256(InputStream input) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] buffer = new byte[16384];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            StringBuilder result = new StringBuilder(64);
            for (byte value : digest.digest()) result.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (java.security.NoSuchAlgorithmException unavailable) {
            throw new IOException("SHA-256 is unavailable.", unavailable);
        }
    }
}
