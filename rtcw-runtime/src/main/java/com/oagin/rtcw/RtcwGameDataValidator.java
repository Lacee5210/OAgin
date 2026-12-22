package com.oagin.rtcw;

import java.io.File;
import java.io.IOException;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipException;
import java.util.zip.ZipFile;

/** Read-only validation of the user's RTCW single-player PK3 set. No archive is extracted here. */
public final class RtcwGameDataValidator {
    private static final long MAX_ENTRY_BYTES = 2L * 1024L * 1024L * 1024L;
    private static final long MAX_TOTAL_UNCOMPRESSED_BYTES = 4L * 1024L * 1024L * 1024L;

    public static final String[] REQUIRED_PACKAGES = {
            "pak0.pk3", "sp_pak1.pk3", "sp_pak2.pk3", "sp_pak3.pk3", "sp_pak4.pk3"
    };

    private RtcwGameDataValidator() { }

    public static File validate(File gameRoot) throws IOException {
        if (gameRoot == null) throw new IOException("RTCW game data directory is missing.");
        File root = gameRoot.getCanonicalFile();
        if (!root.isDirectory()) throw new IOException("RTCW game data directory is not available.");
        File main = new File(root, "main").getCanonicalFile();
        if (!isInside(main, root) || !main.isDirectory()) {
            throw new IOException("RTCW requires a main/ game-data directory.");
        }
        for (String name : REQUIRED_PACKAGES) {
            File archive = new File(main, name).getCanonicalFile();
            if (!isInside(archive, main) || !archive.isFile() || !archive.canRead() || archive.length() < 22) {
                throw new IOException("Required RTCW single-player package is missing or unreadable: main/" + name);
            }
            validatePk3(archive);
        }
        return main;
    }

    public static void validatePk3(File archive) throws IOException {
        Set<String> names = new HashSet<>();
        int files = 0;
        long totalUncompressedBytes = 0L;
        try (ZipFile zip = new ZipFile(archive)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String name = entry.getName();
                if (!isSafeEntryPath(name)) {
                    throw new IOException("RTCW PK3 contains an unsafe archive path: " + shortName(name));
                }
                if (!names.add(name.toLowerCase(Locale.ROOT))) {
                    throw new IOException("RTCW PK3 contains duplicate case-insensitive paths: " + shortName(name));
                }
                if (!entry.isDirectory()) {
                    files++;
                    long uncompressed = entry.getSize();
                    long compressed = entry.getCompressedSize();
                    if (uncompressed < 0L || compressed < 0L) {
                        throw new IOException("RTCW PK3 contains an entry with unknown ZIP size metadata: " + shortName(name));
                    }
                    if (uncompressed > MAX_ENTRY_BYTES) {
                        throw new IOException("RTCW PK3 contains an oversized file entry: " + shortName(name));
                    }
                    if (Long.MAX_VALUE - totalUncompressedBytes < uncompressed) {
                        throw new IOException("RTCW PK3 uncompressed size metadata overflows.");
                    }
                    totalUncompressedBytes += uncompressed;
                    if (totalUncompressedBytes > MAX_TOTAL_UNCOMPRESSED_BYTES) {
                        throw new IOException("RTCW PK3 exceeds the total uncompressed-size limit.");
                    }
                }
                if (names.size() > 200000) throw new IOException("RTCW PK3 contains too many entries.");
                if (names.size() > 200000) throw new IOException("RTCW PK3 contains too many entries.");
            }
        } catch (ZipException error) {
            throw new IOException("RTCW package is not a valid PK3/ZIP archive: " + archive.getName(), error);
        }
        if (files == 0) throw new IOException("RTCW PK3 archive is empty: " + archive.getName());
    }

    public static boolean isSafeEntryPath(String path) {
        if (path == null || path.isEmpty() || path.startsWith("/") || path.startsWith("\\\\")
                || path.indexOf((char) 92) >= 0 || path.indexOf(':') >= 0 || path.indexOf((char) 0) >= 0) return false;
        String normalized = path.endsWith("/") ? path.substring(0, path.length() - 1) : path;
        if (normalized.isEmpty()) return false;
        String[] parts = normalized.split("/", -1);
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) return false;
            for (int i = 0; i < part.length(); i++) {
                char c = part.charAt(i);
                if (c < 0x20 || c == 0x7f) return false;
            }
        }
        return true;
    }

    private static boolean isInside(File child, File root) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        return childPath.startsWith(rootPath + File.separator);
    }

    private static String shortName(String value) {
        if (value == null) return "(null)";
        String clean = value.replace('\n', ' ').replace('\r', ' ');
        return clean.length() > 96 ? clean.substring(0, 96) : clean;
    }
}