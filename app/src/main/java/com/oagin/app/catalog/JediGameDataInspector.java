package com.oagin.app.catalog;

import android.content.ContentResolver;

import com.oagin.app.storage.StorageRepository;
import com.oagin.app.storage.ZipEntryInspector;

import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Identifies Jedi game data from the byte-exact retail product-id key embedded
 * in the original PK3 archives. The containing folder name is never a title signal.
 */
public final class JediGameDataInspector {
    private static final String OUTCAST_ID = "jko";
    private static final String ACADEMY_ID = "jka";
    private static final String ACADEMY_MP_ID = "jka-mp";
    // The retail data is identifiable, but the current OpenJK Android bundle has no JK2 MP client.
    private static final String OUTCAST_MP_ID = "jko-mp";
    private static final String PRODUCT_ID_ENTRY = "productid.txt";
    private static final int PRODUCT_ID_BYTES = 165;

    // SHA-256 of the 165 bytes accepted by Raven's original fs_scrambledProductId
    // byte-for-byte verifier (seed 102270, LCG 69069*x+1). The source table itself
    // is not copied into OAgin. These values identify the original retail key.
    private static final String OUTCAST_PRODUCT_ID_SHA256 =
            "ed1ddcecb0a6aba1b428ff2f6857fdb282f418275152eef18c53bfea8deadaab";
    private static final String ACADEMY_PRODUCT_ID_SHA256 =
            "911d40c629e668deb9fff8d16d393d661215e66313c45d4a9209153e9e08105c";

    private JediGameDataInspector() { }

    public static final class ArchiveMarker {
        public final String relativePath;
        public final String name;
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
        private final List<String> warnings;

        private Result(Map<String, GameDetectionResult.Status> statuses,
                       Map<String, List<String>> matches, Map<String, String> notes,
                       List<String> warnings) {
            this.statuses = Collections.unmodifiableMap(new LinkedHashMap<>(statuses));
            Map<String, List<String>> copy = new LinkedHashMap<>();
            for (Map.Entry<String, List<String>> entry : matches.entrySet()) {
                copy.put(entry.getKey(), Collections.unmodifiableList(new ArrayList<>(entry.getValue())));
            }
            this.matches = Collections.unmodifiableMap(copy);
            this.notes = Collections.unmodifiableMap(new LinkedHashMap<>(notes));
            this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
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
            return value == null ? "No valid embedded Jedi retail product-id was found." : value;
        }

        public String warningSummary() {
            if (warnings.isEmpty()) return null;
            StringBuilder result = new StringBuilder("Some Jedi PK3 archives could not be inspected: ");
            int limit = Math.min(warnings.size(), 2);
            for (int i = 0; i < limit; i++) {
                if (i > 0) result.append("; ");
                result.append(warnings.get(i));
            }
            if (warnings.size() > limit) result.append("; and ").append(warnings.size() - limit).append(" more");
            return result.toString();
        }
    }

    private static final class InstallGroup {
        final String key;
        String assets0Path;
        String assets2Path;
        boolean productIdInAssets0;
        boolean productIdInAssets2;
        String productIdGameInAssets0;
        String productIdGameInAssets2;
        boolean inspectionFailed;
        InstallGroup(String key) { this.key = key; }
    }

    /**
     * Inspects the root-level productid.txt bytes in assets0.pk3 and assets2.pk3.
     * Only the small identifier entry is decompressed; game assets are never extracted.
     */
    public static Result inspect(ContentResolver resolver, List<StorageRepository.FileEntry> files) {
        List<ArchiveMarker> markers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (files != null) {
            for (StorageRepository.FileEntry file : files) {
                if (file == null || file.directory) continue;
                String name = file.name == null ? "" : file.name;
                String lowerName = name.toLowerCase(Locale.ROOT);
                if (!"assets0.pk3".equals(lowerName) && !"assets2.pk3".equals(lowerName)) continue;

                String path = file.relativePath == null || file.relativePath.isEmpty()
                        ? name : file.relativePath;
                try {
                    if (file.uri == null) throw new IOException("No readable document URI.");
                    byte[] productId = ZipEntryInspector.readEntry(
                            resolver, file.uri, PRODUCT_ID_ENTRY, 4096);
                    boolean found = productId != null;
                    String gameId = found ? identifyProductId(productId) : null;
                    markers.add(new ArchiveMarker(path, name, found, gameId, null));
                } catch (Exception e) {
                    String reason = safeMessage(e.getMessage());
                    warnings.add(name + " (" + reason + ")");
                    markers.add(new ArchiveMarker(path, name, false, null, reason));
                }
            }
        }
        return classify(markers, warnings);
    }

    /** Path-only callers are deliberately not allowed to infer a Jedi title. */
    public static Result uninspected(List<StorageRepository.FileEntry> files) {
        List<ArchiveMarker> markers = new ArrayList<>();
        if (files != null) {
            for (StorageRepository.FileEntry file : files) {
                if (file == null || file.directory) continue;
                String name = file.name == null ? "" : file.name;
                String lowerName = name.toLowerCase(Locale.ROOT);
                if ("assets0.pk3".equals(lowerName) || "assets2.pk3".equals(lowerName)) {
                    String path = file.relativePath == null || file.relativePath.isEmpty()
                            ? name : file.relativePath;
                    markers.add(new ArchiveMarker(path, name, false, null,
                            "PK3 product-id contents were not inspected"));
                }
            }
        }
        return classify(markers, Collections.emptyList());
    }

    /** Pure classifier exposed for deterministic regression tests. */
    public static Result classify(List<ArchiveMarker> markers) {
        return classify(markers, Collections.emptyList());
    }

    private static Result classify(List<ArchiveMarker> markers, List<String> warnings) {
        Map<String, InstallGroup> groups = new LinkedHashMap<>();
        if (markers != null) {
            for (ArchiveMarker marker : markers) {
                if (marker == null) continue;
                String archiveName = marker.name.toLowerCase(Locale.ROOT);
                if (!"assets0.pk3".equals(archiveName) && !"assets2.pk3".equals(archiveName)) continue;
                String directory = parentDirectory(marker.relativePath);
                InstallGroup group = groups.computeIfAbsent(directory, InstallGroup::new);
                if ("assets0.pk3".equals(archiveName)) {
                    group.assets0Path = marker.relativePath;
                    group.productIdInAssets0 |= marker.containsProductId;
                    if (marker.productIdGameId != null) group.productIdGameInAssets0 = marker.productIdGameId;
                } else {
                    group.assets2Path = marker.relativePath;
                    group.productIdInAssets2 |= marker.containsProductId;
                    if (marker.productIdGameId != null) group.productIdGameInAssets2 = marker.productIdGameId;
                }
                group.inspectionFailed |= marker.inspectionError != null;
            }
        }

        Map<String, List<String>> matches = new LinkedHashMap<>();
        Map<String, String> notes = new LinkedHashMap<>();
        java.util.Set<String> ambiguous = new java.util.HashSet<>();

        for (InstallGroup group : groups.values()) {
            boolean outcastKey = OUTCAST_ID.equals(group.productIdGameInAssets0);
            boolean academyKey = ACADEMY_ID.equals(group.productIdGameInAssets2);
            boolean wrongArchiveKey =
                    (group.productIdGameInAssets0 != null && !OUTCAST_ID.equals(group.productIdGameInAssets0))
                    || (group.productIdGameInAssets2 != null && !ACADEMY_ID.equals(group.productIdGameInAssets2));
            boolean hasUnknownKey =
                    (group.productIdInAssets0 && group.productIdGameInAssets0 == null)
                    || (group.productIdInAssets2 && group.productIdGameInAssets2 == null);
            boolean conflictingKeys = outcastKey && academyKey;

            if (wrongArchiveKey || hasUnknownKey || conflictingKeys) {
                markAmbiguous(ambiguous, notes,
                        "The embedded productid.txt entry is present but its byte-exact retail identity "
                                + "does not match the archive/game combination, or conflicting identifiers "
                                + "are present in the same data directory.");
                continue;
            }

            if (outcastKey) {
                addMatch(matches, OUTCAST_ID, group.assets0Path);
                addMatch(matches, OUTCAST_MP_ID, group.assets0Path);
                notes.put(OUTCAST_ID,
                        "The 165-byte product-id key in assets0.pk3 matches the original Jedi Outcast retail identity.");
                notes.put(OUTCAST_MP_ID,
                        "Jedi Outcast retail data was found. This entry is catalog-only: the current OAgin OpenJK Android runtime does not include a Jedi Outcast multiplayer client.");
                continue;
            }

            if (academyKey) {
                if (group.assets0Path != null) {
                    addMatch(matches, ACADEMY_ID, group.assets0Path);
                    addMatch(matches, ACADEMY_MP_ID, group.assets0Path);
                    String academy = "The 165-byte product-id key in assets2.pk3 matches the original Jedi Academy retail identity; "
                            + "assets0.pk3 is also present in the same data directory.";
                    notes.put(ACADEMY_ID, academy);
                    notes.put(ACADEMY_MP_ID, academy);
                } else {
                    ambiguous.add(ACADEMY_ID);
                    ambiguous.add(ACADEMY_MP_ID);
                    String incomplete = "The Jedi Academy retail identity is valid, but the required assets0.pk3 "
                            + "archive is missing from the same data directory.";
                    notes.put(ACADEMY_ID, incomplete);
                    notes.put(ACADEMY_MP_ID, incomplete);
                }
                continue;
            }

            // Archive names alone, or a productid.txt file with unknown contents,
            // are not enough to assert that this is a retail Jedi installation.
            if (group.assets0Path != null || group.assets2Path != null || group.inspectionFailed) {
                markAmbiguous(ambiguous, notes, group.inspectionFailed
                        ? "A Jedi assets archive exists, but its product-id key could not be inspected. "
                                + "Check the document permission or re-import the archive."
                        : "Jedi assets archives were found, but their embedded product-id did not match "
                                + "either original retail identity. A demo or incomplete data set cannot be identified as retail.");
            }
        }

        Map<String, GameDetectionResult.Status> statuses = new LinkedHashMap<>();
        for (String id : new String[]{OUTCAST_ID, OUTCAST_MP_ID, ACADEMY_ID, ACADEMY_MP_ID}) {
            List<String> paths = matches.get(id);
            if (paths != null && !paths.isEmpty()) {
                statuses.put(id, GameDetectionResult.Status.DETECTED);
            } else if (ambiguous.contains(id)) {
                statuses.put(id, GameDetectionResult.Status.AMBIGUOUS);
            } else {
                statuses.put(id, GameDetectionResult.Status.NOT_DETECTED);
            }
        }
        return new Result(statuses, matches, notes, warnings == null ? Collections.emptyList() : warnings);
    }

    private static void markAmbiguous(java.util.Set<String> ambiguous, Map<String, String> notes,
                                      String message) {
        ambiguous.add(OUTCAST_ID);
        ambiguous.add(OUTCAST_MP_ID);
        ambiguous.add(ACADEMY_ID);
        ambiguous.add(ACADEMY_MP_ID);
        notes.put(OUTCAST_ID, message);
        notes.put(OUTCAST_MP_ID, message);
        notes.put(ACADEMY_ID, message);
        notes.put(ACADEMY_MP_ID, message);
    }

    static String identifyProductId(byte[] productId) {
        if (productId == null || productId.length < PRODUCT_ID_BYTES) return null;
        byte[] prefix = new byte[PRODUCT_ID_BYTES];
        System.arraycopy(productId, 0, prefix, 0, PRODUCT_ID_BYTES);
        return gameIdForProductIdDigest(sha256(prefix));
    }

    static String gameIdForProductIdDigest(String digest) {
        if (OUTCAST_PRODUCT_ID_SHA256.equals(digest)) return OUTCAST_ID;
        if (ACADEMY_PRODUCT_ID_SHA256.equals(digest)) return ACADEMY_ID;
        return null;
    }

    private static String sha256(byte[] value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(value);
            StringBuilder hex = new StringBuilder(digest.length * 2);
            for (byte item : digest) hex.append(String.format(Locale.ROOT, "%02x", item & 0xFF));
            return hex.toString();
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is required by Android.", impossible);
        }
    }

    private static void addMatch(Map<String, List<String>> matches, String gameId, String path) {
        if (path == null || path.isEmpty()) return;
        List<String> found = matches.computeIfAbsent(gameId, key -> new ArrayList<>());
        if (!found.contains(path)) found.add(path);
    }

    private static String parentDirectory(String relativePath) {
        String path = relativePath == null ? "" : relativePath.replace('\\', '/');
        int slash = path.lastIndexOf('/');
        return slash < 0 ? "" : path.substring(0, slash).toLowerCase(Locale.ROOT);
    }

    private static String safeMessage(String value) {
        if (value == null || value.trim().isEmpty()) return "archive could not be opened";
        String clean = value.replaceAll("[\\r\\n\\t]", " ").trim();
        return clean.length() > 120 ? clean.substring(0, 120) : clean;
    }
}
