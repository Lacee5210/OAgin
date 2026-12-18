package com.oagin.app.engine;

import android.content.Context;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.cores.CorePluginDescriptor;
import com.oagin.app.cores.CoreCatalogDescriptor;
import com.oagin.app.cores.EngineCoreInstaller;
import com.oagin.app.storage.OAginLogger;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.LinkedHashSet;
import java.util.Set;

/** Discovers installed Core metadata. Catalogue visibility is independent from launch ABI support. */
public final class CorePluginRegistry {
    private static final Map<String, CorePluginEngineAdapter> PLUGINS = new LinkedHashMap<>();
    private static final Set<String> CATALOGUED_ENGINES = new LinkedHashSet<>();
    private static String lastRefreshSummary = "Core plugins have not been scanned yet.";

    private CorePluginRegistry() { }

    public static synchronized void refresh(Context context) {
        Map<String, CorePluginEngineAdapter> discovered = new LinkedHashMap<>();
        List<GameDefinition> pluginGames = new ArrayList<>();
        Set<String> cataloguedEngines = new LinkedHashSet<>();
        int installed = 0;
        int skipped = 0;
        int catalogOnly = 0;

        for (EngineCoreInstaller.InstalledCore core : EngineCoreInstaller.listInstalledCores(context)) {
            installed++;
            try {
                CorePluginDescriptor descriptor = CorePluginDescriptor.fromInstalled(context, core);
                if (descriptor == null) {
                    // Legacy Core installations still contribute a game-library entry from their verified runtime
                    // manifest. This does not register an EngineAdapter or make native code launchable.
                    CoreCatalogDescriptor catalog = CoreCatalogDescriptor.fromInstalled(context, core);
                    EngineAdapter builtIn = EngineRegistry.getBuiltin(core.engineId);
                    if (catalog != null && (catalog.explicit || builtIn == null)) {
                        pluginGames.addAll(catalog.gameDefinitions());
                        cataloguedEngines.add(core.engineId);
                        catalogOnly++;
                    }
                    skipped++;
                    continue;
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
                cataloguedEngines.add(descriptor.engineId);
                for (CorePluginDescriptor.GameSpec game : descriptor.games) {
                    pluginGames.add(game.toGameDefinition());
                }
            } catch (Exception failure) {
                skipped++;
                OAginLogger.warn("CORE_PLUGIN_REGISTRATION_SKIPPED",
                        "engineId=" + core.engineId + " message=" + safeError(failure.getMessage()));
            }
        }

        PLUGINS.clear();
        PLUGINS.putAll(discovered);
        CATALOGUED_ENGINES.clear();
        CATALOGUED_ENGINES.addAll(cataloguedEngines);
        GameCatalog.replaceCorePluginGames(pluginGames);
        lastRefreshSummary = "Installed Cores=" + installed
                + " · Core Host plugins=" + discovered.size()
                + " · catalogue-only Cores=" + catalogOnly + " · ignored=" + skipped;
    }

    private static String safeError(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown validation error";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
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

    public static synchronized boolean isCatalogued(String engineId) {
        return CATALOGUED_ENGINES.contains(engineId);
    }

    public static synchronized String lastRefreshSummary() {
        return lastRefreshSummary;
    }
}
