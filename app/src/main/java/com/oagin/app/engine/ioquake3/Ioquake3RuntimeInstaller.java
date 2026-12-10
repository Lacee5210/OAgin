package com.oagin.app.engine.ioquake3;

import android.content.Context;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

/** Installs per-profile writable data and the pinned Android-only OpenArena support PK3. */
final class Ioquake3RuntimeInstaller {
    private Ioquake3RuntimeInstaller() { }

    static void prepare(Context context, Ioquake3LaunchPlan plan) throws IOException {
        if (context == null) throw new IOException("ioquake3 application context is missing.");
        if (plan == null) throw new IOException("ioquake3 launch plan is missing.");
        ensureDirectory(plan.userDirectory);
        ensureDirectory(new File(plan.userDirectory, Ioquake3RuntimeSpec.gameDirectory(plan.gameId)));
        if (Ioquake3RuntimeSpec.requiresMissionPack(plan.gameId)) ensureDirectory(new File(plan.userDirectory, "missionpack"));
        ensureDirectory(new File(plan.userDirectory, "screenshots"));
        ensureDirectory(new File(plan.userDirectory, "demos"));

        // The PlayFDroid Android port ships this small OpenArena-specific PK3 separately
        // from the official data-0.8.8.zip. It supplies mobile/Android support assets.
        // Install it only for baseoa; never add it to Quake III Arena or Team Arena.
        if ("openarena".equals(plan.gameId)) installOpenArenaAndroidSupportPack(context, plan);
    }

    private static void installOpenArenaAndroidSupportPack(Context context, Ioquake3LaunchPlan plan) throws IOException {
        File baseoa = new File(plan.dataDirectory, "baseoa").getCanonicalFile();
        File dataRoot = plan.dataDirectory.getCanonicalFile();
        if (!baseoa.isDirectory() || !baseoa.getPath().startsWith(dataRoot.getPath() + File.separator)) {
            throw new IOException("OpenArena baseoa directory is missing or outside its private game-data root.");
        }

        File destination = new File(baseoa, Ioquake3RuntimeSpec.ANDROID_SUPPORT_PACK_FILE).getCanonicalFile();
        if (!baseoa.equals(destination.getParentFile())) {
            throw new IOException("OpenArena Android support package path escaped baseoa.");
        }
        if (destination.isFile() && Ioquake3RuntimeSpec.ANDROID_SUPPORT_PACK_SHA256.equals(sha256(destination))) {
            return;
        }

        File temporary = new File(baseoa, "." + Ioquake3RuntimeSpec.ANDROID_SUPPORT_PACK_FILE + ".tmp");
        if (temporary.exists() && !temporary.delete()) {
            throw new IOException("Could not remove a stale OpenArena support-package temporary file.");
        }
        MessageDigest digest = newSha256();
        try (InputStream input = context.getAssets().open(Ioquake3RuntimeSpec.ANDROID_SUPPORT_PACK_ASSET);
             FileOutputStream output = new FileOutputStream(temporary)) {
            byte[] buffer = new byte[32 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
                output.write(buffer, 0, count);
            }
            output.getFD().sync();
        } catch (IOException error) {
            temporary.delete();
            throw new IOException("The bundled OpenArena Android support package could not be read.", error);
        }

        String actualHash = toHex(digest.digest());
        if (!Ioquake3RuntimeSpec.ANDROID_SUPPORT_PACK_SHA256.equals(actualHash)) {
            temporary.delete();
            throw new IOException("The bundled OpenArena Android support package failed its SHA-256 integrity check.");
        }

        // Validate the ZIP central directory and every entry path before exposing it
        // to the engine's virtual filesystem.
        Ioquake3LaunchPlan.validatePk3(temporary);
        if (destination.exists() && !destination.delete()) {
            temporary.delete();
            throw new IOException("Could not replace the outdated OpenArena Android support package.");
        }
        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IOException("Could not install the OpenArena Android support package into baseoa.");
        }
    }

    private static String sha256(File file) throws IOException {
        MessageDigest digest = newSha256();
        try (FileInputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[32 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        return toHex(digest.digest());
    }

    private static MessageDigest newSha256() throws IOException {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IOException("SHA-256 is unavailable on this Android runtime.", impossible);
        }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return result.toString();
    }

    private static void ensureDirectory(File directory) throws IOException {
        File root = directory.getCanonicalFile();
        if (!root.exists() && !root.mkdirs() && !root.isDirectory()) throw new IOException("Could not create ioquake3 user-data directory.");
        if (!root.isDirectory() || !root.canWrite()) throw new IOException("ioquake3 user-data directory is not writable.");
    }
}
