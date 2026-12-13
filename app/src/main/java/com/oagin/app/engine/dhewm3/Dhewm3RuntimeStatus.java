package com.oagin.app.engine.dhewm3;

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

/** Checks provenance, explicit offline policy and every actual native ELF/hash before launch. */
public final class Dhewm3RuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private Dhewm3RuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static Dhewm3RuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new Dhewm3RuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < Dhewm3RuntimeSpec.MIN_ANDROID_API) blockers.add("dhewm3 requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("dhewm3 requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("dhewm3 SDL Activity/JNI namespace is not packaged correctly.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("dhewm3 runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("dhewm3 provenance schema is unsupported.");
            if (!"1.5.5".equals(manifest.optString("upstreamVersion", ""))) blockers.add("dhewm3 source version is not the reviewed 1.5.5 tree.");
            if (!"cf8bc8f502b5d6a9ed86e63bb5cb71b8eb273002b84e201ab1b6f703ce720600".equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("dhewm3 source archive provenance hash does not match.");
            }
            if (!"2.32.10".equals(manifest.optString("sdlVersion", ""))
                    || !"5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165".equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                blockers.add("dhewm3 SDL source provenance differs from the pinned SDL 2.32.10 archive.");
            }
            if (!"1.25.2".equals(manifest.optString("openalSoftVersion", ""))
                    || !"fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894".equalsIgnoreCase(manifest.optString("openalSoftSourceArchiveSha256", ""))) {
                blockers.add("dhewm3 OpenAL Soft source provenance differs from the pinned 1.25.2 archive.");
            }
            if (!Dhewm3RuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                    || !Dhewm3RuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !Dhewm3RuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("dhewm3 SDL SONAME, loader token or Java/JNI package differs from its unique namespace.");
            }
            if (!Dhewm3RuntimeSpec.BASE_ENGINE_SONAME.equals(manifest.optString("baseEngineSoname", ""))
                    || !Dhewm3RuntimeSpec.ROE_ENGINE_SONAME.equals(manifest.optString("roeEngineSoname", ""))) {
                blockers.add("dhewm3 engine SONAME inventory differs from the launch Activity contract.");
            }
            if (!"GL4ES static over SDL GLES2".equals(manifest.optString("rendererBackend", ""))) blockers.add("dhewm3 Android renderer must statically link GL4ES over an SDL GLES2 context.");
            if (!manifest.optBoolean("networkingCompiledOut", false) || manifest.optBoolean("multiplayerSupported", true)) {
                blockers.add("dhewm3 must be built with networking compiled out; only offline single-player is permitted.");
            }
            if (!manifest.optBoolean("sdlJavaJniNamespaceRelocated", false)) blockers.add("dhewm3 SDL Java/JNI package relocation has not been verified.");
            if (!manifest.optBoolean("sourceCmakePatched", false)) blockers.add("dhewm3 Android CMake source preparation has not been verified.");
            if (!manifest.optBoolean("offlineNetworkStubVerified", false)) blockers.add("dhewm3 Android networking-disabled stub has not been verified.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("dhewm3 Android ARM64 native build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("dhewm3 native libraries have not passed 16 KB ELF segment alignment checks.");
            if (!manifest.optBoolean("androidApi29BuildVerified", false)) blockers.add("dhewm3 Android API 29 NDK build has not been verified.");
            if (!manifest.optBoolean("nativeEntryPointVerified", false)) blockers.add("dhewm3 SDL_main export has not been verified.");
            if (!manifest.optBoolean("nativeSonameInventoryVerified", false)) blockers.add("dhewm3 native SONAME and DT_NEEDED inventory has not been verified.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) blockers.add("Commercial DOOM 3 PK4 files must not be bundled with the runtime.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), Dhewm3RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("dhewm3 expected native library inventory is incomplete or differs from the runtime contract.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), Dhewm3RuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("dhewm3 packaged ARM64 native library inventory is incomplete.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false)) {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                if (hashes == null || hashes.length() != Dhewm3RuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("dhewm3 native SHA-256 inventory is incomplete.");
                } else {
                    for (String library : Dhewm3RuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(library, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("dhewm3 manifest has an invalid hash for " + library);
                            continue;
                        }
                        try {
                            if (!isAarch64LibraryAvailable(context, nativeDir, library)) blockers.add("dhewm3 native library is missing or not ELF64/AArch64: " + library);
                            else if (!expected.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, library))) blockers.add("dhewm3 native library hash mismatch: " + library);
                        } catch (IOException e) { blockers.add("Could not verify dhewm3 native library: " + library); }
                    }
                }
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) warnings.add("Physical Android rendering, audio, touch input and suspend/resume smoke testing has not been recorded.");
        }
        return new Dhewm3RuntimeStatus(blockers, warnings, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "dhewm3 ARM64 offline runtime verified" : "dhewm3 runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(Dhewm3RuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(Dhewm3RuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(activity) || !sdl.isAssignableFrom(activity)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(new ComponentName(context, Dhewm3RuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":dhewm3").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Dhewm3RuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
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
            StringBuilder out = new StringBuilder(64);
            for (byte value : digest.digest()) out.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return out.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }

    private static void updateDigest(InputStream in, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024]; int count;
        while ((count = in.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }
}
