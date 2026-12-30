package com.oagin.app.engine.openjk;

import android.app.Activity;
import android.content.Context;
import android.os.Build;


import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipFile;

/** Fail-closed checks for a complete, provenance-attested OpenJK ARM64 Android runtime. */
public final class OpenJkRuntimeStatus {
    public final boolean ready;
    public final boolean androidSdlHostVerified;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private OpenJkRuntimeStatus(List<String> blockers, List<String> warnings, String nativeLibraryDirectory,
                                boolean androidSdlHostVerified) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = blockers.isEmpty();
        this.nativeLibraryDirectory = nativeLibraryDirectory;
        this.androidSdlHostVerified = androidSdlHostVerified;
    }

    public static OpenJkRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new OpenJkRuntimeStatus(blockers, warnings, "", false);
        }
        if (Build.VERSION.SDK_INT < OpenJkRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("OAgin OpenJK integration requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("OpenJK runtime is ARM64-only, but this device does not advertise arm64-v8a.");
        if (!isActivityAvailable(context)) {
            blockers.add("OAgin OpenJK Android Activity is not packaged.");
        }

        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        for (String fileName : OpenJkRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            if (!isAarch64LibraryAvailable(context, nativeDir, fileName)) {
                blockers.add("Verified ARM64 native library is missing or invalid: " + fileName);
            }
        }

        JSONObject manifest = readManifest(context);
        boolean hostVerified = manifest != null && manifest.optBoolean("androidSdlHostVerified", false);
        if (manifest == null) {
            blockers.add("OpenJK provenance manifest is missing or invalid.");
        } else {
            if (!"libOJK2.so".equals(manifest.optString("sdlSoname", ""))
                    || !"OJK2".equals(manifest.optString("sdlLoadLibraryName", ""))
                    || !"com.oagin.openjk.sdl".equals(manifest.optString("sdlJavaPackage", ""))) {
                blockers.add("OpenJK SDL SONAME, Java loader and package metadata do not match this OAgin runtime.");
            }
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("OpenJK provenance schema version is unsupported.");
            if (!"OpenJK Android native runtime".equals(manifest.optString("runtime", ""))) {
                blockers.add("OpenJK provenance does not identify the expected native runtime.");
            }
            if (!"https://github.com/JACoders/OpenJK".equals(manifest.optString("upstreamRepository", ""))) {
                blockers.add("OpenJK provenance points to an unexpected upstream repository.");
            }
            if (!"f68fcd6815f4938a3bbbdf3005a9a7c71276c3d695bf15b528c847adaaf59295"
                    .equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("OpenJK provenance does not match the reviewed uploaded source archive.");
            }
            String sourceCommit = manifest.optString("sourceCommit", "");
            String sourceRevision = manifest.optString("sourceRevision", "");
            boolean gitRevisionValid = sourceCommit.matches("(?i)[0-9a-f]{40}");
            boolean archiveRevisionValid = ("archive-sha256:" + manifest.optString("sourceArchiveSha256", ""))
                    .equalsIgnoreCase(sourceRevision);
            if (!gitRevisionValid && !archiveRevisionValid) {
                blockers.add("OpenJK provenance has neither a full Git commit nor the reviewed source-archive revision.");
            }
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("OpenJK ARM64 native build is not recorded as complete.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("OpenJK native library has not passed 16 KB ELF alignment checks.");
            if (!manifest.optBoolean("androidActivityImported", false)) blockers.add("OpenJK Android Activity/native lifecycle integration is not verified.");
            if (!manifest.optBoolean("androidSdlHostVerified", false)) {
                warnings.add("OpenJK native libraries pass package checks, but first device gameplay/suspend-resume testing is still pending.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) {
                blockers.add("OpenJK provenance does not identify an ARM64 build.");
            }
            if (!matchesLibraryInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                    || !sameLibraryInventory(manifest.optJSONArray("nativeLibrariesExpected"),
                    manifest.optJSONArray("nativeLibrariesPackaged"))) {
                blockers.add("OpenJK provenance expected/packaged native-library inventories are invalid or inconsistent.");
            } else {
                JSONArray libraries = manifest.optJSONArray("nativeLibrariesPackaged");
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                if (hashes == null || hashes.length() != libraries.length()) {
                    blockers.add("OpenJK provenance does not contain a complete native-library SHA-256 inventory.");
                } else {
                    for (int i = 0; i < libraries.length(); i++) {
                        String fileName = libraries.optString(i, "");
                        String expected = hashes.optString(fileName, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("OpenJK provenance has no valid SHA-256 for " + fileName);
                        } else {
                            try {
                                String actual = sha256PackagedLibrary(context, nativeDir, fileName);
                                if (!expected.equalsIgnoreCase(actual)) blockers.add("OpenJK native-library SHA-256 mismatch: " + fileName);
                            } catch (IOException e) {
                                blockers.add("Could not hash packaged OpenJK native library: " + fileName);
                            }
                        }
                    }
                }
            }
            if (!"https://github.com/mvdevs/jk2mv".equals(manifest.optString("jk2mvSourceRepository", ""))
                    || !manifest.optString("jk2mvSourceCommit", "").matches("(?i)[0-9a-f]{40}")
                    || !"https://github.com/mvdevs/mvsdk".equals(manifest.optString("mvsdkSourceRepository", ""))
                    || !manifest.optString("mvsdkSourceCommit", "").matches("(?i)[0-9a-f]{40}")) {
                blockers.add("JK2MV/MVSDK provenance is missing or does not identify pinned source revisions.");
            }
            String jk2mvAssetProblem = verifyJk2MvAssets(context, manifest);
            if (jk2mvAssetProblem != null) blockers.add(jk2mvAssetProblem);
            if (!manifest.has("commercialGameDataBundled") || manifest.optBoolean("commercialGameDataBundled", true)) {
                blockers.add("OpenJK package must explicitly confirm that commercial game data is not bundled.");
            }
        }
        return new OpenJkRuntimeStatus(blockers, warnings, nativeDir == null ? "" : nativeDir, hostVerified);
    }

    public String summary() {
        if (!ready) return "OpenJK runtime is not ready: " + blockers.size() + " blocker(s).";
        return androidSdlHostVerified
                ? "OpenJK Android ARM64 runtime and device smoke test verified"
                : "OpenJK ARM64 native runtime verified; device smoke test pending";
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdlType = Class.forName(OpenJkRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> gateType = Class.forName(OpenJkRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            Class<?> hostType = Class.forName(OpenJkRuntimeSpec.SDL_GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(sdlType)
                    && Activity.class.isAssignableFrom(gateType)
                    && sdlType.isAssignableFrom(hostType);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static boolean isAarch64LibraryAvailable(Context context, String nativeDir, String fileName) {
        if (!fileName.matches("lib[A-Za-z0-9_.+-]+\\.so")) return false;
        File extracted = nativeDir == null ? null : new File(nativeDir, fileName);
        try {
            if (extracted != null && extracted.isFile()) return NativeElfInspector.isAarch64Elf(extracted);
            String apkPath = context.getApplicationInfo().sourceDir;
            if (apkPath == null) return false;
            try (ZipFile apk = new ZipFile(apkPath)) {
                java.util.zip.ZipEntry nativeEntry = apk.getEntry("lib/arm64-v8a/" + fileName);
                if (nativeEntry == null) return false;
                try (InputStream input = apk.getInputStream(nativeEntry)) { return NativeElfInspector.isAarch64Elf(input); }
            }
        } catch (IOException e) { return false; }
    }

    private static String verifyJk2MvAssets(Context context, JSONObject manifest) {
        final String expectedName = "oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3";
        if (!manifest.optBoolean("jk2mvAssetsBuilt", false)
                || !expectedName.equals(manifest.optString("jk2mvAssetsFileName", ""))
                || !"assetsmv.pk3".equals(manifest.optString("jk2mvAssetsStagedFileName", ""))) {
            return "JK2MV menu/compatibility PK3 is not recorded as built.";
        }
        String expectedHash = manifest.optString("jk2mvAssetsSha256", "");
        long expectedSize = manifest.optLong("jk2mvAssetsSize", -1L);
        if (!expectedHash.matches("(?i)[0-9a-f]{64}") || expectedSize < 22) {
            return "JK2MV menu/compatibility PK3 provenance is incomplete.";
        }

        // Match the source lock shipped with the app, not an arbitrary manifest field.
        try (InputStream lockInput = context.getAssets().open("openjk/jk2mv-source-lock.json");
             ByteArrayOutputStream lockBytes = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            int total = 0;
            while ((count = lockInput.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > 16 * 1024) return "JK2MV/MVSDK source lock is unexpectedly large.";
                lockBytes.write(buffer, 0, count);
            }
            JSONObject lock = new JSONObject(lockBytes.toString("UTF-8"));
            if (!expectedSource(lock, "jk2mv", manifest.optString("jk2mvSourceCommit", ""))
                    || !expectedSource(lock, "mvsdk", manifest.optString("mvsdkSourceCommit", ""))) {
                return "JK2MV/MVSDK source commits do not match the packaged source lock.";
            }
        } catch (IOException | JSONException e) {
            return "JK2MV/MVSDK source lock is missing or invalid.";
        }

        String apkPath = context.getApplicationInfo().sourceDir;
        if (apkPath == null) return "Cannot verify the packaged JK2MV menu/compatibility PK3.";
        String entryName = "assets/jk2mv/base/" + expectedName;
        try (ZipFile apk = new ZipFile(apkPath)) {
            java.util.zip.ZipEntry entry = apk.getEntry(entryName);
            if (entry == null || entry.getSize() != expectedSize) {
                return "Packaged JK2MV menu/compatibility PK3 is missing or has the wrong size.";
            }
            MessageDigest digest;
            try { digest = MessageDigest.getInstance("SHA-256"); }
            catch (NoSuchAlgorithmException e) { return "SHA-256 is unavailable for JK2MV asset verification."; }
            try (InputStream input = apk.getInputStream(entry)) {
                updateDigest(input, digest);
            }
            StringBuilder actual = new StringBuilder();
            for (byte item : digest.digest()) actual.append(String.format(Locale.ROOT, "%02x", item & 0xff));
            if (!expectedHash.equalsIgnoreCase(actual.toString())) {
                return "Packaged JK2MV menu/compatibility PK3 does not match its provenance SHA-256.";
            }
            return null;
        } catch (IOException e) {
            return "Could not read the packaged JK2MV menu/compatibility PK3.";
        }
    }

    private static boolean expectedSource(JSONObject lock, String key, String commit) {
        JSONObject source = lock.optJSONObject(key);
        return source != null
                && source.optString("commit", "").equalsIgnoreCase(commit)
                && commit.matches("(?i)[0-9a-f]{40}");
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(OpenJkRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            int total = 0;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > 64 * 1024) return null;
                output.write(buffer, 0, count);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (IOException | JSONException e) { return null; }
    }

    private static boolean matchesLibraryInventory(JSONArray libraries) {
        if (libraries == null || libraries.length() != OpenJkRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()
                || libraries.length() > 64) return false;
        java.util.Set<String> names = new java.util.HashSet<>();
        for (int i = 0; i < libraries.length(); i++) {
            String value = libraries.optString(i, "");
            if (!value.matches("lib[A-Za-z0-9_+.-]+\\.so") || !names.add(value)) return false;
        }
        return names.containsAll(OpenJkRuntimeSpec.REQUIRED_NATIVE_LIBRARIES);
    }

    private static boolean sameLibraryInventory(JSONArray first, JSONArray second) {
        if (first == null || second == null || first.length() != second.length()) return false;
        java.util.Set<String> names = new java.util.HashSet<>();
        for (int i = 0; i < first.length(); i++) names.add(first.optString(i, ""));
        if (names.size() != first.length()) return false;
        for (int i = 0; i < second.length(); i++) if (!names.remove(second.optString(i, ""))) return false;
        return names.isEmpty();
    }

    private static String sha256PackagedLibrary(Context context, String nativeDir, String fileName) throws IOException {
        MessageDigest digest;
        try { digest = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
        File extracted = nativeDir == null ? null : new File(nativeDir, fileName);
        if (extracted != null && extracted.isFile()) {
            try (InputStream input = new java.io.FileInputStream(extracted)) { updateDigest(input, digest); }
        } else {
            try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + fileName);
                if (entry == null) throw new IOException("Missing APK native entry: " + fileName);
                try (InputStream input = apk.getInputStream(entry)) { updateDigest(input, digest); }
            }
        }
        StringBuilder value = new StringBuilder();
        for (byte item : digest.digest()) value.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        return value.toString();
    }

    private static void updateDigest(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }
}
