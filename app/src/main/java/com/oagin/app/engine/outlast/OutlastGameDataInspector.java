package com.oagin.app.engine.outlast;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.stream.Stream;

/** Bounded, read-only validator for owner-supplied Linux Outlast game installations. */
public final class OutlastGameDataInspector {
    public static final String EXECUTABLE = "Binaries/Linux/OLGame.x86_64";
    private static final long MAX_TOTAL_BYTES = 8L * 1024L * 1024L * 1024L;
    private static final int MAX_FILES = 50000;
    private static final String[] ALLOWED_ROOTS = {"Engine/", "OLGame/"};

    private OutlastGameDataInspector() { }

    public static final class Result {
        public final int files;
        public final long bytes;
        public final File executable;

        Result(int files, long bytes, File executable) {
            this.files = files;
            this.bytes = bytes;
            this.executable = executable;
        }
    }

    /**
     * Finds the selected installation root from the exact scanner signature.
     * The returned prefix ends immediately before Binaries/Linux/OLGame.x86_64.
     */
    public static String installationPrefixForMarker(String markerPath) throws IOException {
        String normalized = normalizeRelativePath(markerPath);
        String expected = EXECUTABLE.toLowerCase(Locale.ROOT);
        String lower = normalized.toLowerCase(Locale.ROOT);
        if (!lower.endsWith(expected)) {
            throw new IOException("The detected Outlast executable is not at Binaries/Linux/OLGame.x86_64.");
        }
        return normalized.substring(0, normalized.length() - EXECUTABLE.length());
    }

    public static String relativePathInsideInstall(String scannerPath, String prefix) throws IOException {
        String normalized = normalizeRelativePath(scannerPath);
        String safePrefix = prefix == null ? "" : normalizePrefix(prefix);
        if (!normalized.regionMatches(true, 0, safePrefix, 0, safePrefix.length())) return null;
        String relative = normalized.substring(safePrefix.length());
        if (relative.isEmpty()) return null;
        String lower = relative.toLowerCase(Locale.ROOT);
        if (lower.equals(EXECUTABLE.toLowerCase(Locale.ROOT))) return relative;
        for (String allowed : ALLOWED_ROOTS) {
            if (lower.startsWith(allowed.toLowerCase(Locale.ROOT))) return relative;
        }
        return null;
    }

    public static Result validateBase(File gameRoot) throws IOException {
        if (gameRoot == null || Files.isSymbolicLink(gameRoot.toPath()) || !gameRoot.isDirectory()) {
            throw new IOException("The private Outlast game directory is missing or is not a regular directory.");
        }
        File root = gameRoot.getCanonicalFile();
        requireNonEmptyDirectory(root, "Engine");
        requireNonEmptyDirectory(root, "OLGame");

        File executable = new File(root, EXECUTABLE).getCanonicalFile();
        if (!isInside(root, executable) || Files.isSymbolicLink(executable.toPath()) || !executable.isFile()) {
            throw new IOException("The complete Linux Binaries/Linux/OLGame.x86_64 executable is required.");
        }
        validateLinuxX86_64Executable(executable);

        int files = 0;
        long bytes = 0;
        try (Stream<Path> paths = Files.walk(root.toPath())) {
            java.util.Iterator<Path> iterator = paths.iterator();
            while (iterator.hasNext()) {
                Path path = iterator.next();
                if (Files.isSymbolicLink(path)) throw new IOException("Symbolic links are not allowed in Outlast data: " + path.getFileName());
                File current = path.toFile().getCanonicalFile();
                if (!isInside(root, current) && !root.equals(current)) {
                    throw new IOException("Outlast data path escaped its private installation root.");
                }
                if (!Files.isRegularFile(path)) continue;
                if (++files > MAX_FILES) throw new IOException("Outlast installation exceeds the 50,000-file safety limit.");
                long length = Files.size(path);
                if (length < 0 || bytes > MAX_TOTAL_BYTES - length) {
                    throw new IOException("Outlast installation exceeds OAgin's 8 GiB staging limit.");
                }
                bytes += length;
            }
        }
        if (files == 0) throw new IOException("The Outlast installation contains no regular files.");
        return new Result(files, bytes, executable);
    }

    /** Detection-only structural check. Campaign activation remains explicitly disabled. */
    public static Result validateWhistleblowerOverlay(File gameRoot) throws IOException {
        Result base = validateBase(gameRoot);
        File dlc = new File(gameRoot, "OLGame/CookedLinuxDLC").getCanonicalFile();
        File root = gameRoot.getCanonicalFile();
        if (!isInside(root, dlc) || Files.isSymbolicLink(dlc.toPath()) || !dlc.isDirectory()) {
            throw new IOException("The complete OLGame/CookedLinuxDLC directory is required for Whistleblower.");
        }
        File marker = new File(dlc, "GlobalPersistentCookerData.upk").getCanonicalFile();
        if (!isInside(dlc, marker) || Files.isSymbolicLink(marker.toPath()) || !marker.isFile() || marker.length() == 0) {
            throw new IOException("Whistleblower DLC marker is missing or invalid.");
        }
        int files = 0;
        try (Stream<Path> paths = Files.walk(dlc.toPath())) {
            java.util.Iterator<Path> iterator = paths.iterator();
            while (iterator.hasNext()) {
                Path path = iterator.next();
                if (Files.isSymbolicLink(path)) throw new IOException("Symbolic links are not allowed in Whistleblower data.");
                if (Files.isRegularFile(path)) files++;
            }
        }
        if (files < 2) throw new IOException("Whistleblower DLC tree is incomplete; a marker file alone is insufficient.");
        return base;
    }

    private static void validateLinuxX86_64Executable(File executable) throws IOException {
        try (RandomAccessFile file = new RandomAccessFile(executable, "r")) {
            if (file.length() < 64 || file.readUnsignedByte() != 0x7f
                    || file.readUnsignedByte() != 'E' || file.readUnsignedByte() != 'L'
                    || file.readUnsignedByte() != 'F' || file.readUnsignedByte() != 2
                    || file.readUnsignedByte() != 1) {
                throw new IOException("Outlast requires the Linux ELF64 little-endian executable, not Windows OLGame.exe.");
            }
            file.seek(18);
            int machine = file.readUnsignedByte() | (file.readUnsignedByte() << 8);
            if (machine != 62) throw new IOException("Outlast executable must target Linux x86-64 (EM_X86_64).");
        }
    }

    private static void requireNonEmptyDirectory(File root, String relative) throws IOException {
        File directory = new File(root, relative).getCanonicalFile();
        if (!isInside(root, directory) || Files.isSymbolicLink(directory.toPath()) || !directory.isDirectory()) {
            throw new IOException("The complete Outlast " + relative + "/ directory is required.");
        }
        File[] children = directory.listFiles();
        if (children == null || children.length == 0) {
            throw new IOException("The Outlast " + relative + "/ directory is empty or unreadable.");
        }
    }

    private static boolean isInside(File root, File child) throws IOException {
        String rootPath = root.getCanonicalPath() + File.separator;
        return child.getCanonicalPath().startsWith(rootPath);
    }

    private static String normalizePrefix(String prefix) throws IOException {
        String value = prefix.replace('\\', '/');
        if (!value.isEmpty() && !value.endsWith("/")) value += "/";
        if (value.startsWith("/") || value.contains(":")) throw new IOException("Unsafe Outlast installation prefix.");
        for (String part : value.split("/")) {
            if (part.isEmpty()) continue;
            if (".".equals(part) || "..".equals(part)) throw new IOException("Unsafe Outlast installation prefix.");
        }
        return value;
    }

    private static String normalizeRelativePath(String path) throws IOException {
        if (path == null || path.trim().isEmpty()) throw new IOException("Outlast scanner returned an empty path.");
        String value = path.replace('\\', '/');
        if (value.startsWith("/") || value.contains(":")) throw new IOException("Outlast scanner returned an absolute path.");
        for (String part : value.split("/", -1)) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Outlast scanner returned an unsafe relative path.");
            }
        }
        return value;
    }
}
