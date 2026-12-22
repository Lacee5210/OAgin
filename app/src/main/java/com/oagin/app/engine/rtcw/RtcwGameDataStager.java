package com.oagin.app.engine.rtcw;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** Selects only the five required single-player PK3 files into private RTCW staging. */
public final class RtcwGameDataStager {
    private static final String DESTINATION_ROOT = "game-incoming/main/";
    private static final List<String> REQUIRED = Collections.unmodifiableList(Arrays.asList(
            "pak0.pk3", "sp_pak1.pk3", "sp_pak2.pk3", "sp_pak3.pk3", "sp_pak4.pk3"));

    private RtcwGameDataStager() { }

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
        private StagedFile(T source, String path) { this.source = source; this.stagedRelativePath = path; }
    }

    public static List<String> requiredFiles() { return REQUIRED; }

    public static <T> List<StagedFile<T>> selectFiles(String pak0RelativePath, List<SourceFile<T>> files)
            throws IOException {
        String marker = normalize(pak0RelativePath);
        int slash = marker.lastIndexOf('/');
        String sourceMain = slash < 0 ? "" : marker.substring(0, slash);
        String markerName = slash < 0 ? marker : marker.substring(slash + 1);
        if (!"pak0.pk3".equalsIgnoreCase(markerName) || !lastComponentIsMain(sourceMain)) {
            throw new IOException("RTCW detection marker must be main/pak0.pk3.");
        }
        String prefix = sourceMain + "/";
        Map<String, SourceFile<T>> selected = new HashMap<>();
        if (files != null) {
            for (SourceFile<T> file : files) {
                if (file == null) continue;
                String path = normalize(file.relativePath.isEmpty() ? file.name : file.relativePath);
                if (!startsWithIgnoreCase(path, prefix)) continue;
                String suffix = path.substring(prefix.length());
                if (suffix.indexOf('/') >= 0) continue; // Only the five root-level main/ packages are staged.
                String key = suffix.toLowerCase(Locale.ROOT);
                if (!REQUIRED.contains(key)) continue;
                if (selected.putIfAbsent(key, file) != null) {
                    throw new IOException("Duplicate case-insensitive RTCW package path: main/" + suffix);
                }
            }
        }
        List<StagedFile<T>> result = new ArrayList<>();
        for (String required : REQUIRED) {
            SourceFile<T> source = selected.get(required);
            if (source == null) throw new IOException("Required RTCW single-player package is missing from source: main/" + required);
            result.add(new StagedFile<>(source.source, DESTINATION_ROOT + required));
        }
        return Collections.unmodifiableList(result);
    }

    private static boolean lastComponentIsMain(String path) {
        int slash = path.lastIndexOf('/');
        String last = slash < 0 ? path : path.substring(slash + 1);
        return "main".equalsIgnoreCase(last);
    }

    private static boolean startsWithIgnoreCase(String value, String prefix) {
        return value.length() >= prefix.length() && value.regionMatches(true, 0, prefix, 0, prefix.length());
    }

    private static String normalize(String raw) throws IOException {
        if (raw == null || raw.trim().isEmpty() || raw.length() > 1024) {
            throw new IOException("RTCW source path is empty or too long.");
        }
        String path = raw.replace((char) 92, '/');
        if (path.startsWith("/") || path.startsWith("~") || path.indexOf((char) 0) >= 0 || path.indexOf(':') >= 0) {
            throw new IOException("Absolute or invalid RTCW source path rejected.");
        }
        String[] parts = path.split("/", -1);
        if (parts.length > 32) throw new IOException("RTCW source path has too many components.");
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) throw new IOException("Unsafe RTCW source path rejected.");
            for (int i = 0; i < part.length(); i++) {
                char c = part.charAt(i);
                if (c < 0x20 || c == 0x7f) throw new IOException("Control character in RTCW source path.");
            }
        }
        return path;
    }
}