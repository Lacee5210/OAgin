package com.oagin.app.engine.chocolate;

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

/** Fail-closed verification of the complete Chocolate Doom ARM64 runtime bundle. */
public final class ChocolateDoomRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private ChocolateDoomRuntimeStatus(List<String> blockers, List<String> warnings, String nativeLibraryDirectory) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = blockers.isEmpty();
        this.nativeLibraryDirectory = nativeLibraryDirectory;
    }

    public static ChocolateDoomRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new ChocolateDoomRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < ChocolateDoomRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("Chocolate Doom requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("Chocolate Doom ARM64 runtime requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("Chocolate Doom SDL Activity is not packaged correctly.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("Chocolate Doom runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("Chocolate Doom provenance schema is unsupported.");
            if (!"Chocolate Doom Android native runtime".equals(manifest.optString("runtime", ""))) {
                blockers.add("Chocolate Doom provenance identifies an unexpected runtime.");
            }
            if (!"3.1.1".equals(manifest.optString("upstreamVersion", ""))) blockers.add("Chocolate Doom upstream version does not match the reviewed source.");
            if (!"2.32.10".equals(manifest.optString("sdlVersion", ""))) blockers.add("SDL version does not match the pinned Android Java/native source.");
            if (!"28103163063ff1485a91321136cb57dd8ee4455c750f8e75eeb00566825bca96".equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("Chocolate Doom provenance does not match the reviewed 3.1.1 source archive.");
            }
            if (!"5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165".equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                blockers.add("Chocolate Doom provenance does not match the pinned SDL 2.32.10 Android source.");
            }
            if (!"libCDSL.so".equals(manifest.optString("sdlSoname", ""))
                    || !"CDSL".equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !"com.oagin.chocdoom.sdl".equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("Chocolate Doom SDL SONAME, loader and relocated JNI package do not match.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("Chocolate Doom ARM64 build is not recorded.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("Chocolate Doom native ARM64 build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("Chocolate Doom native libraries have not passed 16 KB ELF alignment checks.");
            if (manifest.optBoolean("nativeBuildCompleted", false)
                    && !"oagin-cmake-android-ndk".equals(manifest.optString("nativeBuildMethod", ""))) {
                blockers.add("Chocolate Doom native build was not produced by the reviewed OAgin Android NDK pipeline.");
            }
            if (!manifest.optBoolean("androidApi29Verified", false)) warnings.add("Android API 29 device testing is still pending.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) blockers.add("Commercial game data must not be bundled in the Chocolate Doom runtime.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), ChocolateDoomRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("Chocolate Doom expected native library inventory does not match the OAgin runtime contract.");
            }
            JSONArray packaged = manifest.optJSONArray("nativeLibrariesPackaged");
            if (!sameInventory(packaged, ChocolateDoomRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("Chocolate Doom packaged native library inventory is incomplete.");
            } else {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                if (hashes == null || hashes.length() != ChocolateDoomRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("Chocolate Doom native library SHA-256 inventory is incomplete.");
                } else {
                    String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                    for (String name : ChocolateDoomRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(name, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("Chocolate Doom provenance has an invalid hash for " + name);
                        } else {
                            try {
                                if (!isAarch64LibraryAvailable(context, nativeDir, name)) {
                                    blockers.add("Chocolate Doom ARM64 shared library is missing or invalid: " + name);
                                } else if (!expected.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, name))) {
                                    blockers.add("Chocolate Doom native library SHA-256 mismatch: " + name);
                                }
                            } catch (IOException e) {
                                blockers.add("Could not verify Chocolate Doom native library: " + name);
                            }
                        }
                    }
                }
            }
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        return new ChocolateDoomRuntimeStatus(blockers, warnings, nativeDir == null ? "" : nativeDir);
    }

    public String summary() {
        return ready ? "Chocolate Doom ARM64 runtime verified" : "Chocolate Doom runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(ChocolateDoomRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(ChocolateDoomRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(sdl) && Activity.class.isAssignableFrom(activity)
                    && sdl.isAssignableFrom(activity);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(ChocolateDoomRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        List<String> actual = new ArrayList<>();
        for (int i = 0; i < array.length(); i++) actual.add(array.optString(i, ""));
        Collections.sort(actual);
        List<String> sorted = new ArrayList<>(expected);
        Collections.sort(sorted);
        return actual.equals(sorted);
    }

    private static boolean isAarch64LibraryAvailable(Context context, String nativeDir, String fileName) throws IOException {
        File file = nativeDir == null ? null : new File(nativeDir, fileName);
        if (file != null && file.isFile()) return NativeElfInspector.isAarch64Elf(file);
        try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
            java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + fileName);
            if (entry == null) return false;
            try (InputStream input = apk.getInputStream(entry)) { return NativeElfInspector.isAarch64Elf(input); }
        }
    }

    private static String sha256PackagedLibrary(Context context, String nativeDir, String fileName) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            File file = nativeDir == null ? null : new File(nativeDir, fileName);
            if (file != null && file.isFile()) {
                try (InputStream input = new java.io.FileInputStream(file)) { updateDigest(input, digest); }
            } else {
                try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                    java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + fileName);
                    if (entry == null) throw new IOException("Missing APK native entry: " + fileName);
                    try (InputStream input = apk.getInputStream(entry)) { updateDigest(input, digest); }
                }
            }
            StringBuilder result = new StringBuilder();
            for (byte value : digest.digest()) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IOException("SHA-256 is unavailable.", e);
        }
    }

    private static void updateDigest(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }
}
