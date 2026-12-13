package com.oagin.app.engine.quakespasm;

import android.app.Activity;
import android.content.Context;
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

/** Distinguishes QuakeSpasm source integration from a verified Android ARM64 renderer/runtime. */
public final class QuakeSpasmRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private QuakeSpasmRuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static QuakeSpasmRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new QuakeSpasmRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < QuakeSpasmRuntimeSpec.MIN_ANDROID_API) blockers.add("QuakeSpasm requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("QuakeSpasm requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("QuakeSpasm SDL Activity/JNI namespace is not packaged correctly.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("QuakeSpasm runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("QuakeSpasm provenance schema is unsupported.");
            if (!"0.97.1".equals(manifest.optString("upstreamVersion", ""))) blockers.add("QuakeSpasm upstream source version is not the reviewed 0.97.1 source.");
            if (!"17f52bc708d4c5cf4c7caabb2a53e3711b2ef74fdd0cdfa0eed1daa73844c4a4".equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("QuakeSpasm source archive provenance hash does not match.");
            }
            if (!"2.32.10".equals(manifest.optString("sdlVersion", ""))
                    || !"5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165".equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
                blockers.add("QuakeSpasm SDL 2.32.10 source provenance does not match.");
            }
            if (!QuakeSpasmRuntimeSpec.SDL_SONAME.equals(manifest.optString("sdlSoname", ""))
                    || !QuakeSpasmRuntimeSpec.SDL_LOAD_LIBRARY_NAME.equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !QuakeSpasmRuntimeSpec.SDL_JAVA_PACKAGE.equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("QuakeSpasm SDL SONAME, Java loader or JNI package differs from its unique namespace.");
            }
            if (!"GL4ES".equals(manifest.optString("renderer", "")) || manifest.optInt("glesBackendMajor", -1) != 2) {
                blockers.add("QuakeSpasm GL4ES GLES2 renderer declaration is missing.");
            }
            if (!manifest.optBoolean("gl4esStaticLink", false)) blockers.add("GL4ES must be statically linked into the QuakeSpasm engine to avoid libGL basename collisions.");
            if (!manifest.optBoolean("gl4esSourceVerified", false)) blockers.add("A full, reviewed GL4ES Git checkout and pinned 40-character commit have not been supplied.");
            String gl4esCommit = manifest.optString("gl4esCommit", "");
            if (manifest.optBoolean("gl4esSourceVerified", false) && !gl4esCommit.matches("(?i)[0-9a-f]{40}")) {
                blockers.add("GL4ES source commit is not pinned to a full Git SHA.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("QuakeSpasm ARM64 ABI is not recorded.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("QuakeSpasm Android ARM64 native build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("QuakeSpasm native libraries have not passed 16 KB ELF segment alignment checks.");
            if (!manifest.optBoolean("androidApi29BuildVerified", false)) blockers.add("QuakeSpasm API 29 Android NDK build has not been verified.");
            if (!manifest.optBoolean("gl4esContextInitVerified", false)) blockers.add("GL4ES explicit initialization after SDL GLES2 context creation has not been build-verified.");
            if (!manifest.optBoolean("commercialGameDataBundled", false)) blockers.add("Commercial Quake PAK game data must not be bundled with the runtime.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), QuakeSpasmRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("QuakeSpasm expected native library inventory is incomplete or differs from the runtime contract.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), QuakeSpasmRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("QuakeSpasm packaged ARM64 native library inventory is incomplete.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false)) {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                if (hashes == null || hashes.length() != QuakeSpasmRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("QuakeSpasm native SHA-256 inventory is incomplete.");
                } else {
                    for (String library : QuakeSpasmRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(library, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("QuakeSpasm manifest has an invalid hash for " + library);
                            continue;
                        }
                        try {
                            if (!isAarch64LibraryAvailable(context, nativeDir, library)) {
                                blockers.add("QuakeSpasm ARM64 library is missing or not ELF64/AArch64: " + library);
                            } else if (!expected.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, library))) {
                                blockers.add("QuakeSpasm native library hash mismatch: " + library);
                            }
                        } catch (IOException e) { blockers.add("Could not verify QuakeSpasm native library: " + library); }
                    }
                }
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) warnings.add("Physical Android renderer/audio/input smoke testing has not been recorded.");
        }
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        return new QuakeSpasmRuntimeStatus(blockers, warnings, nativeDir);
    }

    public String summary() {
        return ready ? "QuakeSpasm ARM64 + GL4ES runtime verified" : "QuakeSpasm runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(QuakeSpasmRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> activity = Class.forName(QuakeSpasmRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(sdl) && Activity.class.isAssignableFrom(activity) && sdl.isAssignableFrom(activity);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(QuakeSpasmRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        java.util.Set<String> actual = new java.util.HashSet<>();
        for (int i = 0; i < array.length(); i++) if (!actual.add(array.optString(i, ""))) return false;
        return actual.equals(new java.util.HashSet<>(expected));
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
