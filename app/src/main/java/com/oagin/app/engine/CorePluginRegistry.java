package com.oagin.app.engine;

import android.content.Context;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.cores.CorePluginDescriptor;
import com.oagin.app.cores.EngineCoreInstaller;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Discovers plugin-capable installed Cores and merges them into the runtime/game registries. */
public final class CorePluginRegistry {
    private static final Map<String, CorePluginEngineAdapter> PLUGINS = new LinkedHashMap<>();
    private static String lastRefreshSummary = "Core plugins have not been scanned yet.";

    private CorePluginRegistry() { }

    public static synchronized void refresh(Context context) {
        Map<String, CorePluginEngineAdapter> discovered = new LinkedHashMap<>();
        List<GameDefinition> pluginGames = new ArrayList<>();
        int installed = 0;
        int skipped = 0;

        for (EngineCoreInstaller.InstalledCore core : EngineCoreInstaller.listInstalledCores(context)) {
            installed++;
            try {
                CorePluginDescriptor descriptor = CorePluginDescriptor.fromInstalled(context, core);
                if (descriptor == null) {
                    skipped++;
                    continue; // Legacy Core; its pre-existing APK adapter remains responsible for launch.
                }
                EngineAdapter builtIn = EngineRegistry.getBuiltin(descriptor.engineId);
                if (builtIn != null && !(builtIn instanceof EngineDescriptor)) {
                    skipped++;
                    continue; // Never allow a downloaded plugin to shadow a first-party adapter.
                }
                if (discovered.containsKey(descriptor.engineId)) {
                    skipped++;
                    continue;
                }
                CorePluginEngineAdapter adapter = new CorePluginEngineAdapter(context, descriptor);
                discovered.put(descriptor.engineId, adapter);
                for (CorePluginDescriptor.GameSpec game : descriptor.games) {
                    pluginGames.add(game.toGameDefinition());
                }
            } catch (Exception ignored) {
                skipped++;
            }
        }

        PLUGINS.clear();
        PLUGINS.putAll(discovered);
        GameCatalog.replaceCorePluginGames(pluginGames);
        lastRefreshSummary = "Installed Cores=" + installed
                + " · Core Host plugins=" + discovered.size() + " · ignored=" + skipped;
    }

    public static synchronized CorePluginEngineAdapter get(String engineId) {
        return PLUGINS.get(engineId);
    }

    public static synchronized Map<String, CorePluginEngineAdapter> all() {
        return Collections.unmodifiableMap(new LinkedHashMap<>(PLUGINS));
    }

    public static synchronized boolean isRegistered(String engineId) {
        return PLUGINS.containsKey(engineId);
    }

    public static synchronized String lastRefreshSummary() {
        return lastRefreshSummary;
    }
}
