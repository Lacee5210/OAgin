package com.oagin.app.engine.gzdoom;

import android.app.ActivityManager;
import android.content.Context;
import android.content.pm.ConfigurationInfo;
import android.os.Build;
import android.system.Os;
import android.system.OsConstants;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Runtime health report. A runtime is ready only when the Java glue, engine data and all ARM64 .so files exist. */
public final class GzdoomRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private GzdoomRuntimeStatus(boolean ready, List<String> blockers, List<String> warnings, String nativeLibraryDirectory) {
        this.ready = ready;
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.nativeLibraryDirectory = nativeLibraryDirectory;
    }

    public static GzdoomRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new GzdoomRuntimeStatus(false, blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < GzdoomRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("GZDoom runtime requires Android 10 (API 29) or newer.");
        }
        if (!supportsOpenGles3(context)) {
            blockers.add("The GZDoom Android renderer requires OpenGL ES 3.0 or newer; this device does not report that capability.");
        }
        boolean arm64Device = false;
        for (String abi : Build.SUPPORTED_ABIS) {
            if ("arm64-v8a".equals(abi)) { arm64Device = true; break; }
        }
        if (!arm64Device) blockers.add("This build contains ARM64 native code; the device does not advertise arm64-v8a.");

        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        File libraryDirectory = nativeDir == null ? null : new File(nativeDir);
        for (String library : GzdoomRuntimeSpec.REQUIRED_LIBRARIES) {
            File file = libraryDirectory == null ? null : new File(libraryDirectory, System.mapLibraryName(library));
            String fileName = System.mapLibraryName(library);
            try {
                if (!isNativeLibraryValid(context, file, library)) {
                    blockers.add("Missing or invalid ARM64 native library: " + fileName);
                }
            } catch (IOException e) {
                blockers.add("Could not inspect native library " + fileName + ": " + safe(e.getMessage()));
            }
        }

        for (String asset : GzdoomRuntimeSpec.REQUIRED_ENGINE_ASSETS) {
            if (!assetExists(context.getAssets(), asset)) blockers.add("Missing engine resource asset: " + asset);
        }
        JSONObject manifest = readRuntimeManifest(context);
        if (manifest == null) {
            blockers.add("Runtime provenance manifest is missing or invalid. Import the upstream runtime before enabling launch.");
        } else {
            if (!isInteger(manifest.opt("schemaVersion"), 1)) {
                blockers.add("Runtime provenance schema is unsupported or has an invalid type.");
            }
            if (!"UZDoom Android port (GZDoom-derived)".equals(manifest.optString("runtime", ""))) {
                blockers.add("Runtime provenance does not identify the expected UZDoom/GZDoom Android port.");
            }
            if (!isInteger(manifest.opt("oaginModuleMinSdk"), GzdoomRuntimeSpec.MIN_ANDROID_API)) {
                blockers.add("The imported runtime manifest does not declare OAgin's Android 10 (API 29) module floor as an integer.");
            }
            if (!arrayMatchesAsSet(manifest.optJSONArray("nativeLibrariesExpected"), GzdoomRuntimeSpec.REQUIRED_NATIVE_LIBRARY_FILES)) {
                blockers.add("Runtime provenance expected ELF filename inventory does not match the verified ARM64 library set.");
            }
            if (!"libGZDM.so".equals(manifest.optString("sdlSoname", ""))
                    || !"GZDM".equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !"com.oagin.gzdoom.sdl".equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("GZDoom SDL SONAME, Java loader and isolated package metadata do not match this OAgin runtime.");
            }
            if (!hasValidPackagedNativeLibraries(context, manifest.optJSONArray("nativeLibrariesPackaged"))) {
                blockers.add("The complete packaged ARM64 native-library set is missing, incomplete or invalid.");
            }
            if (!arrayMatches(manifest.optJSONArray("engineAssets"), GzdoomRuntimeSpec.REQUIRED_ENGINE_ASSETS)) {
                blockers.add("Runtime provenance engine-resource list does not match the required support assets.");
            }
            if (!hasValidAssetHashes(manifest.optJSONObject("engineAssetSha256"))) {
                blockers.add("Runtime provenance is missing valid SHA-256 checksums for one or more engine resources.");
            }
            if (!isBoolean(manifest.opt("commercialGameDataBundled"), false)) {
                blockers.add("Runtime provenance must explicitly confirm that commercial game data is not bundled.");
            }
            if (!isBoolean(manifest.opt("nativeBuildCompleted"), true)) {
                blockers.add("The upstream native build has not completed its ARM64 library verification step.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) {
                blockers.add("Runtime provenance does not identify a verified arm64-v8a native build.");
            }
            String nativeBuildMethod = manifest.optString("nativeBuildMethod", "");
            if (!"upstream-prebuilt-imported".equals(nativeBuildMethod)
                    && !"oagin-ndk-r27".equals(nativeBuildMethod)) {
                blockers.add("Runtime provenance does not identify a verified native import/build method.");
            }
            if (Build.VERSION.SDK_INT == 29 && !isBoolean(manifest.opt("androidApi29Verified"), true)) {
                blockers.add("Android 10 compatibility is not yet device-verified. Complete the API 29 smoke test before enabling launch on Android 10.");
            }
            if (!isBoolean(manifest.opt("native16kAligned"), true)) {
                blockers.add("The native runtime has not passed the 16 KB ELF alignment check required for the API 36 release target.");
            }
            if (Build.VERSION.SDK_INT >= 35 && getRuntimePageSize() <= 0) {
                warnings.add("The device page size could not be determined; complete an on-device 16 KB page-size validation.");
            }
            String commit = manifest.optString("upstreamCommit", "");
            if (!commit.matches("(?i)[0-9a-f]{40}")) blockers.add("Runtime provenance does not contain a full 40-character Git commit hash.");
            String repository = manifest.optString("upstreamRepository", "");
            if (!"https://github.com/manuelsiuro/GZDoom-Android-2026.git".equals(repository)) {
                blockers.add("Runtime provenance points to an unexpected upstream repository.");
            }
        }
        if (!isValidGameActivity(context)) {
            blockers.add("GZDoom Game activity is missing or does not extend the expected upstream SDLActivity class.");
        }
        return new GzdoomRuntimeStatus(blockers.isEmpty(), blockers, warnings, nativeDir == null ? "" : nativeDir);
    }


    private static boolean supportsOpenGles3(Context context) {
        try {
            Object service = context.getSystemService(Context.ACTIVITY_SERVICE);
            if (!(service instanceof ActivityManager)) return false;
            ConfigurationInfo info = ((ActivityManager) service).getDeviceConfigurationInfo();
            return info != null && info.reqGlEsVersion >= 0x00030000;
        } catch (RuntimeException e) {
            return false;
        }
    }

    private static int getRuntimePageSize() {
        try {
            long pageSize = Os.sysconf(OsConstants._SC_PAGE_SIZE);
            return pageSize > Integer.MAX_VALUE ? -1 : (int) pageSize;
        } catch (Exception e) {
            return -1;
        }
    }

    private static boolean isInteger(Object value, int expected) {
        return value instanceof Number && ((Number) value).doubleValue() == expected;
    }

    private static boolean isBoolean(Object value, boolean expected) {
        return value instanceof Boolean && ((Boolean) value) == expected;
    }

    private static boolean hasValidAssetHashes(JSONObject hashes) {
        if (hashes == null) return false;
        for (String asset : GzdoomRuntimeSpec.REQUIRED_ENGINE_ASSETS) {
            Object value = hashes.opt(asset);
            if (!(value instanceof String) || !((String) value).matches("(?i)[0-9a-f]{64}")) return false;
        }
        return true;
    }

    private static boolean arrayMatches(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        try {
            for (int i = 0; i < expected.size(); i++) {
                Object value = array.get(i);
                if (!(value instanceof String) || !expected.get(i).equals(value)) return false;
            }
            return true;
        } catch (JSONException e) { return false; }
    }

    private static boolean arrayMatchesAsSet(JSONArray array, List<String> expected) {
        if (array == null) return false;
        List<String> values = new ArrayList<>(array.length());
        for (int i = 0; i < array.length(); i++) {
            Object value = array.opt(i);
            if (!(value instanceof String)) return false;
            values.add((String) value);
        }
        return GzdoomRuntimeSpec.isValidNativeLibraryInventory(values)
                && new java.util.HashSet<>(expected).equals(new java.util.HashSet<>(GzdoomRuntimeSpec.REQUIRED_NATIVE_LIBRARY_FILES));
    }

    private static boolean isValidGameActivity(Context context) {
        try {
            ClassLoader loader = context.getClassLoader();
            Class<?> sdlActivity = Class.forName(GzdoomRuntimeSpec.SDL_ACTIVITY_CLASS, false, loader);
            Class<?> gameActivity = Class.forName(GzdoomRuntimeSpec.GAME_ACTIVITY, false, loader);
            // Resolve the direct superclass explicitly. A lazy Activity class-load
            // can otherwise pass a class-presence check while ART only discovers
            // the stale upstream org.libsdl.app2012 reference during process start.
            return gameActivity.getSuperclass() == sdlActivity;
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static boolean assetExists(android.content.res.AssetManager assets, String name) {
        try (java.io.InputStream input = assets.open(name)) { return input.read() >= 0; }
        catch (IOException e) { return false; }
    }

    private static boolean isNativeLibraryValid(Context context, File extractedFile, String library) throws IOException {
        String fileName = System.mapLibraryName(library);
        if (extractedFile != null && extractedFile.isFile()) return NativeElfInspector.isAarch64Elf(extractedFile);
        return isNativeLibraryFileValid(context, fileName);
    }

    private static boolean isNativeLibraryFileValid(Context context, String fileName) throws IOException {
        if (fileName == null || !fileName.matches("lib[A-Za-z0-9_.+-]+\\.so")) return false;
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        File extracted = nativeDir == null ? null : new File(nativeDir, fileName);
        if (extracted != null && extracted.isFile()) return NativeElfInspector.isAarch64Elf(extracted);
        String entryName = "lib/arm64-v8a/" + fileName;
        try (java.util.zip.ZipFile apk = new java.util.zip.ZipFile(context.getApplicationInfo().sourceDir)) {
            java.util.zip.ZipEntry entry = apk.getEntry(entryName);
            if (entry == null) return false;
            try (java.io.InputStream input = apk.getInputStream(entry)) {
                return NativeElfInspector.isAarch64Elf(input);
            }
        }
    }

    private static boolean hasValidPackagedNativeLibraries(Context context, JSONArray packaged) {
        if (packaged == null || packaged.length() != GzdoomRuntimeSpec.REQUIRED_NATIVE_LIBRARY_FILES.size()) return false;
        java.util.HashSet<String> names = new java.util.HashSet<>();
        try {
            for (int i = 0; i < packaged.length(); i++) {
                Object value = packaged.get(i);
                if (!(value instanceof String)) return false;
                String name = (String) value;
                if (!name.matches("lib[A-Za-z0-9_.+-]+\\.so") || !names.add(name)) return false;
                if (!isNativeLibraryFileValid(context, name)) return false;
            }
            if (!names.equals(new java.util.HashSet<>(GzdoomRuntimeSpec.REQUIRED_NATIVE_LIBRARY_FILES))) return false;
            for (String required : GzdoomRuntimeSpec.REQUIRED_LIBRARIES) {
                if (!names.contains(System.mapLibraryName(required))) return false;
            }
            return true;
        } catch (JSONException | IOException e) {
            return false;
        }
    }

    private static JSONObject readRuntimeManifest(Context context) {
        try (java.io.InputStream input = context.getAssets().open("oagin-gzdoom-runtime.json");
             java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            int total = 0;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > 64 * 1024) return null;
                output.write(buffer, 0, count);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (IOException | JSONException e) { return null; }
    }

    private static boolean classExists(Context context, String name) {
        try { Class.forName(name, false, context.getClassLoader()); return true; }
        catch (ClassNotFoundException | LinkageError e) { return false; }
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown I/O error";
        String result = value.replace('\n', ' ').replace('\r', ' ').trim();
        return result.length() > 120 ? result.substring(0, 120) : result;
    }

    public String summary() {
        if (ready) return "GZDoom Android runtime is installed and its required files passed the structural checks.";
        return "GZDoom runtime is not ready: " + blockers.size() + " blocker(s).";
    }
}
