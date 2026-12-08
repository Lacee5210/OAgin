package com.oagin.app.engine;

import java.util.List;

/** Contract implemented by each separately packaged native Android engine module. */
public interface EngineAdapter {
    String id();
    String displayName();
    boolean isRuntimeBundled();
    List<String> supportedGames();
    List<String> supportedModExtensions();
    default boolean supportsGame(String gameId) {
        return gameId != null && supportedGames().contains(gameId);
    }
    default boolean supportsModExtension(String extension) {
        if (extension == null) return false;
        for (String supported : supportedModExtensions()) {
            if (extension.equalsIgnoreCase(supported)) return true;
        }
        return false;
    }
    void launch(EngineLaunchRequest request) throws EngineNotAvailableException;
}
