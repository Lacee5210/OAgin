package com.oagin.app.engine.doom3bfg;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Locale;
import java.util.stream.Stream;

/** Bounded, read-only validator for the pinned DOOM 3 BFG .resources container format. */
public final class Doom3BfgResourceInspector {
    public static final int RESOURCE_FILE_MAGIC = 0xD000000D;
    private static final long HEADER_SIZE = 12L;
    private static final int MAX_TABLE_BYTES = 256 * 1024 * 1024;
    private static final int MAX_RESOURCE_ENTRIES = 1_000_000;
    private static final int MAX_RESOURCE_PATH_BYTES = 255;
    private static final int MAX_RESOURCE_FILES = 50_000;

    private Doom3BfgResourceInspector() { }

    public static int validateBase(File baseDirectory) throws IOException {
        if (baseDirectory == null || !baseDirectory.isDirectory() || Files.isSymbolicLink(baseDirectory.toPath())) {
            throw new IOException("BFG base directory is missing or is not a regular directory.");
        }
        File root = baseDirectory.getCanonicalFile();
        File common = new File(root, "_common.resources").getCanonicalFile();
        if (!common.toPath().startsWith(root.toPath()) || !common.isFile() || Files.isSymbolicLink(common.toPath())) {
            throw new IOException("The BFG base directory must contain a readable _common.resources file.");
        }
        int checked = 0;
        try (Stream<java.nio.file.Path> paths = Files.walk(root.toPath())) {
            java.util.Iterator<java.nio.file.Path> iterator = paths.iterator();
            while (iterator.hasNext()) {
                java.nio.file.Path path = iterator.next();
                if (Files.isSymbolicLink(path)) throw new IOException("Symbolic links are not allowed in BFG game data: " + path.getFileName());
                if (!Files.isRegularFile(path)) continue;
                if (++checked > MAX_RESOURCE_FILES) throw new IOException("BFG base directory contains too many files.");
                if (path.getFileName().toString().toLowerCase(Locale.ROOT).endsWith(".resources")) {
                    validateResourceFile(path.toFile());
                }
            }
        }
        if (checked == 0) throw new IOException("BFG base directory is empty.");
        return checked;
    }

    public static void validateResourceFile(File file) throws IOException {
        if (file == null || Files.isSymbolicLink(file.toPath()) || !file.isFile() || !file.canRead()) {
            throw new IOException("BFG .resources file is missing, unreadable or a symbolic link.");
        }
        long fileSize = file.length();
        if (fileSize < HEADER_SIZE) throw new IOException("BFG resource file is shorter than its 12-byte header: " + file.getName());

        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            int magic = input.readInt();
            int tableOffset = input.readInt();
            int tableLength = input.readInt();
            if (magic != RESOURCE_FILE_MAGIC) throw new IOException("Wrong BFG resource magic in " + file.getName());
            if (tableOffset < HEADER_SIZE) throw new IOException("BFG resource table starts inside its fixed header.");
            if (tableLength < 4 || tableLength > MAX_TABLE_BYTES) throw new IOException("BFG resource table length is outside safety limits.");
            long tableEnd = (long) tableOffset + (long) tableLength;
            if (tableEnd > fileSize) throw new IOException("BFG resource table extends past end of file.");

            input.seek(tableOffset);
            long cursor = tableOffset;
            int count = input.readInt();
            cursor += 4L;
            if (count < 0 || count > MAX_RESOURCE_ENTRIES) throw new IOException("BFG resource entry count is outside safety limits.");
            long remaining = tableEnd - cursor;

            for (int index = 0; index < count; index++) {
                if (remaining < 4L) throw new IOException("Truncated BFG resource path-length field.");
                int pathLength = readLittleEndianInt(input);
                cursor += 4L;
                remaining -= 4L;
                if (pathLength <= 0 || pathLength > MAX_RESOURCE_PATH_BYTES || remaining < (long) pathLength + 8L) {
                    throw new IOException("Invalid or truncated BFG resource path record.");
                }
                byte[] raw = new byte[pathLength];
                input.readFully(raw);
                cursor += pathLength;
                remaining -= pathLength;
                // The pinned RBDoom3BFG parser lowercases every path and
                // deliberately indexes every record, including duplicate/case-only
                // collisions. Keep validating each path, but do not reject a valid
                // container merely because the engine's hash table has duplicate keys.
                final String path;
                try {
                    path = normalizeResourcePath(raw);
                } catch (IOException invalidPath) {
                    throw new IOException("Invalid BFG resource record #" + index + " in "
                            + file.getName() + ": " + invalidPath.getMessage(), invalidPath);
                }

                int offset = input.readInt();
                int length = input.readInt();
                cursor += 8L;
                remaining -= 8L;
                if (offset < HEADER_SIZE || length < 0) throw new IOException("BFG resource payload has an invalid offset or length: " + path);
                long end = (long) offset + (long) length;
                if (end > fileSize) throw new IOException("BFG resource payload extends past end of file: " + path);
                if (offset > tableOffset || end > tableOffset) throw new IOException("BFG resource payload overlaps its directory table: " + path);
            }
        }
    }

    private static int readLittleEndianInt(RandomAccessFile input) throws IOException {
        int b0 = input.read();
        int b1 = input.read();
        int b2 = input.read();
        int b3 = input.read();
        if ((b0 | b1 | b2 | b3) < 0) throw new IOException("Truncated little-endian BFG resource path length.");
        return (b0 & 0xff) | ((b1 & 0xff) << 8) | ((b2 & 0xff) << 16) | (b3 << 24);
    }

    private static String normalizeResourcePath(byte[] bytes) throws IOException {
        final String decoded;
        try {
            decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN)).toString();
        } catch (CharacterCodingException error) {
            throw new IOException("BFG resource path is not valid UTF-8.", error);
        }
        String normalized = decoded.replace('\\', '/');
        if (normalized.isEmpty() || normalized.startsWith("/") || (normalized.length() >= 2 && normalized.charAt(1) == ':')) {
            throw new IOException("BFG resource path is absolute or empty.");
        }
        for (int i = 0; i < normalized.length(); i++) {
            char character = normalized.charAt(i);
            if (character < 0x20 || character == 0x7f) throw new IOException("BFG resource path contains a control character.");
        }
        String[] parts = normalized.split("/", -1);
        for (int index = 0; index < parts.length; index++) {
            String part = parts[index];
            // RBDoom3BFG keeps resource-table names as hash keys: Init only
            // converts backslashes and lowercases them. Its filesystem accepts
            // "." and repeated separators, so do not treat those as traversal.
            // OpenFileReadFlags explicitly rejects ".." to prevent backing up
            // out of the game-data root; mirror that restriction here.
            String forbiddenMarker = part.contains("..") ? ".."
                    : (part.contains("::") ? "::" : null);
            if (forbiddenMarker != null) {
                throw new IOException("BFG resource path contains a forbidden '" + forbiddenMarker + "' marker "
                        + "in component #" + index + " ('" + part + "'): '" + normalized + "'.");
            }
        }
        return normalized.toLowerCase(Locale.ROOT);
    }
}
