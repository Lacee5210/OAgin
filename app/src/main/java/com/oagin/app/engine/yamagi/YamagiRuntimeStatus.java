package com.oagin.app.engine.yamagi;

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
import java.util.Set;
import java.util.zip.ZipFile;

/** Fails closed until the pinned Yamagi/SDL Android ARM64 build is independently attested. */
public final class YamagiRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private YamagiRuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static YamagiRuntimeStatus inspect(Context context) {
        List<String> errors = new ArrayList<>();
        List<String> notices = new ArrayList<>();
        if (context == null) {
            errors.add("Android application context is not initialized.");
            return new YamagiRuntimeStatus(errors, notices, "");
        }
        if (Build.VERSION.SDK_INT < 29) errors.add("Yamagi requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) errors.add("Yamagi requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) errors.add("Yamagi SDL Activity/JNI namespace or isolated process is not packaged correctly.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            errors.add("Yamagi runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) errors.add("Yamagi provenance schema is unsupported.");
            if (!YamagiRuntimeSpec.UPSTREAM_VERSION.equals(manifest.optString("upstreamVersion", ""))) {
                errors.add("Yamagi upstream source version is not the reviewed 8.70 source.");
            }
            if (!YamagiRuntimeSpec.SOURCE_ARCHIVE_SHA256.equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                errors.add("Yamagi source archive SHA-256 provenance does not match.");
            }
            if (!YamagiRuntimeSpec.SDL_VERSION.equals(manifest.optString("sdlVersion", ""))
                    || !YamagiRuntimeSpec.SDL_ARCHIVE_SHA256.equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                errors.add("Yamagi SDL 2.32.10 source provenance does not match.");
            }
            if (!YamagiRuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                    || !YamagiRuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !YamagiRuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
                errors.add("Yamagi SDL SONAME, loader name or relocated Java/JNI namespace is incorrect.");
            }
            if (!manifest.optBoolean("sdlJavaJniNamespaceRelocated", false)) errors.add("Yamagi SDL Java/JNI namespace relocation has not been verified.");
            if (!manifest.optBoolean("sourceCmakePatched", false)) errors.add("Yamagi Android CMake integration has not been verified.");
            if (!manifest.optBoolean("androidGles3RendererConfigured", false)) errors.add("Yamagi GLES3 renderer configuration has not been verified.");
            if (!"GLES3".equals(manifest.optString("renderer", ""))) errors.add("Yamagi renderer must be the GLES3 backend.");
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) errors.add("Yamagi ARM64 ABI is not recorded.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) errors.add("Yamagi Android ARM64 native build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) errors.add("Yamagi libraries have not passed 16 KB ELF segment alignment checks.");
            if (!manifest.optBoolean("androidApi29BuildVerified", false)) errors.add("Yamagi API 29 Android NDK build has not been verified.");
            if (!manifest.optBoolean("nativeLibrariesPackagedVerified", false)) errors.add("Yamagi ARM64 native libraries are not packaged and attested in this app build.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) errors.add("Commercial Quake II game data must never be bundled with the runtime.");
            if (manifest.optBoolean("externalModsEnabled", true)) errors.add("External Yamagi mods must remain disabled until their path isolation is verified.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                errors.add("Yamagi expected native library inventory is incomplete or incorrect.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                errors.add("Yamagi packaged ARM64 native library inventory is incomplete.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false) && manifest.optBoolean("nativeLibrariesPackagedVerified", false)) {
                verifyNativeLibraries(context, manifest, errors);
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) {
                notices.add("Physical Android GLES3, audio, input and lifecycle smoke testing has not been recorded.");
            }
        }
        return new YamagiRuntimeStatus(errors, notices, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "Yamagi Quake II ARM64 GLES3 runtime verified" : "Yamagi runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(YamagiRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(YamagiRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(activity) || !sdl.isAssignableFrom(activity)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, YamagiRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":yamagi").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException e) {
            return false;
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream in = context.getAssets().open(YamagiRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int count;
            while ((count = in.read(buffer)) != -1) if (count > 0) out.write(buffer, 0, count);
            return new JSONObject(out.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) if (!actual.add(array.optString(i, ""))) return false;
        return actual.equals(new HashSet<>(expected));
    }

    private static void verifyNativeLibraries(Context context, JSONObject manifest, List<String> errors) {
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            errors.add("Yamagi native library SHA-256 inventory is incomplete.");
            return;
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        for (String name : YamagiRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            String expected = hashes.optString(name, "");
            if (!expected.matches("(?i)[0-9a-f]{64}")) {
                errors.add("Yamagi manifest has an invalid SHA-256 for " + name);
                continue;
            }
            try {
                File file = nativeDir == null ? null : new File(nativeDir, name);
                if (file != null && file.isFile()) {
                    if (!NativeElfInspector.isAarch64Elf(file)) errors.add("Yamagi library is not ELF64/AArch64: " + name);
                    else if (!expected.equalsIgnoreCase(sha256(file))) errors.add("Yamagi library SHA-256 mismatch: " + name);
                } else {
                    try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                        java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                        if (entry == null) { errors.add("Yamagi library is missing from the APK: " + name); continue; }
                        try (InputStream in = apk.getInputStream(entry)) {
                            if (!NativeElfInspector.isAarch64Elf(in)) errors.add("Yamagi APK library is not ELF64/AArch64: " + name);
                        }
                        try (InputStream in = apk.getInputStream(entry)) {
                            if (!expected.equalsIgnoreCase(sha256(in))) errors.add("Yamagi APK library SHA-256 mismatch: " + name);
                        }
                    }
                }
            } catch (IOException e) { errors.add("Could not verify Yamagi native library: " + name); }
        }
    }

    private static String sha256(File file) throws IOException {
        try (InputStream in = new FileInputStream(file)) { return sha256(in); }
    }

    private static String sha256(InputStream in) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] buffer = new byte[16384]; int count;
            while ((count = in.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            StringBuilder out = new StringBuilder(64);
            for (byte value : digest.digest()) out.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
            return out.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }
}
