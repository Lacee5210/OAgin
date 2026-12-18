package com.oagin.app.engine.q2repro;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.os.Build;

import com.oagin.app.cores.EngineCoreInstaller;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** App-process readiness check for the separately installed Quake II Enhanced Core. */
public final class Q2ReproRuntimeStatus {
    private static final Set<String> LIBRARIES = new LinkedHashSet<>();
    static {
        Collections.addAll(LIBRARIES,
                "libOQ2SDL3.so", "libOQ2Cxx.so", "libq2repro.so", "libOQ2Game.so");
    }

    public final boolean ready;
    public final List<String> blockers;
    public final String coreVersion;

    private Q2ReproRuntimeStatus(List<String> errors, String version) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        ready = blockers.isEmpty();
        coreVersion = version == null ? "" : version;
    }

    public static Q2ReproRuntimeStatus inspect(Context context) {
        List<String> errors = new ArrayList<>();
        if (context == null) {
            errors.add("Android application context is not initialized.");
            return new Q2ReproRuntimeStatus(errors, "");
        }
        if (Build.VERSION.SDK_INT < 29) errors.add("Q2REPRO requires Android 10 (API 29) or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) errors.add("Q2REPRO requires an arm64-v8a device.");
        if (!activityAvailable(context)) errors.add("Q2REPRO SDL3 3.4.14 Activity is not packaged.");
        EngineCoreInstaller.InstalledCore installed =
                EngineCoreInstaller.readInstalled(context, "q2repro");
        if (installed == null) {
            errors.add("Q2REPRO Engine Core is not installed. Open CORES and install the Q2REPRO Core.");
            return new Q2ReproRuntimeStatus(errors, "");
        }
        if (installed.buildNumber <= 0L
                || !installed.version.equals(Long.toString(installed.buildNumber))
                || !("oagin-engine-q2repro-" + installed.buildNumber).equals(installed.releaseTag)
                || !installed.archiveSha256.matches("(?i)[0-9a-f]{64}")) {
            errors.add("Installed Q2REPRO Core identity or archive checksum is invalid.");
        }
        try {
            verifyInstalledPayload(installed);
        } catch (Exception failure) {
            errors.add("Q2REPRO Core verification failed: " + safe(failure.getMessage()));
        }
        return new Q2ReproRuntimeStatus(errors, installed.version);
    }

    private static void verifyInstalledPayload(EngineCoreInstaller.InstalledCore installed) throws Exception {
        File versionRoot = installed.versionDirectory.getCanonicalFile();
        File payload = new File(versionRoot, "payload").getCanonicalFile();
        if (!payload.isDirectory() || !payload.getPath().startsWith(versionRoot.getPath() + File.separator)) {
            throw new IOException("App-private Q2REPRO payload directory is missing.");
        }
        JSONObject metadata = installed.metadata;
        if (!"arm64-v8a".equals(metadata.optString("abi", ""))
                || !metadata.optBoolean("native16kAligned", false)) {
            throw new IOException("Installed Q2REPRO metadata does not attest ARM64 and 16 KB alignment.");
        }
        JSONArray libraries = metadata.optJSONArray("libraries");
        if (libraries == null || libraries.length() != LIBRARIES.size()) {
            throw new IOException("Installed Q2REPRO native inventory is incomplete.");
        }
        File manifest = resolveInside(payload, metadata.optString("runtimeManifest", ""));
        JSONObject runtime = readJson(manifest);
        JSONObject manifestHashes = runtime.optJSONObject("nativeLibrarySha256");
        if (manifestHashes == null || manifestHashes.length() != LIBRARIES.size()) {
            throw new IOException("Q2REPRO runtime manifest has an incomplete hash inventory.");
        }
        Set<String> seen = new LinkedHashSet<>();
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null) throw new IOException("Installed Q2REPRO library entry is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            if (!LIBRARIES.contains(name) || !seen.add(name)
                    || !item.optString("sha256", "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Installed Q2REPRO library metadata is invalid: " + name);
            }
            File library = resolveInside(payload, relative);
            if (!library.isFile() || Files.isSymbolicLink(library.toPath()) || library.length() <= 0L) {
                throw new IOException("Installed Q2REPRO library is missing or unsafe: " + name);
            }
            String installedHash = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            String manifestHash = manifestHashes.optString(name, "").toLowerCase(Locale.ROOT);
            if (!installedHash.equals(manifestHash) || !installedHash.equals(sha256(library))) {
                throw new IOException("Installed Q2REPRO library SHA-256 mismatch: " + name);
            }
        }
        if (!seen.equals(LIBRARIES)) throw new IOException("Installed Q2REPRO library inventory is incomplete.");

        if (!"q2repro".equals(runtime.optString("engineId", ""))
                || !"d9b759715e798cdba37200998607152480231850".equals(runtime.optString("sourceCommit", ""))
                || !"e4e233a5f38bd0a7c2c143916723386051241091".equals(runtime.optString("rereleaseGameCommit", ""))
                || !"3.4.14".equals(runtime.optString("sdlVersion", ""))
                || !"com.oagin.q2repro.sdl".equals(runtime.optString("sdlJavaPackage", ""))
                || !"com_oagin_q2repro_sdl".equals(runtime.optString("sdlNativeJniPrefix", ""))
                || !runtime.optBoolean("sdlJniNamespaceRelocated", false)
                || !"GLES3".equals(runtime.optString("renderer", ""))
                || !runtime.optBoolean("nativeBuildCompleted", false)
                || !runtime.optBoolean("native16kAligned", false)
                || runtime.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("Q2REPRO runtime manifest does not match the reviewed Android Core.");
        }
        JSONArray required = runtime.optJSONArray("requiredGameFiles");
        if (required == null || required.length() != 1
                || !"baseq2/pak0.pak".equals(required.optString(0, ""))) {
            throw new IOException("Q2REPRO Core does not declare the Enhanced single-PAK contract.");
        }
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("Unsafe Q2REPRO relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) throw new IOException("Q2REPRO path traversal rejected.");
        }
        File base = root.getCanonicalFile();
        File file = new File(base, relative).getCanonicalFile();
        if (!file.getPath().startsWith(base.getPath() + File.separator)) throw new IOException("Q2REPRO path escapes its Core payload.");
        return file;
    }

    private static JSONObject readJson(File file) throws IOException {
        if (!file.isFile() || Files.isSymbolicLink(file.toPath()) || file.length() <= 0L
                || file.length() > 2L * 1024L * 1024L) {
            throw new IOException("Q2REPRO runtime manifest is missing, unsafe or too large.");
        }
        try (FileInputStream input = new FileInputStream(file)) {
            byte[] data = new byte[(int) file.length()];
            int read = 0;
            while (read < data.length) {
                int count = input.read(data, read, data.length - read);
                if (count < 0) break;
                if (count > 0) read += count;
            }
            return new JSONObject(new String(data, 0, read, StandardCharsets.UTF_8));
        } catch (org.json.JSONException error) {
            throw new IOException("Q2REPRO runtime manifest is invalid JSON.", error);
        }
    }

    private static boolean activityAvailable(Context context) {
        try {
            Class<?> sdl = Class.forName("com.oagin.q2repro.sdl.SDLActivity", false, context.getClassLoader());
            Class<?> activity = Class.forName("com.oagin.q2repro.Q2ReproActivity", false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(sdl) || !Activity.class.isAssignableFrom(activity)
                    || !sdl.isAssignableFrom(activity)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, "com.oagin.q2repro.Q2ReproActivity"),
                    PackageManager.GET_META_DATA);
            return !info.exported && (context.getPackageName() + ":q2repro").equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException error) {
            return false;
        }
    }

    public String summary() {
        return ready ? "Q2REPRO Enhanced Core " + coreVersion + " installed and verified"
                : "Q2REPRO runtime not ready: " + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (FileInputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (java.security.NoSuchAlgorithmException error) {
            throw new IOException("SHA-256 is unavailable on this Android runtime.", error);
        }
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}
