package com.oagin.app.engine.uhexen2;

import android.app.Activity;
import android.content.Context;
import android.os.Build;

import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipFile;

/** Fail-closed verification: experimental upstream SDL2 patch is not runtime-ready by itself. */
public final class UHexen2RuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private UHexen2RuntimeStatus(List<String> blockers, List<String> warnings, String nativeLibraryDirectory) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = blockers.isEmpty();
        this.nativeLibraryDirectory = nativeLibraryDirectory;
    }

    public static UHexen2RuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new UHexen2RuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < UHexen2RuntimeSpec.MIN_ANDROID_API) {
            blockers.add("uHexen2 requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("uHexen2 runtime requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("uHexen2 SDL Activity or relocated SDL Java package is not packaged correctly.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("uHexen2 provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("uHexen2 provenance schema is unsupported.");
            if (!"1.5.10".equals(manifest.optString("upstreamVersion", ""))) blockers.add("uHexen2 source version differs from the reviewed 1.5.10 snapshot.");
            if (!"2.32.10".equals(manifest.optString("sdlVersion", ""))) blockers.add("uHexen2 SDL2 version differs from the pinned source.");
            if (!"4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71".equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("uHexen2 provenance does not match the reviewed upstream source archive.");
            }
            if (!"5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165".equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                blockers.add("uHexen2 provenance does not match the pinned SDL2 source archive.");
            }
            if (!UHexen2RuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                    || !UHexen2RuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !UHexen2RuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("uHexen2 SDL SONAME, load-library token and Java/JNI namespace do not match.");
            }
            if (!manifest.optBoolean("upstreamSdl2PatchExperimental", false)) blockers.add("uHexen2 must retain the upstream experimental-SDL2 provenance warning.");
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("uHexen2 ARM64 native build is not recorded.");
            if (!manifest.optBoolean("androidApi29Verified", false)) blockers.add("uHexen2 Android API 29 target has not been verified by the native build pipeline.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("uHexen2 Android ARM64 native build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("uHexen2 native libraries have not passed 16 KB ELF segment-alignment checks.");
            if (manifest.optBoolean("nativeBuildCompleted", false)
                    && !"oagin-ndk-make-sdl2".equals(manifest.optString("nativeBuildMethod", ""))) {
                blockers.add("uHexen2 native build was not produced by the reviewed OAgin NDK pipeline.");
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) warnings.add("No real Android device smoke test has been recorded.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) blockers.add("Commercial Hexen II data must not be bundled in the runtime module.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), UHexen2RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("uHexen2 expected native library inventory does not match the runtime contract.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), UHexen2RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("uHexen2 ARM64 native library package inventory is incomplete.");
            } else if (manifest.optBoolean("nativeBuildCompleted", false)) {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                if (hashes == null || hashes.length() != UHexen2RuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("uHexen2 native library hashes are missing from provenance.");
                } else {
                    String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                    for (String name : UHexen2RuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(name, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("uHexen2 provenance has an invalid SHA-256 for " + name);
                        } else {
                            try {
                                if (!isAarch64LibraryAvailable(context, nativeDir, name)) {
                                    blockers.add("uHexen2 ARM64 shared library is missing or invalid: " + name);
                                } else if (!expected.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, name))) {
                                    blockers.add("uHexen2 native library SHA-256 mismatch: " + name);
                                }
                            } catch (IOException e) {
                                blockers.add("Could not verify uHexen2 native library: " + name);
                            }
                        }
                    }
                }
            }
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        return new UHexen2RuntimeStatus(blockers, warnings, nativeDir == null ? "" : nativeDir);
    }

    public String summary() {
        return ready ? "uHexen2 ARM64 runtime verified" : "uHexen2 runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(UHexen2RuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(UHexen2RuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(sdl) && Activity.class.isAssignableFrom(activity) && sdl.isAssignableFrom(activity);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(UHexen2RuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static boolean sameInventory(JSONArray actual, List<String> expected) {
        if (actual == null || actual.length() != expected.size()) return false;
        List<String> found = new ArrayList<>();
        for (int i = 0; i < actual.length(); i++) found.add(actual.optString(i, ""));
        Collections.sort(found);
        List<String> wanted = new ArrayList<>(expected);
        Collections.sort(wanted);
        return found.equals(wanted);
    }

    private static boolean isAarch64LibraryAvailable(Context context, String nativeDir, String name) throws IOException {
        File file = nativeDir == null ? null : new File(nativeDir, name);
        if (file != null && file.isFile()) return NativeElfInspector.isAarch64Elf(file);
        try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
            java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
            if (entry == null) return false;
            try (InputStream input = apk.getInputStream(entry)) { return NativeElfInspector.isAarch64Elf(input); }
        }
    }

    private static String sha256PackagedLibrary(Context context, String nativeDir, String name) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            File file = nativeDir == null ? null : new File(nativeDir, name);
            if (file != null && file.isFile()) {
                try (InputStream input = new java.io.FileInputStream(file)) { updateDigest(input, digest); }
            } else {
                try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                    java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                    if (entry == null) throw new IOException("Missing APK entry: " + name);
                    try (InputStream input = apk.getInputStream(entry)) { updateDigest(input, digest); }
                }
            }
            StringBuilder result = new StringBuilder();
            for (byte value : digest.digest()) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }

    private static void updateDigest(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }
}
