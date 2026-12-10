package com.oagin.app.engine.ioquake3;

import android.app.Activity;
import android.content.Context;
import android.content.ComponentName;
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
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipFile;

/** Verifies provenance and actual ELF payload; never treats ABI configuration as a completed runtime. */
public final class Ioquake3RuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private Ioquake3RuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static Ioquake3RuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new Ioquake3RuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < Ioquake3RuntimeSpec.MIN_ANDROID_API) blockers.add("ioquake3 requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("ioquake3 requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("ioquake3 SDL Activity/JNI namespace is not packaged correctly.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("ioquake3 runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("ioquake3 provenance schema is unsupported.");
            if (!"1.36".equals(manifest.optString("upstreamVersion", ""))) blockers.add("ioquake3 source version is not the reviewed 1.36 tree.");
            if (!"18c8e7dcd42d1d4c31189020fcd0a4178ffbee9bb43c322cdc8d8f2cbc0e0023".equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("ioquake3 source archive provenance hash does not match.");
            }
            if (!"2.32.10".equals(manifest.optString("sdlVersion", ""))
                    || !"5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165".equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                blockers.add("ioquake3 SDL 2.32.10 source provenance does not match.");
            }
            if (!Ioquake3RuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                    || !Ioquake3RuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !Ioquake3RuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("ioquake3 SDL SONAME, loader token or Java/JNI package differs from its unique namespace.");
            }
            if (!Ioquake3RuntimeSpec.ENGINE_SONAME.equals(manifest.optString("engineSoname", ""))) blockers.add("ioquake3 engine SONAME differs from the Activity contract.");
            if (!"OpenGL ES 2.0".equals(manifest.optString("androidGraphicsApi", ""))
                    || manifest.optInt("glesBackendMajor", -1) != 2 || manifest.optBoolean("rendererDlOpen", true)) {
                blockers.add("ioquake3 Android build must statically link the GLES2 renderer and request an ES2 context.");
            }
            if (!"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersionRequired", ""))) {
                blockers.add("ioquake3 required NDK provenance differs from the reviewed 28.2.13676358 toolchain.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false)
                    && !"28.2.13676358".equals(manifest.optString("nativeBuildNdkVersion", ""))) {
                blockers.add("ioquake3 native build was not attested with the required NDK version.");
            }
            if (!manifest.optBoolean("sdlJavaJniNamespaceRelocated", false)) blockers.add("SDL Java/JNI package relocation has not been verified.");
            if (!manifest.optBoolean("sourceCmakePatched", false)) blockers.add("ioquake3 Android CMake source preparation has not been verified.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("ioquake3 Android ARM64 native build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("ioquake3 native libraries have not passed 16 KB ELF segment alignment checks.");
            if (!manifest.optBoolean("androidApi29BuildVerified", false)) blockers.add("ioquake3 Android API 29 NDK build has not been verified.");
            if (!manifest.optBoolean("nativeEntryPointVerified", false)) blockers.add("ioquake3 SDL_main exported entry point has not been verified.");
            if (!manifest.optBoolean("nativeSonameInventoryVerified", false)) blockers.add("ioquake3 native SONAME and DT_NEEDED inventory has not been verified.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) blockers.add("Commercial Quake III game data must not be bundled with the runtime.");
            List<String> expectedLibraries = readInventory(manifest.optJSONArray("nativeLibrariesExpected"));
            List<String> packagedLibraries = readInventory(manifest.optJSONArray("nativeLibrariesPackaged"));
            boolean expectedInventoryValid = Ioquake3RuntimeSpec.isValidNativeLibraryInventory(expectedLibraries);
            if (!expectedInventoryValid) {
                blockers.add("ioquake3 expected native library inventory is incomplete or contains an unsupported library.");
            }
            if (!Ioquake3RuntimeSpec.sameNativeLibraryInventory(expectedLibraries, packagedLibraries)) {
                blockers.add("ioquake3 packaged ARM64 native library inventory differs from its verified expected inventory.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false)) {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                List<String> librariesToVerify = expectedInventoryValid
                        ? expectedLibraries : Ioquake3RuntimeSpec.REQUIRED_NATIVE_LIBRARIES;
                if (hashes == null || hashes.length() != librariesToVerify.size()) {
                    blockers.add("ioquake3 native SHA-256 inventory is incomplete.");
                } else {
                    for (String library : librariesToVerify) {
                        String expected = hashes.optString(library, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("ioquake3 manifest has an invalid hash for " + library);
                            continue;
                        }
                        try {
                            if (!isAarch64LibraryAvailable(context, nativeDir, library)) {
                                blockers.add("ioquake3 native library is missing or not ELF64/AArch64: " + library);
                            } else if (!expected.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, library))) {
                                blockers.add("ioquake3 native library hash mismatch: " + library);
                            }
                        } catch (IOException e) { blockers.add("Could not verify ioquake3 native library: " + library); }
                    }
                }
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) warnings.add("Physical Android renderer/audio/input and lifecycle smoke testing has not been recorded.");
        }
        return new Ioquake3RuntimeStatus(blockers, warnings, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "ioquake3 ARM64 GLES2 runtime verified" : "ioquake3 runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(Ioquake3RuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(Ioquake3RuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(activity) || !sdl.isAssignableFrom(activity)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, Ioquake3RuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":ioquake3").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException e) {
            return false;
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Ioquake3RuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static List<String> readInventory(JSONArray array) {
        if (array == null) return null;
        List<String> result = new ArrayList<>(array.length());
        for (int i = 0; i < array.length(); i++) {
            Object value = array.opt(i);
            if (!(value instanceof String)) return null;
            result.add((String) value);
        }
        return result;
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
