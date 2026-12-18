package com.oagin.app.engine;

import android.content.Context;
import android.content.Intent;
import android.os.Build;

import com.oagin.app.cores.CorePluginActivity;
import com.oagin.app.cores.CorePluginDescriptor;
import com.oagin.app.cores.EngineCoreInstaller;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Runtime adapter for any installed Core implementing OAgin Core Host ABI v1. */
public final class CorePluginEngineAdapter implements EngineAdapter {
    private final Context appContext;
    private final CorePluginDescriptor descriptor;

    public CorePluginEngineAdapter(Context context, CorePluginDescriptor descriptor) {
        if (context == null || descriptor == null) throw new IllegalArgumentException("Context and Core descriptor are required.");
        this.appContext = context.getApplicationContext();
        this.descriptor = descriptor;
    }

    public CorePluginDescriptor descriptor() { return descriptor; }

    @Override public String id() { return descriptor.engineId; }
    @Override public String displayName() { return descriptor.displayName; }

    /** Core plugins are not bundled in the APK; they are dynamically installed in app-private storage. */
    @Override public boolean isRuntimeBundled() { return false; }

    @Override public List<String> supportedGames() {
        List<String> result = new ArrayList<>();
        for (CorePluginDescriptor.GameSpec game : descriptor.games) result.add(game.id);
        return Collections.unmodifiableList(result);
    }

    @Override public List<String> supportedModExtensions() {
        List<String> result = new ArrayList<>();
        for (CorePluginDescriptor.GameSpec game : descriptor.games) {
            for (String extension : game.modExtensions) if (!result.contains(extension)) result.add(extension);
        }
        return Collections.unmodifiableList(result);
    }

    public boolean isReady() {
        if (Build.VERSION.SDK_INT < descriptor.minimumAndroidApi) return false;
        try {
            EngineCoreInstaller.InstalledCore installed =
                    EngineCoreInstaller.readInstalled(appContext, descriptor.engineId);
            if (installed == null) return false;
            CorePluginDescriptor active = CorePluginDescriptor.fromInstalled(appContext, installed);
            return active != null
                    && active.entrypointLibrary.equals(descriptor.entrypointLibrary)
                    && active.entrypointFile(installed).isFile();
        } catch (IOException failure) {
            return false;
        }
    }

    public String statusSummary() {
        if (Build.VERSION.SDK_INT < descriptor.minimumAndroidApi) {
            return "Android API " + descriptor.minimumAndroidApi + " or newer is required.";
        }
        try {
            EngineCoreInstaller.InstalledCore installed =
                    EngineCoreInstaller.readInstalled(appContext, descriptor.engineId);
            if (installed == null) return "Engine Core is not installed. Open CORES to download it.";
            CorePluginDescriptor active = CorePluginDescriptor.fromInstalled(appContext, installed);
            if (active == null) return "Installed Core does not declare the OAgin Core Host ABI v1 plugin contract.";
            active.entrypointFile(installed);
            return "Core Host ABI v1 verified · build #" + installed.buildNumber;
        } catch (Exception failure) {
            return "Core plugin is not ready: " + safeError(failure.getMessage());
        }
    }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        if (request == null || !descriptor.engineId.equals(request.engineId)) {
            throw new EngineNotAvailableException("The selected Core plugin does not match this launch request.");
        }
        CorePluginDescriptor.GameSpec game = descriptor.game(request.gameId);
        if (game == null) throw new EngineNotAvailableException("The Core plugin does not support game ID " + request.gameId + ".");
        if (!isReady()) throw new EngineNotAvailableException(statusSummary());

        try {
            EngineCoreInstaller.InstalledCore installed =
                    EngineCoreInstaller.readInstalled(appContext, descriptor.engineId);
            if (installed == null) throw new IOException("Installed Engine Core is missing.");
            CorePluginDescriptor active = CorePluginDescriptor.fromInstalled(appContext, installed);
            if (active == null || active.game(request.gameId) == null) {
                throw new IOException("The active Core no longer declares this game ID.");
            }
            File entrypoint = active.entrypointFile(installed);
            File gameDirectory = request.gameDirectory.getCanonicalFile();
            File profileDirectory = gameDirectory.getParentFile();
            if (profileDirectory == null) throw new IOException("Game staging directory has no profile parent.");
            File saveDirectory = new File(profileDirectory, "user_files");
            File cacheDirectory = new File(profileDirectory, "cache");
            if (!saveDirectory.exists() && !saveDirectory.mkdirs()) throw new IOException("Could not create the Core save directory.");
            if (!cacheDirectory.exists() && !cacheDirectory.mkdirs()) throw new IOException("Could not create the Core cache directory.");

            JSONObject launch = new JSONObject();
            launch.put("schemaVersion", 1);
            launch.put("hostApiVersion", CorePluginDescriptor.HOST_API_VERSION);
            launch.put("engineId", descriptor.engineId);
            launch.put("coreBuildNumber", installed.buildNumber);
            launch.put("gameId", request.gameId);
            launch.put("profileName", request.profileName);
            launch.put("gameDirectory", gameDirectory.getAbsolutePath());
            launch.put("saveDirectory", saveDirectory.getCanonicalPath());
            launch.put("cacheDirectory", cacheDirectory.getCanonicalPath());
            if ("nfsmw-pc".equals(descriptor.engineId)) {
                launch.put("networkIdentity", nfsmwPcNetworkIdentity());
            }
            launch.put("primaryDataFile", request.primaryDataFile == null ? JSONObject.NULL : request.primaryDataFile.getCanonicalPath());
            launch.put("baseGameDataFile", request.baseGameDataFile == null ? JSONObject.NULL : request.baseGameDataFile.getCanonicalPath());
            JSONArray mods = new JSONArray();
            for (File file : request.enabledMods) mods.put(file.getCanonicalPath());
            launch.put("enabledMods", mods);

            Intent intent = new Intent(appContext, CorePluginActivity.class);
            intent.putExtra(CorePluginActivity.EXTRA_ENGINE_ID, descriptor.engineId);
            intent.putExtra(CorePluginActivity.EXTRA_CORE_BUILD, installed.buildNumber);
            intent.putExtra(CorePluginActivity.EXTRA_ENTRYPOINT, entrypoint.getAbsolutePath());
            intent.putExtra(CorePluginActivity.EXTRA_LAUNCH_JSON, launch.toString());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            appContext.startActivity(intent);
        } catch (Exception failure) {
            throw new EngineNotAvailableException("Could not start " + descriptor.displayName
                    + " through the Core Host: " + safeError(failure.getMessage()));
        }
    }

    /** A random, app-install-scoped NetBIOS identity; never derived from Android/device identifiers. */
    private String nfsmwPcNetworkIdentity() throws IOException {
        final String preferenceName = "nfsmw_pc_network_identity_v1";
        final String preferenceKey = "id_hex";
        android.content.SharedPreferences preferences =
                appContext.getSharedPreferences(preferenceName, Context.MODE_PRIVATE);
        String existing = preferences.getString(preferenceKey, "");
        if (existing != null && existing.matches("[0-9a-f]{16}")
                && !existing.equals("0000000000000000")) {
            return existing;
        }

        String identity;
        do {
            identity = Long.toHexString(java.util.UUID.randomUUID().getLeastSignificantBits());
            if (identity.length() < 16) {
                identity = "0000000000000000".substring(identity.length()) + identity;
            }
        } while (identity.equals("0000000000000000"));

        if (!preferences.edit().putString(preferenceKey, identity).commit()) {
            throw new IOException("Could not persist the private Need for Speed network identity.");
        }
        return identity;
    }

    private static String safeError(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown error";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}
