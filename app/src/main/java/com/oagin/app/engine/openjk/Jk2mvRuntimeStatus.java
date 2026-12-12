package com.oagin.app.engine.openjk;

import android.content.Context;

import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipFile;

/** Fail-closed validation and profile-local asset staging for the JK2MV Android client. */
public final class Jk2mvRuntimeStatus {
    public static final String MANIFEST_ASSET = "jk2mv/oagin-jk2mv-runtime.json";
    public static final String ENGINE_LIBRARY = "libjk2mvmp.so";
    public static final String MENU_ASSET = "jk2mv/runtime/jk2mvmenu_arm64.so";
    public static final String GAME_ASSET = "jk2mv/base/assetsmv.pk3";

    private static final String JK2MV_COMMIT = "7d601454c3db68492289d4d4e3dc30bff39e4246";
    private static final String MVSDK_COMMIT = "4c7c463638192aead1ff3de8a88cc5de266bf3a2";

    public final boolean ready;
    public final List<String> blockers;
    private final JSONObject manifest;

    private Jk2mvRuntimeStatus(List<String> problems, JSONObject sourceManifest) {
        blockers = Collections.unmodifiableList(new ArrayList<>(problems));
        ready = blockers.isEmpty();
        manifest = sourceManifest;
    }

    public static Jk2mvRuntimeStatus inspect(Context context) {
        List<String> problems = new ArrayList<>();
        if (context == null) {
            problems.add("Android application context is not initialized.");
            return new Jk2mvRuntimeStatus(problems, null);
        }

        OpenJkRuntimeStatus host = OpenJkRuntimeStatus.inspect(context);
        if (!host.ready) problems.add("The shared OpenJK SDL2/GL4ES host is not ready: " + host.summary());

        JSONObject data = readManifest(context);
        if (data == null) {
            problems.add("JK2MV provenance manifest is missing or invalid.");
            return new Jk2mvRuntimeStatus(problems, null);
        }
        if (data.optInt("schemaVersion", -1) != 1
                || !"JK2MV Android ARM64 multiplayer runtime".equals(data.optString("runtime", ""))) {
            problems.add("JK2MV provenance schema or runtime identity is unsupported.");
        }
        if (!"https://github.com/mvdevs/jk2mv".equals(data.optString("upstreamRepository", ""))) {
            problems.add("JK2MV provenance points to an unexpected upstream repository.");
        }
        if (!JK2MV_COMMIT.equalsIgnoreCase(data.optString("sourceCommit", ""))
                || !MVSDK_COMMIT.equalsIgnoreCase(data.optString("mvsdkCommit", ""))) {
            problems.add("JK2MV source or SDK revision does not match the reviewed pinned build.");
        }
        if (!data.optBoolean("nativeBuildCompleted", false)
                || !data.optBoolean("native16kAligned", false)
                || !"arm64-v8a".equals(data.optString("nativeBuildAbi", ""))) {
            problems.add("JK2MV ARM64 build has not passed the native build and 16 KiB alignment checks.");
        }
        if (!data.has("commercialGameDataBundled") || data.optBoolean("commercialGameDataBundled", true)) {
            problems.add("JK2MV package must explicitly confirm that commercial game data is not bundled.");
        }

        JSONArray expected = data.optJSONArray("nativeLibrariesExpected");
        JSONArray packaged = data.optJSONArray("nativeLibrariesPackaged");
        JSONObject hashes = data.optJSONObject("nativeLibrarySha256");
        if (expected == null || packaged == null || expected.length() != 1 || packaged.length() != 1
                || !ENGINE_LIBRARY.equals(expected.optString(0, ""))
                || !ENGINE_LIBRARY.equals(packaged.optString(0, ""))) {
            problems.add("JK2MV expected/packaged native-library inventory is invalid.");
        }
        String libraryHash = hashes == null ? "" : hashes.optString(ENGINE_LIBRARY, "");
        if (!isSha256(libraryHash)) {
            problems.add("JK2MV native library SHA-256 is missing or invalid.");
        } else {
            try {
                String actual = packagedLibraryHash(context, ENGINE_LIBRARY);
                if (!libraryHash.equalsIgnoreCase(actual)) {
                    problems.add("Packaged JK2MV native library SHA-256 does not match its provenance.");
                }
            } catch (IOException e) {
                problems.add("Packaged JK2MV native library is missing or unreadable.");
            }
        }

        String menuHash = data.optString("menuLibrarySha256", "");
        String assetsHash = data.optString("assetsMvSha256", "");
        if (!"jk2mvmenu_arm64.so".equals(data.optString("menuLibrary", ""))
                || !isSha256(menuHash) || !isSha256(assetsHash)) {
            problems.add("JK2MV runtime asset inventory is incomplete.");
        } else {
            try {
                verifyAsset(context, MENU_ASSET, menuHash, true);
                verifyAsset(context, GAME_ASSET, assetsHash, false);
            } catch (IOException e) {
                problems.add("A JK2MV runtime asset is missing or failed integrity checks.");
            }
        }
        return new Jk2mvRuntimeStatus(problems, data);
    }

    public String summary() {
        return ready ? "JK2MV Android ARM64 runtime verified" :
                "JK2MV runtime is not ready: " + blockers.size() + " blocker(s).";
    }

    /**
     * Copies only the hash-verified open-source menu module and support PK3 into the
     * user's private profile staging tree. It never writes to the imported source folder.
     */
    public static void stageRuntimeAssets(Context context, OpenJkLaunchPlan plan) throws IOException {
        Jk2mvRuntimeStatus status = inspect(context);
        if (!status.ready || status.manifest == null) {
            String reason = status.blockers.isEmpty() ? status.summary() : status.blockers.get(0);
            throw new IOException("JK2MV runtime is not ready. " + reason);
        }
        if (plan == null || !"jko-mp".equals(plan.gameId) || plan.gameRoot == null || plan.baseDirectory == null) {
            throw new IOException("A validated Jedi Outcast multiplayer launch plan is required.");
        }

        String menuHash = status.manifest.optString("menuLibrarySha256", "");
        String assetsHash = status.manifest.optString("assetsMvSha256", "");
        copyAssetAtomically(context, MENU_ASSET, new File(plan.gameRoot, "jk2mvmenu_arm64.so"),
                plan.gameRoot, menuHash);
        copyAssetAtomically(context, GAME_ASSET, new File(plan.baseDirectory, "assetsmv.pk3"),
                plan.baseDirectory, assetsHash);
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(MANIFEST_ASSET);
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
        } catch (IOException | JSONException e) {
            return null;
        }
    }

    private static void verifyAsset(Context context, String path, String expected, boolean elf) throws IOException {
        try (InputStream input = context.getAssets().open(path)) {
            if (elf && !NativeElfInspector.isAarch64Elf(input)) {
                throw new IOException("JK2MV menu is not an AArch64 ELF shared library.");
            }
        }
        try (InputStream input = context.getAssets().open(path)) {
            if (!expected.equalsIgnoreCase(sha256(input))) {
                throw new IOException("JK2MV runtime asset checksum mismatch: " + path);
            }
        }
    }

    private static String packagedLibraryHash(Context context, String name) throws IOException {
        File extracted = new File(context.getApplicationInfo().nativeLibraryDir, name);
        if (extracted.isFile()) {
            if (!NativeElfInspector.isAarch64Elf(extracted)) throw new IOException("Invalid JK2MV ELF library.");
            try (InputStream input = new FileInputStream(extracted)) { return sha256(input); }
        }
        try (ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)) {
            java.util.zip.ZipEntry entry = apk.getEntry("lib/arm64-v8a/" + name);
            if (entry == null) throw new IOException("Missing APK native entry: " + name);
            try (InputStream input = apk.getInputStream(entry)) {
                if (!NativeElfInspector.isAarch64Elf(input)) throw new IOException("Invalid JK2MV ELF library.");
            }
            try (InputStream input = apk.getInputStream(entry)) { return sha256(input); }
        }
    }

    private static void copyAssetAtomically(Context context, String assetPath, File destination,
                                            File expectedParent, String expectedHash) throws IOException {
        File parent = expectedParent.getCanonicalFile();
        File target = destination.getCanonicalFile();
        if (!isInside(target, parent) || !isSha256(expectedHash)) {
            throw new IOException("JK2MV runtime asset destination or checksum is invalid.");
        }
        if (!parent.isDirectory() && !parent.mkdirs()) {
            throw new IOException("Could not prepare private JK2MV profile directory.");
        }
        if (target.isFile()) {
            try (InputStream current = new FileInputStream(target)) {
                if (expectedHash.equalsIgnoreCase(sha256(current))) return;
            }
        }

        File temporary = new File(parent, target.getName() + ".oagin-tmp");
        if (temporary.exists() && !temporary.delete()) {
            throw new IOException("Could not clean stale JK2MV staging file.");
        }
        MessageDigest digest = newDigest();
        try (InputStream input = context.getAssets().open(assetPath);
             FileOutputStream output = new FileOutputStream(temporary)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                digest.update(buffer, 0, count);
                output.write(buffer, 0, count);
            }
            output.getFD().sync();
        } catch (IOException e) {
            temporary.delete();
            throw e;
        }
        String actual = toHex(digest.digest());
        if (!expectedHash.equalsIgnoreCase(actual)) {
            temporary.delete();
            throw new IOException("Bundled JK2MV asset checksum mismatch: " + assetPath);
        }
        if (!temporary.renameTo(target)) {
            temporary.delete();
            throw new IOException("Could not atomically install JK2MV runtime asset into the game profile.");
        }
    }

    private static boolean isInside(File child, File parent) throws IOException {
        String parentPath = parent.getCanonicalPath() + File.separator;
        return child.getCanonicalPath().startsWith(parentPath);
    }

    private static boolean isSha256(String value) {
        return value != null && value.matches("(?i)[0-9a-f]{64}");
    }

    private static String sha256(InputStream input) throws IOException {
        MessageDigest digest = newDigest();
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
        return toHex(digest.digest());
    }

    private static MessageDigest newDigest() throws IOException {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) value.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        return value.toString();
    }

    private Jk2mvRuntimeStatus() {
        this(Collections.emptyList(), null);
    }
}
