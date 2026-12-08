package com.oagin.app.engine.xash3d;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.content.pm.ConfigurationInfo;
import android.os.Build;

import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.zip.ZipFile;

/** Fail-closed launch readiness checks for the future Xash3D ARM64 module. */
public final class Xash3dRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private Xash3dRuntimeStatus(List<String> blockers, List<String> warnings, String nativeLibraryDirectory) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = blockers.isEmpty();
        this.nativeLibraryDirectory = nativeLibraryDirectory;
    }

    public static Xash3dRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new Xash3dRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < Xash3dRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("OAgin Xash3D integration requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("The runtime is ARM64-only, but this device does not advertise arm64-v8a.");
        if (!supportsGles2(context)) blockers.add("Xash3D Android requires OpenGL ES 2.0 or newer.");
        if (!isActivityAvailable(context)) blockers.add("The OAgin Xash3D Activity class is not available in this application.");

        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        for (String library : Xash3dRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            if (!isAarch64LibraryAvailable(context, nativeDir, library)) {
                blockers.add("Verified ARM64 native library is missing or invalid: " + System.mapLibraryName(library));
            }
        }
        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("Xash3D provenance manifest is missing. Import the complete upstream Android runtime first.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 2) blockers.add("Xash3D provenance schema version is unsupported.");
            if (!"libXSH2.so".equals(manifest.optString("sdlSoname", ""))
                    || !"XSH2".equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !"org.libsdl.app".equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("Xash3D SDL SONAME, Java loader and package metadata do not match this OAgin runtime.");
            }
            if (!"Xash3D FWGS Android native runtime".equals(manifest.optString("runtime", ""))) {
                blockers.add("Xash3D provenance does not identify the expected upstream Android runtime.");
            }
            String commit = manifest.optString("sourceCommit", "");
            if (!commit.matches("(?i)[0-9a-f]{40}")) blockers.add("Xash3D provenance does not record a full upstream Git commit.");
            if (!manifest.optBoolean("recursiveSubmodulesVerified", false)) blockers.add("Xash3D recursive Git submodules have not been verified.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("Xash3D ARM64 native build is not recorded as complete.");
            String sdlCommit = manifest.optString("sdlSourceCommit", "");
            if (!sdlCommit.matches("(?i)[0-9a-f]{40}")) blockers.add("Xash3D provenance does not record the SDL source commit.");
            if (!manifest.optBoolean("sdlJavaSourcesImported", false)) blockers.add("SDL Android Java sources have not been imported.");
            if (!manifest.optBoolean("oaginActivityImported", false)) blockers.add("OAgin XashActivity integration is not recorded as complete.");
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("Xash3D provenance does not identify an ARM64 build.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("Xash3D native libraries have not passed 16 KB ELF segment-alignment checks.");
            JSONArray expectedLibraries = manifest.optJSONArray("nativeLibrariesExpected");
            JSONArray packagedLibraries = manifest.optJSONArray("nativeLibrariesPackaged");
            if (!matchesLibraryInventory(expectedLibraries)
                    || !sameLibraryInventory(expectedLibraries, packagedLibraries)) {
                blockers.add("Xash3D provenance expected/packaged native-library inventories are invalid or inconsistent.");
            } else {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                if (hashes == null || hashes.length() != packagedLibraries.length()) {
                    blockers.add("Xash3D provenance does not contain a complete native-library SHA-256 inventory.");
                } else {
                    for (int i = 0; i < packagedLibraries.length(); i++) {
                        String fileName = packagedLibraries.optString(i, "");
                        if (!isAarch64LibraryAvailable(context, nativeDir, stripLibrarySuffix(fileName))) {
                            blockers.add("Xash3D packaged native library is missing or invalid: " + fileName);
                            continue;
                        }
                        String expectedHash = hashes.optString(fileName, "");
                        if (!expectedHash.matches("(?i)[0-9a-f]{64}")
                                || !expectedHash.equalsIgnoreCase(sha256PackagedLibrary(context, nativeDir, fileName))) {
                            blockers.add("Xash3D native-library SHA-256 mismatch: " + fileName);
                        }
                    }
                }
            }
            if (manifest.optBoolean("commercialGameDataBundled", true)) {
                blockers.add("Xash3D package must not include commercial game data.");
            }
        }
        return new Xash3dRuntimeStatus(blockers, warnings, nativeDir == null ? "" : nativeDir);
    }

    public String summary() {
        return ready ? "Xash3D FWGS ARM64 runtime verified" : blockers.get(0);
    }

    private static boolean supportsGles2(Context context) {
        try {
            Object service = context.getSystemService(Context.ACTIVITY_SERVICE);
            if (!(service instanceof ActivityManager)) return false;
            ConfigurationInfo info = ((ActivityManager) service).getDeviceConfigurationInfo();
            return info != null && info.reqGlEsVersion >= Xash3dRuntimeSpec.REQUIRED_GLES_VERSION;
        } catch (RuntimeException e) { return false; }
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> type = Class.forName(Xash3dRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(type);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static boolean isAarch64LibraryAvailable(Context context, String nativeDir, String library) {
        String fileName = System.mapLibraryName(library);
        File extracted = nativeDir == null ? null : new File(nativeDir, fileName);
        try {
            if (extracted != null && extracted.isFile()) return NativeElfInspector.isAarch64Elf(extracted);
            String apkPath = context.getApplicationInfo().sourceDir;
            if (apkPath == null) return false;
            try (ZipFile apk = new ZipFile(apkPath)) {
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + fileName);
                if (entry == null) return false;
                try (InputStream input = apk.getInputStream(entry)) { return NativeElfInspector.isAarch64Elf(input); }
            }
        } catch (IOException | RuntimeException e) { return false; }
    }

    private static String sha256PackagedLibrary(Context context, String nativeDir, String fileName) {
        try {
            InputStream stream = null;
            File extracted = nativeDir == null ? null : new File(nativeDir, fileName);
            if (extracted != null && extracted.isFile()) {
                stream = new java.io.FileInputStream(extracted);
            } else {
                String apkPath = context.getApplicationInfo().sourceDir;
                if (apkPath == null) return "";
                ZipFile apk = new ZipFile(apkPath);
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + fileName);
                if (entry == null) {
                    apk.close();
                    return "";
                }
                InputStream entryStream = apk.getInputStream(entry);
                stream = new java.io.FilterInputStream(entryStream) {
                    @Override public void close() throws IOException {
                        try { super.close(); } finally { apk.close(); }
                    }
                };
            }
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = stream) {
                byte[] buffer = new byte[16 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
            }
            byte[] bytes = digest.digest();
            StringBuilder result = new StringBuilder(bytes.length * 2);
            for (byte value : bytes) result.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (IOException | NoSuchAlgorithmException | RuntimeException e) {
            return "";
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Xash3dRuntimeSpec.PROVENANCE_ASSET)) {
            byte[] buffer = new byte[8192];
            java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream();
            int read;
            while ((read = input.read(buffer)) != -1) {
                if (output.size() + read > 128 * 1024) return null;
                output.write(buffer, 0, read);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static boolean matchesLibraryInventory(JSONArray value) {
        if (value == null || value.length() < Xash3dRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.length
                || value.length() > 64) return false;
        List<String> found = new ArrayList<>();
        for (int i = 0; i < value.length(); i++) {
            String item = value.optString(i, "");
            if (!item.matches("lib[A-Za-z0-9_+-]+\\.so") || found.contains(item)) return false;
            found.add(item);
        }
        return found.contains("libXSH2.so") && found.contains("libxash.so");
    }

    private static boolean sameLibraryInventory(JSONArray expected, JSONArray packaged) {
        if (expected == null || packaged == null || expected.length() != packaged.length()) return false;
        List<String> left = new ArrayList<>();
        List<String> right = new ArrayList<>();
        for (int i = 0; i < expected.length(); i++) left.add(expected.optString(i, ""));
        for (int i = 0; i < packaged.length(); i++) right.add(packaged.optString(i, ""));
        Collections.sort(left);
        Collections.sort(right);
        return left.equals(right);
    }

    private static String stripLibrarySuffix(String fileName) {
        return fileName.startsWith("lib") && fileName.endsWith(".so")
                ? fileName.substring(3, fileName.length() - 3) : "";
    }
}
