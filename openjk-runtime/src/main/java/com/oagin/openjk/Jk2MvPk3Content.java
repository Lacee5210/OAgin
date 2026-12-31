package com.oagin.openjk;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * Compares PK3 payloads without depending on ZIP timestamps, compression levels,
 * central-directory ordering or other container metadata.
 *
 * This is used only to migrate the OAgin-generated JK2MV menu PK3 in a private
 * profile. A different existing PK3 is never overwritten.
 */
public final class Jk2MvPk3Content {
    private static final int MAX_ENTRIES = 8192;
    private static final long MAX_UNCOMPRESSED_BYTES = 64L * 1024L * 1024L;

    private Jk2MvPk3Content() { }

    /**
     * Returns true only when both ZIP archives contain the same paths and the
     * exact same uncompressed bytes for every file. ZIP metadata may differ.
     *
     * @throws IOException if either archive is invalid, ambiguous, unsafe or exceeds limits
     */
    public static boolean hasSamePayload(File existing, File authenticated) throws IOException {
        if (existing == null || authenticated == null) return false;
        Map<String, String> oldPayload = readPayloadIndex(existing);
        Map<String, String> newPayload = readPayloadIndex(authenticated);
        return oldPayload.equals(newPayload);
    }

    private static Map<String, String> readPayloadIndex(File archive) throws IOException {
        if (!archive.isFile() || archive.length() < 22) {
            throw new IOException("PK3 is missing or too small.");
        }

        Map<String, String> payload = new TreeMap<>();
        Set<String> foldedNames = new HashSet<>();
        long totalBytes = 0L;

        try (ZipFile zip = new ZipFile(archive)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String name = entry.getName();
                if (!isSafeEntryName(name)) throw new IOException("PK3 contains an unsafe entry path.");
                if (entry.isDirectory()) continue;

                String folded = name.toLowerCase(Locale.ROOT);
                if (!foldedNames.add(folded)) {
                    throw new IOException("PK3 contains duplicate case-insensitive entry paths.");
                }
                if (payload.size() >= MAX_ENTRIES) throw new IOException("PK3 contains too many entries.");
                long declaredSize = entry.getSize();
                if (declaredSize > MAX_UNCOMPRESSED_BYTES) {
                    throw new IOException("PK3 entry exceeds the comparison size limit.");
                }

                MessageDigest digest = newDigest();
                long entryBytes = 0L;
                try (InputStream input = zip.getInputStream(entry)) {
                    byte[] buffer = new byte[16 * 1024];
                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        if (count == 0) continue;
                        entryBytes += count;
                        totalBytes += count;
                        if (entryBytes > MAX_UNCOMPRESSED_BYTES
                                || totalBytes > MAX_UNCOMPRESSED_BYTES) {
                            throw new IOException("PK3 exceeds the uncompressed comparison size limit.");
                        }
                        digest.update(buffer, 0, count);
                    }
                }
                if (declaredSize >= 0L && declaredSize != entryBytes) {
                    throw new IOException("PK3 entry size is inconsistent.");
                }
                payload.put(name, entryBytes + ":" + hex(digest.digest()));
            }
        }

        if (payload.isEmpty()) throw new IOException("PK3 contains no file entries.");
        return payload;
    }

    private static boolean isSafeEntryName(String name) {
        if (name == null || name.isEmpty() || name.startsWith("/") || name.startsWith("\\")
                || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0 || name.indexOf('\0') >= 0) {
            return false;
        }
        String normalized = name.endsWith("/") ? name.substring(0, name.length() - 1) : name;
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

    private static MessageDigest newDigest() throws IOException {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IOException("SHA-256 is unavailable.", e);
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) value.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        return value.toString();
    }
}
