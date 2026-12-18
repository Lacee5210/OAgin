package com.oagin.app.engine.outlast;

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
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Verifies the OAgin SDL launcher host and the independently installed Outlast ARM64 Core. */
public final class OutlastRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String coreVersion;

    private OutlastRuntimeStatus(List<String> blockers, List<String> warnings, String version) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = this.blockers.isEmpty();
        this.coreVersion = version == null ? "" : version;
    }

    public static OutlastRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new OutlastRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < OutlastRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("Outlast requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("Outlast requires an arm64-v8a Android device.");
        if (!isActivityAvailable(context)) {
            blockers.add("The OAgin Outlast SDL Activity is missing or is not isolated in :outlast.");
        }

        String version = "";
        EngineCoreInstaller.InstalledCore core =
                EngineCoreInstaller.readInstalled(context, OutlastRuntimeSpec.ENGINE_ID);
        if (core == null) {
            blockers.add("Outlast Engine Core is not installed. Open the CORES tab to install its independent Release.");
        } else {
            version = core.version;
            try {
                verifyCore(core);
                if (!core.metadata.optBoolean("native16kAligned", false)) {
                    blockers.add("The installed Outlast Core is not marked as 16 KB aligned.");
                }
            } catch (Exception failure) {
                blockers.add("Installed Outlast Core failed verification: " + safeMessage(failure.getMessage()));
            }
        }
        return new OutlastRuntimeStatus(blockers, warnings, version);
    }

    public String summary() {
        return ready ? "Outlast Linux ARM64 Core " + coreVersion + " installed"
                : "Outlast runtime not ready: " + blockers.get(0);
    }

    private static void verifyCore(EngineCoreInstaller.InstalledCore core) throws Exception {
        if (!OutlastRuntimeSpec.ENGINE_ID.equals(core.engineId)
                || !core.version.matches("[0-9]{1,20}")
                || !core.archiveSha256.matches("(?i)[0-9a-f]{64}")
                || !"arm64-v8a".equals(core.metadata.optString("abi", ""))
                || !core.metadata.optBoolean("native16kAligned", false)
                || core.metadata.optLong("buildNumber", -1L) != Long.parseLong(core.version)) {
            throw new IllegalStateException("Core identity, version, ABI or alignment metadata is invalid.");
        }
        File payload = new File(core.versionDirectory, "payload").getCanonicalFile();
        if (!payload.isDirectory()) throw new IllegalStateException("Core payload directory is missing.");
        JSONArray libraries = core.metadata.optJSONArray("libraries");
        if (libraries == null || libraries.length() != OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            throw new IllegalStateException("The installed native-library inventory is incomplete.");
        }
        Set<String> seen = new HashSet<>();
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null) throw new IllegalStateException("Invalid installed library metadata.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String hash = item.optString("sha256", "");
            if (!OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.contains(name) || !seen.add(name)
                    || !hash.matches("(?i)[0-9a-f]{64}")) {
                throw new IllegalStateException("Unexpected or duplicate Core library: " + name);
            }
            if (relative.isEmpty() || relative.startsWith("/") || relative.indexOf('\\\\') >= 0
                    || relative.contains("../") || relative.equals("..")) {
                throw new IllegalStateException("Unsafe Core library path: " + name);
            }
            File library = new File(payload, relative).getCanonicalFile();
            if (!library.getPath().startsWith(payload.getPath() + File.separator)
                    || !library.isFile() || library.length() <= 0L) {
                throw new IllegalStateException("Missing or unsafe Core library: " + name);
            }
        }
        if (!seen.equals(new HashSet<>(OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES))) {
            throw new IllegalStateException("The exact required Outlast SDL/engine libraries are not installed.");
        }
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> type = Class.forName(OutlastRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            if (!Activity.class.isAssignableFrom(type)) return false;
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, OutlastRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            return !info.exported
                    && (context.getPackageName() + OutlastRuntimeSpec.PROCESS_SUFFIX).equals(info.processName);
        } catch (ClassNotFoundException | PackageManager.NameNotFoundException | LinkageError | SecurityException error) {
            return false;
        }
    }

    private static String safeMessage(String value) {
        if (value == null || value.trim().isEmpty()) return "invalid Core metadata";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 200 ? clean.substring(0, 200) : clean;
    }
}
