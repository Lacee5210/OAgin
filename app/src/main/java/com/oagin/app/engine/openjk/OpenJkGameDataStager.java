package com.oagin.app.engine.openjk;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Builds a safe staging set from the complete source base/ directory.
 *
 * The legacy title-folder contract requires assets0.pk3 directly inside base/.
 * The complete base subtree is imported once into profile-private base/ and
 * reused on later launches without clearing or recopying existing files.
 */
public final class OpenJkGameDataStager {
    private static final String DESTINATION_ROOT = "game-incoming/base/";

    private OpenJkGameDataStager() { }

    public static final class SourceFile<T> {
        public final String name;
        public final String relativePath;
        public final T source;

        public SourceFile(String name, String relativePath, T source) {
            this.name = name == null ? "" : name;
            this.relativePath = relativePath == null ? "" : relativePath;
            this.source = source;
        }
    }

    public static final class StagedFile<T> {
        public final T source;
        public final String stagedRelativePath;

        private StagedFile(T source, String stagedRelativePath) {
            this.source = source;
            this.stagedRelativePath = stagedRelativePath;
        }
    }

    /**
     * Selects every file in the detected source base/ directory and maps it to
     * the private game-incoming/base/ directory. The assets0.pk3 marker must be
     * directly inside base/; title-folder identification is handled separately.
     *
     * @throws IOException if the marker is misplaced, the primary package is
     *                     missing, a path is unsafe, or two files collide after staging.
     */
    public static <T> List<StagedFile<T>> selectFiles(
            String assets0RelativePath, List<SourceFile<T>> files) throws IOException {
        String markerPath = normalizeRelativePath(assets0RelativePath);
        int markerSlash = markerPath.lastIndexOf('/');
        String sourceDirectory = markerSlash < 0 ? "" : markerPath.substring(0, markerSlash);
        String markerName = markerSlash < 0 ? markerPath : markerPath.substring(markerSlash + 1);
        if (!"assets0.pk3".equalsIgnoreCase(markerName)) {
            throw new IOException("The OpenJK staging marker must be assets0.pk3.");
        }
        int sourceDirectorySlash = sourceDirectory.lastIndexOf('/');
        String sourceDirectoryName = sourceDirectorySlash < 0
                ? sourceDirectory : sourceDirectory.substring(sourceDirectorySlash + 1);
        if (!"base".equalsIgnoreCase(sourceDirectoryName)) {
            throw new IOException("The detected Jedi assets0.pk3 must be directly inside the game's base/ directory.");
        }

        String sourcePrefix = sourceDirectory + "/";
        Set<String> seen = new HashSet<>();
        List<StagedFile<T>> staged = new ArrayList<>();
        boolean primaryIncluded = false;

        if (files != null) {
            for (SourceFile<T> file : files) {
                if (file == null) continue;
                String candidatePath = normalizeRelativePath(
                        file.relativePath.isEmpty() ? file.name : file.relativePath);
                if (!startsWithIgnoreCase(candidatePath, sourcePrefix)) continue;

                String suffix = candidatePath.substring(sourcePrefix.length());
                if (suffix.isEmpty()) continue;
                validateSafeSuffix(suffix);

                int suffixSlash = suffix.lastIndexOf('/');
                String parent = suffixSlash < 0 ? "" : suffix.substring(0, suffixSlash);
                String fileName = suffixSlash < 0 ? suffix : suffix.substring(suffixSlash + 1);
                if (fileName.matches("(?i)assets[0-9]+\\.pk3")) {
                    fileName = fileName.toLowerCase(Locale.ROOT);
                }
                String stagedSuffix = parent.isEmpty() ? fileName : parent + "/" + fileName;
                String stagedPath = DESTINATION_ROOT + stagedSuffix;
                String key = stagedPath.toLowerCase(Locale.ROOT);
                if (!seen.add(key)) {
                    throw new IOException("Duplicate case-insensitive OpenJK staging path: " + stagedPath);
                }
                if ((DESTINATION_ROOT + "assets0.pk3").equals(key)) {
                    primaryIncluded = true;
                }
                staged.add(new StagedFile<>(file.source, stagedPath));
            }
        }

        if (!primaryIncluded) {
            throw new IOException("The required assets0.pk3 could not be included from the detected data directory.");
        }
        return Collections.unmodifiableList(staged);
    }

    private static boolean startsWithIgnoreCase(String value, String prefix) {
        return value.length() >= prefix.length()
                && value.regionMatches(true, 0, prefix, 0, prefix.length());
    }

    private static String normalizeRelativePath(String raw) throws IOException {
        if (raw == null || raw.trim().isEmpty()) {
            throw new IOException("A selected OpenJK file has no relative path.");
        }
        if (raw.length() > 1024) throw new IOException("An OpenJK relative path is too long.");
        String normalized = raw.replace('\\', '/');
        if (normalized.startsWith("/") || normalized.startsWith("~")
                || normalized.indexOf('\0') >= 0) {
            throw new IOException("Absolute or invalid OpenJK paths are not allowed.");
        }
        String[] parts = normalized.split("/", -1);
        if (parts.length > 32) throw new IOException("An OpenJK path has too many directory levels.");
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) {
                throw new IOException("Unsafe OpenJK relative path rejected.");
            }
            for (int i = 0; i < part.length(); i++) {
                char c = part.charAt(i);
                if (c < 0x20 || c == 0x7f) throw new IOException("Control character in OpenJK relative path.");
            }
        }
        return normalized;
    }

    private static void validateSafeSuffix(String suffix) throws IOException {
        String[] parts = suffix.split("/", -1);
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) {
                throw new IOException("Unsafe OpenJK subtree path rejected.");
            }
        }
    }
}
