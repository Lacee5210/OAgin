package com.oagin.app.engine;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Metadata-only adapter until a redistributable Android runtime is built and integrated. */
public final class EngineDescriptor implements EngineAdapter {
    private final String id;
    private final String name;
    private final List<String> games;
    private final List<String> extensions;
    private final String license;
    private final String sourceUrl;
    private final int minimumAndroidApi;
    private final String runtimeStatus;

    public EngineDescriptor(String id, String name, String[] games, String[] extensions) {
        this(id, name, games, extensions, "See upstream project license", "", 29);
    }

    public EngineDescriptor(String id, String name, String[] games, String[] extensions,
                            String license, String sourceUrl, int minimumAndroidApi) {
        this(id, name, games, extensions, license, sourceUrl, minimumAndroidApi,
                "Metadata registered; Android ARM64 runtime not integrated.");
    }

    public EngineDescriptor(String id, String name, String[] games, String[] extensions,
                            String license, String sourceUrl, int minimumAndroidApi, String runtimeStatus) {
        this.id = id;
        this.name = name;
        this.games = Collections.unmodifiableList(Arrays.asList(games.clone()));
        this.extensions = Collections.unmodifiableList(Arrays.asList(extensions.clone()));
        this.license = license;
        this.sourceUrl = sourceUrl;
        this.minimumAndroidApi = minimumAndroidApi;
        this.runtimeStatus = runtimeStatus == null || runtimeStatus.trim().isEmpty()
                ? "Metadata registered; Android ARM64 runtime not integrated." : runtimeStatus.trim();
    }

    @Override public String id() { return id; }
    @Override public String displayName() { return name; }
    @Override public boolean isRuntimeBundled() { return false; }
    @Override public List<String> supportedGames() { return games; }
    @Override public List<String> supportedModExtensions() { return extensions; }
    public String license() { return license; }
    public String sourceUrl() { return sourceUrl; }
    public int minimumAndroidApi() { return minimumAndroidApi; }
    public String runtimeStatus() { return runtimeStatus; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        throw new EngineNotAvailableException("The Android runtime module '" + id + "' has not been integrated yet.");
    }
}
