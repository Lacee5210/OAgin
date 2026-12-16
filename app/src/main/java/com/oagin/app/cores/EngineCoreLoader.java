package com.oagin.app.cores;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Loads an already verified Core's native libraries from its private versioned install directory. */
public final class EngineCoreLoader {
    private static final Map<String, String> LOADED_CORES = new HashMap<>();
    private static final Map<String, String> LOADED_LIBRARY_HASHES = new HashMap<>();

    private EngineCoreLoader() { }

    public static synchronized EngineCoreInstaller.InstalledCore load(Context context, String engineId)
            throws IOException {
        EngineCoreInstaller.InstalledCore core = EngineCoreInstaller.readInstalled(context, engineId);
        if (core == null) throw new IOException("Engine Core is not installed: " + engineId);
        String previousVersion = LOADED_CORES.get(engineId);
        if (previousVersion != null && !previousVersion.equals(core.version)) {
            throw new IOException("A newer Core is installed, but this process already loaded version "
                    + previousVersion + ". Restart OAgin to activate the update.");
        }
        if (core.version.equals(previousVersion)) return core;

        File payload = new File(core.versionDirectory, "payload").getCanonicalFile();
        JSONArray libraries = core.metadata.optJSONArray("libraries");
        if (libraries == null || libraries.length() == 0) throw new IOException("Installed Core has no native libraries.");
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null) throw new IOException("Installed Core library metadata is invalid.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "");
            if (!name.matches("lib[A-Za-z0-9_.+-]+\\.so")
                    || !expectedHash.matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Installed Core contains invalid native library metadata.");
            }
            File library = new File(payload, relative).getCanonicalFile();
            if (!library.getPath().startsWith(payload.getPath() + File.separator) || !library.isFile()) {
                throw new IOException("Installed Core library path is missing or unsafe: " + name);
            }
            String actualHash = sha256(library);
            if (!expectedHash.equalsIgnoreCase(actualHash)) {
                throw new IOException("Installed Core library changed after verification: " + name);
            }
            String loadedHash = LOADED_LIBRARY_HASHES.get(name);
            if (loadedHash != null) {
                if (!loadedHash.equalsIgnoreCase(actualHash)) {
                    throw new IOException("A different version of shared native library " + name
                            + " is already loaded. Restart OAgin before switching Core versions.");
                }
                continue;
            }
            try {
                System.load(library.getAbsolutePath());
            } catch (UnsatisfiedLinkError error) {
                throw new IOException("Android could not load Core library " + name + ": "
                        + safeMessage(error.getMessage()), error);
            }
            LOADED_LIBRARY_HASHES.put(name, actualHash);
        }
        LOADED_CORES.put(engineId, core.version);
        return core;
    }

    public static synchronized boolean isLoaded(String engineId) {
        return LOADED_CORES.containsKey(engineId);
    }

    public static synchronized String loadedVersion(String engineId) {
        return LOADED_CORES.get(engineId);
    }

    private static String safeMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown linker error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (FileInputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (IOException e) {
            throw e;
        } catch (Exception e) {
            throw new IOException("Could not verify the installed Core library.", e);
        }
    }
}
