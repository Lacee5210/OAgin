package com.oagin.app.catalog;

import android.content.ContentResolver;

import com.oagin.app.storage.StorageRepository;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Identifies Jedi installations from their title-folder layout.
 *
 * The original launcher contract is intentionally restored: Jedi Outcast and
 * Jedi Academy are identified by their parent folder names, and the primary
 * archive must be directly beneath that installation's base/ directory.
 * Commercial PK3 contents are not opened during library scans.
 */
public final class JediGameDataInspector {
    private static final String OUTCAST_ID = "jko";
    private static final String OUTCAST_MP_ID = "jko-mp";
    private static final String ACADEMY_ID = "jka";
    private static final String ACADEMY_MP_ID = "jka-mp";

    private JediGameDataInspector() { }

    public static final class ArchiveMarker {
        public final String relativePath;
        public final String name;

        // Retained for source compatibility with older tests and callers. These
        // values are ignored; Jedi title identification is folder-based.
        public final boolean containsProductId;
        public final String productIdGameId;
        public final String inspectionError;

        public ArchiveMarker(String relativePath, String name, boolean containsProductId,
                             String productIdGameId, String inspectionError) {
            this.relativePath = relativePath == null ? "" : relativePath;
            this.name = name == null ? "" : name;
            this.containsProductId = containsProductId;
            this.productIdGameId = productIdGameId;
            this.inspectionError = inspectionError;
        }
    }

    public static final class Result {
        private final Map<String, GameDetectionResult.Status> statuses;
        private final Map<String, List<String>> matches;
        private final Map<String, String> notes;

        private Result(Map<String, GameDetectionResult.Status> statuses,
                       Map<String, List<String>> matches, Map<String, String> notes) {
            this.statuses = Collections.unmodifiableMap(new LinkedHashMap<>(statuses));
            Map<String, List<String>> copy = new LinkedHashMap<>();
            for (Map.Entry<String, List<String>> entry : matches.entrySet()) {
                copy.put(entry.getKey(), Collections.unmodifiableList(new ArrayList<>(entry.getValue())));
            }
            this.matches = Collections.unmodifiableMap(copy);
            this.notes = Collections.unmodifiableMap(new LinkedHashMap<>(notes));
        }

        public GameDetectionResult.Status statusFor(String gameId) {
            GameDetectionResult.Status value = statuses.get(gameId);
            return value == null ? GameDetectionResult.Status.NOT_DETECTED : value;
        }

        public List<String> matchesFor(String gameId) {
            List<String> value = matches.get(gameId);
            return value == null ? Collections.emptyList() : value;
        }

        public String noteFor(String gameId) {
            String value = notes.get(gameId);
            return value == null
                    ? "No Jedi assets0.pk3 was found beneath a recognized Jedi title/base folder."
                    : value;
        }

        /** Folder detection does not read PK3 contents and therefore has no ZIP-access warnings. */
        public String warningSummary() { return null; }
    }

    /**
     * Classifies the saved SAF tree using paths only. The ContentResolver is
     * deliberately unused so scans do not open/decompress commercial archives.
     */
    public static Result inspect(ContentResolver ignoredResolver, List<StorageRepository.FileEntry> files) {
        List<ArchiveMarker> markers = new ArrayList<>();
        if (files != null) {
            for (StorageRepository.FileEntry file : files) {
                if (file == null || file.directory) continue;
                String name = file.name == null ? "" : file.name;
                if (!"assets0.pk3".equalsIgnoreCase(name)) continue;
                String path = file.relativePath == null || file.relativePath.isEmpty()
                        ? name : file.relativePath;
                markers.add(new ArchiveMarker(path, name, false, null, null));
            }
        }
        return classify(markers);
    }

    /** Path-only callers use the same folder-based classifier as the SAF scan. */
    public static Result uninspected(List<StorageRepository.FileEntry> files) {
        return inspect(null, files);
    }

    /** Pure classifier exposed for deterministic regression tests. */
    public static Result classify(List<ArchiveMarker> markers) {
        Map<String, List<String>> matches = new LinkedHashMap<>();
        Map<String, String> notes = new LinkedHashMap<>();
        java.util.Set<String> ambiguous = new java.util.HashSet<>();

        if (markers != null) {
            for (ArchiveMarker marker : markers) {
                if (marker == null || !"assets0.pk3".equalsIgnoreCase(marker.name)) continue;
                String path = normalizePath(marker.relativePath);
                if (path.isEmpty() || (!"assets0.pk3".equals(path) && !path.endsWith("/assets0.pk3"))) continue;

                boolean baseLayout = isDirectlyInsideBase(path);
                boolean outcastContext = hasJediTitleContext(path, "outcast", "jko", "jk2",
                        "jedioutcast", "jediknightii", "jediknight2");
                boolean academyContext = hasJediTitleContext(path, "academy", "jka",
                        "jediacademy", "jediknightacademy", "jediknightjediacademy");

                if (baseLayout && outcastContext && !academyContext) {
                    addMatch(matches, OUTCAST_ID, path);
                    addMatch(matches, OUTCAST_MP_ID, path);
                    notes.put(OUTCAST_ID,
                            "The Jedi Knight II / Outcast title folder and its base/assets0.pk3 directory were found.");
                    notes.put(OUTCAST_MP_ID,
                            "Jedi Outcast data was found. This entry is catalogue-only because the Android JK2 multiplayer client is not integrated.");
                } else if (baseLayout && academyContext && !outcastContext) {
                    addMatch(matches, ACADEMY_ID, path);
                    addMatch(matches, ACADEMY_MP_ID, path);
                    notes.put(ACADEMY_ID,
                            "The Jedi Academy title folder and its base/assets0.pk3 directory were found.");
                    notes.put(ACADEMY_MP_ID,
                            "The Jedi Academy title folder and its base/assets0.pk3 directory were found.");
                } else if (outcastContext && !academyContext) {
                    markAmbiguous(ambiguous, notes, OUTCAST_ID, OUTCAST_MP_ID,
                            "Jedi Outcast was identified by its folder name, but assets0.pk3 must be directly inside that installation's base/ directory.");
                } else if (academyContext && !outcastContext) {
                    markAmbiguous(ambiguous, notes, ACADEMY_ID, ACADEMY_MP_ID,
                            "Jedi Academy was identified by its folder name, but assets0.pk3 must be directly inside that installation's base/ directory.");
                } else {
                    markAmbiguous(ambiguous, notes, OUTCAST_ID, OUTCAST_MP_ID,
                            "assets0.pk3 was found, but its parent folders do not identify Jedi Outcast or Jedi Academy. Select the full Jedi title folder, not only base/ or the individual file.");
                    ambiguous.add(ACADEMY_ID);
                    ambiguous.add(ACADEMY_MP_ID);
                    notes.put(ACADEMY_ID,
                            "assets0.pk3 was found, but its parent folders do not identify Jedi Academy. Select the full Jedi Academy installation folder.");
                    notes.put(ACADEMY_MP_ID, notes.get(ACADEMY_ID));
                }
            }
        }

        Map<String, GameDetectionResult.Status> statuses = new LinkedHashMap<>();
        for (String id : new String[]{OUTCAST_ID, OUTCAST_MP_ID, ACADEMY_ID, ACADEMY_MP_ID}) {
            if (matches.containsKey(id) && !matches.get(id).isEmpty()) {
                statuses.put(id, GameDetectionResult.Status.DETECTED);
            } else if (ambiguous.contains(id)) {
                statuses.put(id, GameDetectionResult.Status.AMBIGUOUS);
            } else {
                statuses.put(id, GameDetectionResult.Status.NOT_DETECTED);
            }
        }
        return new Result(statuses, matches, notes);
    }

    private static void markAmbiguous(java.util.Set<String> ambiguous, Map<String, String> notes,
                                      String firstId, String secondId, String message) {
        ambiguous.add(firstId);
        ambiguous.add(secondId);
        notes.put(firstId, message);
        notes.put(secondId, message);
    }

    private static String normalizePath(String value) {
        return value == null ? "" : value.replace('\\', '/')
                .replaceAll("^/+", "").toLowerCase(Locale.ROOT);
    }

    private static boolean isDirectlyInsideBase(String path) {
        String[] parts = path.split("/");
        return parts.length >= 2 && "base".equals(parts[parts.length - 2])
                && "assets0.pk3".equals(parts[parts.length - 1]);
    }

    private static boolean hasJediTitleContext(String path, String... candidates) {
        if (path == null || path.isEmpty()) return false;
        String[] segments = path.split("/");
        // Ignore the trailing base/assets0.pk3 components; only parent folders identify a title.
        for (int i = 0; i < segments.length - 2; i++) {
            String normalized = segments[i].replaceAll("[^a-z0-9]", "");
            for (String candidate : candidates) {
                if (normalized.equals(candidate) || normalized.contains(candidate)) return true;
            }
        }
        return false;
    }

    private static void addMatch(Map<String, List<String>> matches, String gameId, String path) {
        List<String> found = matches.computeIfAbsent(gameId, key -> new ArrayList<>());
        if (!found.contains(path)) found.add(path);
    }
}
