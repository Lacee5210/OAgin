package com.oagin.app.engine.rtcw;

import android.content.Context;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Fail-closed validation of the RTCW ARM64 module and its build provenance. */
public final class RtcwRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;

    private RtcwRuntimeStatus(List<String> blockers, List<String> warnings) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = blockers.isEmpty();
    }

    public static RtcwRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("RTCW application context is not initialized.");
            return new RtcwRuntimeStatus(blockers, warnings);
        }
        if (Build.VERSION.SDK_INT < RtcwRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("RTCW requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("RTCW is built for arm64-v8a only.");
        checkActivity(RtcwRuntimeSpec.GAME_ACTIVITY, blockers);
        checkActivity(RtcwRuntimeSpec.SDL_ACTIVITY_CLASS, blockers);
        checkActivity("com.oagin.rtcw.sdl.SDLActivity", blockers);

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("RTCW runtime provenance manifest is missing or invalid.");
            return new RtcwRuntimeStatus(blockers, warnings);
        }
        if (manifest.optInt("schemaVersion", -1) != 1
                || !RtcwRuntimeSpec.ENGINE_ID.equals(manifest.optString("engineId", ""))) {
            blockers.add("RTCW runtime manifest identity or schema is invalid.");
        }
        if (!RtcwRuntimeSpec.SOURCE_COMMIT.equals(manifest.optString("upstreamCommit", ""))) {
            blockers.add("RTCW upstream Android port commit does not match the reviewed revision.");
        }
        if (!RtcwRuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                || !RtcwRuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                || !RtcwRuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
            blockers.add("RTCW SDL SONAME, loader name and Java/JNI namespace do not match.");
        }
        if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("RTCW ARM64 native build is not attested.");
        if (!manifest.optBoolean("native16kAligned", false)) blockers.add("RTCW native libraries have not passed 16 KB ELF alignment.");
        if (!manifest.optBoolean("androidActivityImported", false)
                || !manifest.optBoolean("androidSdlHostVerified", false)
                || !"com.oagin.rtcw.sdl".equals(manifest.optString("androidSdlJavaPackageVerified", ""))) {
            blockers.add("RTCW Android SDL Activity/JNI integration has not been verified.");
        }
        }
        if (manifest.optBoolean("commercialGameDataBundled", true)) {
            blockers.add("RTCW manifest must not claim commercial game data is bundled.");
        }
        if (!"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersion", ""))) {
            blockers.add("RTCW native payload was not built with the pinned Android NDK r28c.");
        }

        JSONArray expected = manifest.optJSONArray("nativeLibrariesExpected");
        JSONArray packaged = manifest.optJSONArray("nativeLibrariesPackaged");
        if (!sameNames(expected, RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)
                || !sameNames(packaged, RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            blockers.add("RTCW native library manifest inventory does not match the required isolated SONAME set.");
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        for (String name : RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            File library = new File(nativeDir, name);
            if (!library.isFile() || !library.canRead()) {
                blockers.add("RTCW ARM64 library is missing: " + name);
                continue;
            }
            String expectedHash = hashes == null ? "" : hashes.optString(name, "");
            if (!expectedHash.matches("(?i)[0-9a-f]{64}")) {
                blockers.add("RTCW library has no SHA-256 provenance: " + name);
            } else {
                try {
                    if (!expectedHash.equalsIgnoreCase(sha256(library))) blockers.add("RTCW library hash mismatch: " + name);
                } catch (Exception failure) {
                    blockers.add("Could not verify RTCW library hash: " + name);
                }
            }
        }
        if (!manifest.optBoolean("nativeDeviceSmokeTested", false)) {
            warnings.add("RTCW native build is structurally verified; physical-device gameplay/audio/input testing is still pending.");
        }
        return new RtcwRuntimeStatus(blockers, warnings);
    }

    public String summary() {
        return ready ? "RTCW ARM64 runtime ready." : (blockers.isEmpty() ? "RTCW not ready." : blockers.get(0));
    }

    private static void checkActivity(String name, List<String> blockers) {
        try {
            Class.forName(name, false, RtcwRuntimeStatus.class.getClassLoader());
        } catch (ClassNotFoundException failure) {
            blockers.add("RTCW Android host class is missing: " + name);
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(RtcwRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (output.size() + count > 65536) return null;
                output.write(buffer, 0, count);
            }
            if (output.size() == 0) return null;
            return new JSONObject(output.toString(java.nio.charset.StandardCharsets.UTF_8.name()));
        } catch (Exception ignored) {
            return null;
        }
    }

    private static boolean sameNames(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        java.util.HashSet<String> actual = new java.util.HashSet<>();
        for (int i = 0; i < array.length(); i++) actual.add(array.optString(i, ""));
        return actual.equals(new java.util.HashSet<>(expected));
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = new java.io.FileInputStream(file)) {
            byte[] buffer = new byte[65536];
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        StringBuilder text = new StringBuilder(64);
        for (byte value : digest.digest()) text.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
        return text.toString();
    }
}