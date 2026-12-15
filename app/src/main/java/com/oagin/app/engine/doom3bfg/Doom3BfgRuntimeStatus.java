package com.oagin.app.engine.doom3bfg;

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

/** Verifies the OAgin BFG host, provenance, all ARM64 DSOs and the device ABI before launch. */
public final class Doom3BfgRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private Doom3BfgRuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static Doom3BfgRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new Doom3BfgRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < Doom3BfgRuntimeSpec.MIN_ANDROID_API) blockers.add("DOOM 3 BFG requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("DOOM 3 BFG requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("The OAgin-owned BFG Activity/JNI host is missing or is not isolated in :doom3bfg.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("DOOM 3 BFG runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("DOOM 3 BFG provenance schema is unsupported.");
            String upstreamVersion = manifest.optString("upstreamVersion", manifest.optString("upstreamBfgVersion", ""));
            if (!"1.4.0".equals(upstreamVersion)) blockers.add("DOOM 3 BFG source version differs from the reviewed RBDoom3BFG 1.4.0 tree.");
            if (!"com.oagin.doom3bfg.runtime".equals(manifest.optString("q3eJniPackage", ""))) blockers.add("BFG JNI exports are not relocated to the OAgin-owned package.");
            if (!manifest.optBoolean("q3eJniNamespaceRelocated", false)) blockers.add("BFG JNI namespace relocation was not attested by the isolated native build.");
            if (!manifest.optBoolean("androidLaunchHostIntegrated", false)) blockers.add("The OAgin BFG Activity/JNI host has not passed the package integration gate.");
            if (!manifest.optBoolean("touchControlsIntegrated", manifest.optBoolean("androidTouchControlsIntegrated", false))) blockers.add("The OAgin FPS touch-control bridge is not attested.");
            if (!manifest.optBoolean("gameDataInspectorIntegrated", false)) blockers.add("The BFG resource-container inspector is not attested.");
            if (!manifest.optBoolean("commercialGameDataBundled", false)) blockers.add("Commercial DOOM 3 BFG game data must not be bundled.");
            if (manifest.optBoolean("nativeBuildCompleted", false) != true) blockers.add("The DOOM 3 BFG ARM64 native build has not completed.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("BFG native libraries have not passed 16 KB ELF segment alignment checks.");
            if (!manifest.optBoolean("nativeSonameInventoryVerified", false)) blockers.add("BFG native SONAME and dependency closure has not been verified.");
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("BFG native build ABI is not arm64-v8a.");
            if (!"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersion", ""))) blockers.add("BFG native build does not use the verified NDK r28c toolchain.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) blockers.add("BFG expected native library inventory is incomplete.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) blockers.add("BFG packaged native library inventory is incomplete.");
            if (manifest.optBoolean("nativeBuildCompleted", false)) {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                if (hashes == null || hashes.length() != Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("BFG native SHA-256 inventory is incomplete.");
                } else {
                    for (String library : Doom3BfgRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(library, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("BFG manifest has an invalid hash for " + library);
                            continue;
                        }
                        try {
                            if (!isAarch64LibraryAvailable(context, nativeDir, library)) blockers.add("BFG native library is missing or not ELF64/AArch64: " + library);
                            else if (!expected.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, library))) blockers.add("BFG native library hash mismatch: " + library);
                        } catch (IOException error) {
                            blockers.add("Could not verify BFG native library: " + library);
                        }
                    }
                }
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) {
                warnings.add("Physical ARM64 launch, GLES3, audio, touch and suspend/resume smoke testing has not been recorded.");
            }
        }
        return new Doom3BfgRuntimeStatus(blockers, warnings, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "DOOM 3 BFG ARM64 runtime verified" : "DOOM 3 BFG runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> activityClass = Class.forName(Doom3BfgRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            Class<?> jniClass = Class.forName("com.oagin.doom3bfg.runtime.Q3EJNI", false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(activityClass) || jniClass.getDeclaredMethods().length < 20) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, Doom3BfgRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + Doom3BfgRuntimeSpec.PROCESS_SUFFIX).equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException error) {
            return false;
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Doom3BfgRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception error) {
            return null;
        }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) if (!actual.add(array.optString(i, ""))) return false;
        return actual.equals(new HashSet<>(expected));
    }

    private static boolean isAarch64LibraryAvailable(Context context, String nativeDir, String name) throws IOException {
        File file = nativeDir == null ? null : new File(nativeDir, name);
        if (file != null && file.isFile()) return NativeElfInspector.isAarch64Elf(file);
        try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
            java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
            if (entry == null) return false;
            try (InputStream in = apk.getInputStream(entry)) { return NativeElfInspector.isAarch64Elf(in); }
        }
    }

    private static String sha256PackagedLibrary(Context context, String nativeDir, String name) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            File file = nativeDir == null ? null : new File(nativeDir, name);
            if (file != null && file.isFile()) {
                try (InputStream in = new FileInputStream(file)) { updateDigest(in, digest); }
            } else {
                try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                    java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                    if (entry == null) throw new IOException("Missing APK library: " + name);
                    try (InputStream in = apk.getInputStream(entry)) { updateDigest(in, digest); }
                }
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (java.security.NoSuchAlgorithmException error) {
            throw new IOException("SHA-256 is unavailable.", error);
        }
    }

    private static void updateDigest(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }
}
