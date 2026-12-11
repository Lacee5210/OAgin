package com.oagin.app.engine.jk2mv;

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
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipFile;

/** Fail-closed validation of JK2MV's independently built ARM64 client/menu pair. */
public final class Jk2MvRuntimeStatus {
    public final boolean ready;
    public final boolean androidSdlHostVerified;
    public final List<String> blockers;
    public final List<String> warnings;
    public final Map<String, String> runtimeAssetSha256;
    public final String nativeLibraryDirectory;

    private Jk2MvRuntimeStatus(List<String> blockers, List<String> warnings,
                               Map<String, String> runtimeAssetSha256, String nativeLibraryDirectory,
                               boolean androidSdlHostVerified) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.runtimeAssetSha256 = Collections.unmodifiableMap(new LinkedHashMap<>(runtimeAssetSha256));
        this.nativeLibraryDirectory = nativeLibraryDirectory;
        this.androidSdlHostVerified = androidSdlHostVerified;
        this.ready = blockers.isEmpty();
    }

    public static Jk2MvRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        Map<String, String> assetHashes = new LinkedHashMap<>();
        if (context == null) {
            blockers.add("JK2MV Android application context is not initialized.");
            return new Jk2MvRuntimeStatus(blockers, warnings, assetHashes, "", false);
        }
        if (Build.VERSION.SDK_INT < Jk2MvRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("JK2MV runtime requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("JK2MV runtime is ARM64-only; this device does not advertise arm64-v8a.");
        if (!isActivityAvailable(context)) blockers.add("The shared SDL/OpenJK Android host is not packaged.");

        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        JSONObject manifest = readManifest(context);
        boolean hostVerified = manifest != null && manifest.optBoolean("androidSdlHostVerified", false);
        if (manifest == null) {
            blockers.add("JK2MV runtime provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1
                    || !"JK2MV Jedi Outcast Multiplayer Android native runtime".equals(manifest.optString("runtime", ""))) {
                blockers.add("JK2MV runtime manifest schema or identity is invalid.");
            }
            if (!"https://github.com/mvdevs/jk2mv".equals(manifest.optString("upstreamRepository", ""))
                    || !Jk2MvRuntimeSpec.UPSTREAM_COMMIT.equalsIgnoreCase(manifest.optString("sourceCommit", ""))) {
                blockers.add("JK2MV source provenance does not match the reviewed pinned revision.");
            }
            if (!"https://github.com/mvdevs/mvsdk".equals(manifest.optString("mvsdkRepository", ""))
                    || !Jk2MvRuntimeSpec.MVSDK_COMMIT.equalsIgnoreCase(manifest.optString("mvsdkCommit", ""))) {
                blockers.add("MVSdk submodule provenance does not match the reviewed pinned revision.");
            }
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("JK2MV ARM64 native build is not recorded as complete.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("JK2MV libraries have not passed 16 KB ELF alignment checks.");
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("JK2MV provenance does not identify an ARM64 build.");
            if (!"libOJK2.so".equals(manifest.optString("sdlSoname", ""))) blockers.add("JK2MV SDL2 SONAME does not match the imported OAgin SDL runtime.");
            JSONArray loadNames = manifest.optJSONArray("sdlLoadLibraryNames");
            if (loadNames == null || loadNames.length() != 4
                    || !"OJK2".equals(loadNames.optString(0))
                    || !"GL".equals(loadNames.optString(1))
                    || !"jk2mvmenu".equals(loadNames.optString(2))
                    || !"jk2mvmp".equals(loadNames.optString(3))) {
                blockers.add("JK2MV SDL load order must preload SDL2, GL4ES, menu module and multiplayer client.");
            }
            if (!matchesInventory(manifest.optJSONArray("nativeLibrariesExpected"), Jk2MvRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)
                    || !sameInventory(manifest.optJSONArray("nativeLibrariesExpected"),
                    manifest.optJSONArray("nativeLibrariesPackaged"))) {
                blockers.add("JK2MV expected/packaged native-library inventories are inconsistent.");
            } else {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                if (hashes == null || hashes.length() != Jk2MvRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("JK2MV native SHA-256 inventory is incomplete.");
                } else {
                    for (String name : Jk2MvRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(name, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("JK2MV provenance has no valid SHA-256 for " + name);
                        } else {
                            try {
                                if (!expected.equalsIgnoreCase(hashPackagedLibrary(context, nativeDir, name))) {
                                    blockers.add("JK2MV native-library SHA-256 mismatch: " + name);
                                }
                            } catch (IOException e) {
                                blockers.add("Could not verify packaged JK2MV library: " + name);
                            }
                        }
                    }
                }
            }
            if (!matchesInventory(manifest.optJSONArray("runtimeAssetsExpected"), Jk2MvRuntimeSpec.REQUIRED_RUNTIME_ASSETS)) {
                blockers.add("JK2MV runtime support asset inventory is incomplete.");
            } else {
                JSONObject hashes = manifest.optJSONObject("runtimeAssetSha256");
                if (hashes == null || hashes.length() != Jk2MvRuntimeSpec.REQUIRED_RUNTIME_ASSETS.size()) {
                    blockers.add("JK2MV runtime asset SHA-256 inventory is incomplete.");
                } else {
                    for (String name : Jk2MvRuntimeSpec.REQUIRED_RUNTIME_ASSETS) {
                        String expected = hashes.optString(name, "");
                        if (!expected.matches("(?i)[0-9a-f]{64}")) {
                            blockers.add("JK2MV support asset has no valid SHA-256: " + name);
                        } else {
                            try {
                                String actual = hashAsset(context, Jk2MvRuntimeSpec.RUNTIME_ASSET_ROOT + name);
                                if (!expected.equalsIgnoreCase(actual)) blockers.add("JK2MV support asset hash mismatch: " + name);
                                assetHashes.put(name, expected.toLowerCase(Locale.ROOT));
                            } catch (IOException e) {
                                blockers.add("Could not verify packaged JK2MV support asset: " + name);
                            }
                        }
                    }
                }
            }
            if (!manifest.has("commercialGameDataBundled") || manifest.optBoolean("commercialGameDataBundled", true)) {
                blockers.add("Commercial Jedi Outcast game data must not be bundled.");
            }
            if (!hostVerified) warnings.add("JK2MV native libraries passed package checks; real-device gameplay and lifecycle smoke tests are still pending.");
        }
        return new Jk2MvRuntimeStatus(blockers, warnings, assetHashes, nativeDir == null ? "" : nativeDir, hostVerified);
    }

    public String summary() {
        if (!ready) return "JK2MV runtime is not ready: " + blockers.size() + " blocker(s).";
        return androidSdlHostVerified
                ? "Jedi Outcast Multiplayer ARM64 runtime and device smoke test verified."
                : "Jedi Outcast Multiplayer ARM64 client/menu modules verified; device smoke test pending.";
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName(Jk2MvRuntimeSpec.SDL_ACTIVITY_CLASS, false, context.getClassLoader());
            Class<?> gate = Class.forName(Jk2MvRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            Class<?> host = Class.forName(Jk2MvRuntimeSpec.SDL_GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(sdl) && Activity.class.isAssignableFrom(gate)
                    && sdl.isAssignableFrom(host);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(Jk2MvRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count, total = 0;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > 64 * 1024) return null;
                output.write(buffer, 0, count);
            }
            return new JSONObject(output.toString("UTF-8"));
        } catch (IOException | JSONException e) { return null; }
    }

    private static boolean matchesInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        Set<String> names = new HashSet<>();
        for (int i = 0; i < array.length(); i++) {
            String name = array.optString(i, "");
            if (name.isEmpty() || !names.add(name)) return false;
        }
        return names.equals(new HashSet<>(expected));
    }

    private static boolean sameInventory(JSONArray first, JSONArray second) {
        if (first == null || second == null || first.length() != second.length()) return false;
        Set<String> names = new HashSet<>();
        for (int i = 0; i < first.length(); i++) names.add(first.optString(i, ""));
        if (names.size() != first.length()) return false;
        for (int i = 0; i < second.length(); i++) if (!names.remove(second.optString(i, ""))) return false;
        return names.isEmpty();
    }

    private static String hashPackagedLibrary(Context context, String nativeDir, String name) throws IOException {
        MessageDigest digest = newDigest();
        File extracted = nativeDir == null ? null : new File(nativeDir, name);
        if (extracted != null && extracted.isFile()) {
            if (!NativeElfInspector.isAarch64Elf(extracted)) throw new IOException("Invalid ARM64 ELF: " + name);
            try (InputStream input = new FileInputStream(extracted)) { updateDigest(input, digest); }
        } else {
            try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
                java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
                if (entry == null) throw new IOException("Missing APK native entry: " + name);
                try (InputStream input = apk.getInputStream(entry)) {
                    if (!NativeElfInspector.isAarch64Elf(input)) throw new IOException("Invalid ARM64 ELF: " + name);
                }
                try (InputStream input = apk.getInputStream(entry)) { updateDigest(input, digest); }
            }
        }
        return hex(digest.digest());
    }

    static String hashAsset(Context context, String assetName) throws IOException {
        MessageDigest digest = newDigest();
        try (InputStream input = context.getAssets().open(assetName)) { updateDigest(input, digest); }
        return hex(digest.digest());
    }

    static String hashAssetFile(File file) throws IOException {
        MessageDigest digest = newDigest();
        try (InputStream input = new FileInputStream(file)) { updateDigest(input, digest); }
        return hex(digest.digest());
    }

    private static MessageDigest newDigest() throws IOException {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }

    private static void updateDigest(InputStream input, MessageDigest digest) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
    }

    private static String hex(byte[] digest) {
        StringBuilder out = new StringBuilder();
        for (byte value : digest) out.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return out.toString();
    }
}
