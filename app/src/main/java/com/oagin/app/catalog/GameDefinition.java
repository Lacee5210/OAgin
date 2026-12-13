package com.oagin.app.catalog;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/** Immutable metadata for a game or standalone data pack supported by one or more engine adapters. */
public final class GameDefinition {
    public final String id;
    public final String title;
    public final String family;
    /** Default engine ID retained for old profile/catalog callers. */
    public final String engineId;
    /** All known engine choices for this game, ordered by OAgin's preferred default. */
    public final List<String> engineIds;
    public final String description;
    /** Alternative primary-file signatures. A match means the installation is detected, not fully validated. */
    public final List<String> dataPatterns;
    /** File extensions that an engine may accept as add-ons or content packages. */
    public final List<String> modExtensions;

    public GameDefinition(String id, String title, String family, String engineId,
                          String description, List<String> dataPatterns, List<String> modExtensions) {
        this(id, title, family, Collections.singletonList(engineId), description, dataPatterns, modExtensions);
    }

    public GameDefinition(String id, String title, String family, List<String> engineIds,
                          String description, List<String> dataPatterns, List<String> modExtensions) {
        if (engineIds == null || engineIds.isEmpty()) throw new IllegalArgumentException("At least one engine is required.");
        this.id = id;
        this.title = title;
        this.family = family;
        this.engineIds = Collections.unmodifiableList(new ArrayList<>(engineIds));
        this.engineId = this.engineIds.get(0);
        this.description = description;
        this.dataPatterns = Collections.unmodifiableList(new ArrayList<>(dataPatterns));
        this.modExtensions = Collections.unmodifiableList(new ArrayList<>(modExtensions));
    }

    public boolean supportsEngine(String candidateId) {
        return candidateId != null && engineIds.contains(candidateId);
    }

    public boolean matches(String relativePath, String fileName) {
        String path = relativePath == null ? "" : relativePath.toLowerCase(Locale.ROOT).replace('\\', '/');
        String name = fileName == null ? "" : fileName.toLowerCase(Locale.ROOT);
        for (String pattern : dataPatterns) {
            String p = pattern.toLowerCase(Locale.ROOT);
            if (p.contains("/")) {
                if (path.equals(p) || path.endsWith("/" + p)) return true;
            } else if (name.equals(p) || path.equals(p) || path.endsWith("/" + p)) {
                return true;
            }
        }
        return false;
    }
}
