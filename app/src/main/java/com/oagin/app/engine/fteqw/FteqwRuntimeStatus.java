package com.oagin.app.engine.fteqw;

import android.app.ActivityManager;
import android.content.Context;
import android.content.pm.ConfigurationInfo;
import android.os.Build;

import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.zip.ZipFile;

/** Launch readiness report for the imported ARM64 FTEQW Android runtime. */
public final class FteqwRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private FteqwRuntimeStatus(boolean ready, List<String> blockers, List<String> warnings, String nativeLibraryDirectory) {
        this.ready = ready;
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.nativeLibraryDirectory = nativeLibraryDirectory;
    }

    public static FteqwRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new FteqwRuntimeStatus(false, blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < FteqwRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("FTEQW requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) {
            if ("arm64-v8a".equals(abi)) { arm64 = true; break; }
        }
        if (!arm64) blockers.add("This OAgin build contains ARM64 native code; this device does not advertise arm64-v8a.");
        if (!supportsOpenGles2(context)) blockers.add("FTEQW requires OpenGL ES 2.0 or newer; this device does not report that capability.");
        if (!isValidActivity(context)) blockers.add("FTEQW's internal native Activity is missing or invalid.");

        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        if (!isLibraryAvailable(context, nativeDir)) {
            blockers.add("The verified ARM64 libftedroid.so library is missing from the installed package.");
        }
        for (String asset : FteqwRuntimeSpec.REQUIRED_ENGINE_ASSETS) {
            if (!assetExists(context, asset)) blockers.add("Missing FTEQW Android support asset: " + asset);
        }

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("FTEQW runtime provenance is missing or invalid. Import/build the upstream runtime first.");
        } else {
            if (!isInteger(manifest.opt("schemaVersion"), 1)) blockers.add("FTEQW provenance schema version is invalid.");
            if (!"FTEQW Android native runtime".equals(manifest.optString("runtime", ""))) {
                blockers.add("FTEQW provenance does not identify the expected Android runtime.");
            }
            if (!isInteger(manifest.opt("oaginModuleMinSdk"), FteqwRuntimeSpec.MIN_ANDROID_API)) {
                blockers.add("FTEQW runtime provenance does not declare Android 10 (API 29) as its module minimum.");
            }
            if (!arrayMatches(manifest.optJSONArray("engineAssets"), FteqwRuntimeSpec.REQUIRED_ENGINE_ASSETS)) {
                blockers.add("FTEQW provenance asset list does not match the required Android support assets.");
            }
            if (!hasAssetHashes(manifest.optJSONObject("engineAssetSha256"))) {
                blockers.add("FTEQW provenance is missing valid SHA-256 checksums for its Android support assets.");
            }
            if (!isBoolean(manifest.opt("commercialGameDataBundled"), false)) {
                blockers.add("FTEQW provenance must confirm that commercial game data is not bundled.");
            }
            if (!isBoolean(manifest.opt("nativeBuildCompleted"), true)) {
                blockers.add("The FTEQW native ARM64 build has not passed its verification step.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) {
                blockers.add("FTEQW provenance does not identify an ARM64 native build.");
            }
            if (!"oagin-cmake-ndk-r27".equals(manifest.optString("nativeBuildMethod", ""))) {
                blockers.add("FTEQW native build method is not a verified OAgin CMake / NDK r27 build.");
            }
            if (!isBoolean(manifest.opt("native16kAligned"), true)) {
                blockers.add("FTEQW has not passed the required 16 KB ELF segment-alignment checks.");
            }
            if (!arrayMatches(manifest.optJSONArray("nativeLibrariesExpected"),
                    Collections.singletonList("libftedroid.so"))) {
                blockers.add("FTEQW provenance expected native-library inventory is invalid.");
            }
            if (!arrayMatches(manifest.optJSONArray("nativeLibrariesPackaged"),
                    Collections.singletonList("libftedroid.so"))) {
                blockers.add("FTEQW provenance does not identify exactly the expected native library.");
            }
            String sourceHash = manifest.optString("sourceArchiveSha256", "");
            if (!sourceHash.matches("(?i)[0-9a-f]{64}")) blockers.add("FTEQW source archive provenance hash is invalid.");
            if (!"https://github.com/fte-team/fteqw".equals(manifest.optString("upstreamRepository", ""))) {
                blockers.add("FTEQW provenance points to an unexpected upstream repository.");
            }
            if (Build.VERSION.SDK_INT == 29 && !isBoolean(manifest.opt("androidApi29Verified"), true)) {
                blockers.add("Android 10 compatibility has not yet been device-verified for this runtime.");
            }
        }
        return new FteqwRuntimeStatus(blockers.isEmpty(), blockers, warnings, nativeDir == null ? "" : nativeDir);
    }

    public String summary() {
        return ready ? "FTEQW ARM64 runtime verified" : (blockers.isEmpty() ? "FTEQW runtime unavailable" : blockers.get(0));
    }

    private static boolean supportsOpenGles2(Context context) {
        try {
            Object service = context.getSystemService(Context.ACTIVITY_SERVICE);
            if (!(service instanceof ActivityManager)) return false;
            ConfigurationInfo info = ((ActivityManager) service).getDeviceConfigurationInfo();
            return info != null && info.reqGlEsVersion >= FteqwRuntimeSpec.REQUIRED_GLES_VERSION;
        } catch (RuntimeException e) { return false; }
    }

    private static boolean isValidActivity(Context context) {
        try {
            Class<?> expected = Class.forName(FteqwRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            return android.app.Activity.class.isAssignableFrom(expected);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static boolean isLibraryAvailable(Context context, String nativeDir) {
        String name = System.mapLibraryName(FteqwRuntimeSpec.NATIVE_LIBRARY);
        File extracted = nativeDir == null ? null : new File(nativeDir, name);
        try {
            if (extracted != null && extracted.isFile()) return NativeElfInspector.isAarch64Elf(extracted);
            String apkPath = context.getApplicationInfo().sourceDir;
            if (apkPath == null) return false;
            try (ZipFile apk = new ZipFile(apkPath)) {
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                if (entry == null) return false;
                try (InputStream input = apk.getInputStream(entry)) { return NativeElfInspector.isAarch64Elf(input); }
            }
        } catch (IOException | RuntimeException e) { return false; }
    }

    private static boolean assetExists(Context context, String path) {
        try (InputStream input = context.getAssets().open(path)) { return input.read() >= 0; }
        catch (IOException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(FteqwRuntimeSpec.PROVENANCE_ASSET);
             java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[2048];
            int count;
            int total = 0;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > 64 * 1024) return null;
                output.write(buffer, 0, count);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (IOException | JSONException e) { return null; }
    }

    private static boolean arrayMatches(JSONArray actual, List<String> expected) {
        if (actual == null || actual.length() != expected.size()) return false;
        try {
            for (int i = 0; i < expected.size(); i++) {
                Object value = actual.get(i);
                if (!(value instanceof String) || !expected.get(i).equals(value)) return false;
            }
            return true;
        } catch (JSONException e) { return false; }
    }

    private static boolean hasAssetHashes(JSONObject hashes) {
        if (hashes == null) return false;
        for (String asset : FteqwRuntimeSpec.REQUIRED_ENGINE_ASSETS) {
            String hash = hashes.optString(asset, "");
            if (!hash.matches("(?i)[0-9a-f]{64}")) return false;
        }
        return true;
    }

    private static boolean isInteger(Object value, int expected) {
        return value instanceof Number && ((Number) value).doubleValue() == expected;
    }
    private static boolean isBoolean(Object value, boolean expected) {
        return value instanceof Boolean && ((Boolean) value) == expected;
    }
}
