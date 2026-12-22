package com.oagin.app.engine.rtcw;

import android.app.Activity;
import android.content.Context;
import android.os.Build;

import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipFile;

/** Fails closed until the pinned RTCW native libraries and their SHA-256 provenance are packaged. */
public final class RtcwRuntimeStatus {
    public final boolean ready;
    public final boolean androidSdlHostVerified;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private RtcwRuntimeStatus(List<String> blockers, List<String> warnings, String nativeDirectory, boolean hostVerified) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDirectory;
        androidSdlHostVerified = hostVerified;
    }

    public static RtcwRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new RtcwRuntimeStatus(blockers, warnings, "", false);
        }
        if (Build.VERSION.SDK_INT < RtcwRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("RTCW Android runtime requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("RTCW runtime is ARM64-only; this device does not advertise arm64-v8a.");
        if (!isActivityAvailable(context)) blockers.add("RTCW SDL Android Activity is not packaged.");

        JSONObject manifest = readManifest(context);
        boolean hostVerified = manifest != null && manifest.optBoolean("androidSdlHostVerified", false);
        if (manifest == null) {
            blockers.add("RTCW runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("RTCW provenance schema version is unsupported.");
            if (!"Return to Castle Wolfenstein Android ARM64 single-player runtime".equals(manifest.optString("runtime", ""))) {
                blockers.add("RTCW provenance identifies an unexpected runtime.");
            }
            if (!"https://github.com/iortcw/iortcw".equals(manifest.optString("upstreamRepository", ""))
                    || !RtcwRuntimeSpec.IORTCW_COMMIT.equalsIgnoreCase(manifest.optString("sourceCommit", ""))) {
                blockers.add("RTCW iortcw source identity does not match the reviewed pin.");
            }
            if (!"https://github.com/Noneawe/3DsbsRTCW".equals(manifest.optString("androidPortRepository", ""))
                    || !RtcwRuntimeSpec.ANDROID_PORT_COMMIT.equalsIgnoreCase(manifest.optString("androidPortCommit", ""))) {
                blockers.add("RTCW Android port identity does not match the reviewed pin.");
            }
            if (!"libRTCWSL.so".equals(manifest.optString("sdlSoname", ""))
                    || !"RTCWSL".equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !"com.oagin.rtcw.sdl".equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("RTCW SDL SONAME, Java loader and namespace do not match the OAgin runtime.");
            }
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("RTCW ARM64 native build is not recorded as complete.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("RTCW native libraries have not passed 16 KB ELF alignment checks.");
            if (!manifest.optBoolean("androidActivityImported", false)) blockers.add("RTCW SDL Java/JNI namespace is not prepared.");
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("RTCW provenance does not identify an arm64-v8a build.");
            if (!"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersion", ""))) blockers.add("RTCW native NDK provenance is not 28.2.13676358.");
            if (!manifest.has("commercialGameDataBundled") || manifest.optBoolean("commercialGameDataBundled", true)) {
                blockers.add("RTCW runtime must explicitly confirm that commercial game data is not bundled.");
            }
            if (!hostVerified) warnings.add("RTCW ARM64 runtime is integrated, but physical-device gameplay and suspend/resume testing remain pending.");
            verifyLibraries(context, manifest, blockers);
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        return new RtcwRuntimeStatus(blockers, warnings, nativeDir == null ? "" : nativeDir, hostVerified);
    }

    public String summary() {
        if (!ready) return "RTCW runtime is not ready: " + blockers.size() + " blocker(s).";
        return androidSdlHostVerified ? "RTCW ARM64 runtime and device smoke test verified"
                : "RTCW ARM64 native runtime verified; device smoke test pending";
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(RtcwRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> gate = Class.forName(RtcwRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            Class<?> host = Class.forName(RtcwRuntimeSpec.SDL_GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(sdl) && Activity.class.isAssignableFrom(gate) && sdl.isAssignableFrom(host);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(RtcwRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int read, total = 0;
            while ((read = input.read(buffer)) != -1) {
                if (read == 0) continue;
                total += read;
                if (total > 64 * 1024) return null;
                output.write(buffer, 0, read);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (IOException | JSONException e) { return null; }
    }

    private static void verifyLibraries(Context context, JSONObject manifest, List<String> blockers) {
        JSONArray expected = manifest.optJSONArray("nativeLibrariesExpected");
        JSONArray packaged = manifest.optJSONArray("nativeLibrariesPackaged");
        if (!sameInventory(expected, packaged) || expected == null || expected.length() != RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            blockers.add("RTCW expected/packaged native-library inventories are invalid.");
            return;
        }
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != expected.length()) {
            blockers.add("RTCW provenance does not contain a complete native SHA-256 inventory.");
            return;
        }
        String nativeDirectory = context.getApplicationInfo().nativeLibraryDir;
        for (String library : RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            String wanted = hashes.optString(library, "");
            if (!wanted.matches("(?i)[0-9a-f]{64}")) {
                blockers.add("RTCW provenance has no valid SHA-256 for " + library);
                continue;
            }
            try {
                String actual = hashPackagedLibrary(context, nativeDirectory, library);
                if (!wanted.equalsIgnoreCase(actual)) blockers.add("RTCW native SHA-256 mismatch: " + library);
                if (!isAarch64LibraryAvailable(context, nativeDirectory, library)) blockers.add("RTCW library is not a valid AArch64 ELF: " + library);
            } catch (IOException e) {
                blockers.add("Could not verify RTCW native library: " + library);
            }
        }
    }

    private static boolean sameInventory(JSONArray expected, JSONArray packaged) {
        if (expected == null || packaged == null || expected.length() != packaged.length()
                || expected.length() != RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) return false;
        java.util.Set<String> values = new java.util.HashSet<>();
        for (int i = 0; i < expected.length(); i++) {
            String name = expected.optString(i, "");
            if (!name.matches("lib[A-Za-z0-9_+.-]+\\.so") || !values.add(name)) return false;
        }
        if (!values.containsAll(RtcwRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) return false;
        for (int i = 0; i < packaged.length(); i++) if (!values.remove(packaged.optString(i, ""))) return false;
        return values.isEmpty();
    }

    private static boolean isAarch64LibraryAvailable(Context context, String nativeDir, String name) {
        File extracted = nativeDir == null ? null : new File(nativeDir, name);
        try {
            if (extracted != null && extracted.isFile()) return NativeElfInspector.isAarch64Elf(extracted);
            try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                if (entry == null) return false;
                try (InputStream input = apk.getInputStream(entry)) { return NativeElfInspector.isAarch64Elf(input); }
            }
        } catch (IOException e) { return false; }
    }

    private static String hashPackagedLibrary(Context context, String nativeDir, String name) throws IOException {
        MessageDigest digest;
        try { digest = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 unavailable", e); }
        File extracted = nativeDir == null ? null : new File(nativeDir, name);
        if (extracted != null && extracted.isFile()) {
            try (InputStream input = new FileInputStream(extracted)) { update(input, digest); }
        } else {
            try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                if (entry == null) throw new IOException("APK library is missing: " + name);
                try (InputStream input = apk.getInputStream(entry)) { update(input, digest); }
            }
        }
        StringBuilder out = new StringBuilder();
        for (byte value : digest.digest()) out.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return out.toString();
    }

    private static void update(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }
}
