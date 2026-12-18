package com.oagin.app.engine.outlast;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.stream.Stream;

/**
 * Bounded, read-only validator for a complete user-owned Linux Outlast installation.
 * The Windows executable is deliberately not accepted by this runtime.
 */
public final class OutlastGameDataInspector {
    public static final String EXECUTABLE = "Binaries/Linux/OLGame.x86_64";
    private static final long MAX_TOTAL_BYTES = 8L * 1024L * 1024L * 1024L;
    private static final int MAX_FILES = 50000;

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

    public static Result validateBase(File gameRoot) throws IOException {
        if (gameRoot == null || Files.isSymbolicLink(gameRoot.toPath()) || !gameRoot.isDirectory()) {
            throw new IOException("The selected Outlast Linux game directory is missing or unsafe.");
        }
        File root = gameRoot.getCanonicalFile();
        File engine = resolveInside(root, "Engine");
        File game = resolveInside(root, "OLGame");
        File executable = resolveInside(root, EXECUTABLE);
        if (!engine.isDirectory() || !game.isDirectory()) {
            throw new IOException("The complete Outlast installation must contain Engine/ and OLGame/.");
        }
        if (!executable.isFile() || executable.length() < 64L) {
            throw new IOException("Missing Binaries/Linux/OLGame.x86_64. The Windows OLGame.exe cannot be used by this Linux runtime.");
        }
        verifyLinuxX86_64Executable(executable);

        int files = 0;
        long bytes = 0L;
        int engineFiles = 0;
        int gameFiles = 0;
        try (Stream<Path> paths = Files.walk(root.toPath())) {
            java.util.Iterator<Path> iterator = paths.iterator();
            while (iterator.hasNext()) {
                Path path = iterator.next();
                if (Files.isSymbolicLink(path)) {
                    throw new IOException("Symbolic links are not allowed in Outlast data: " + path.getFileName());
                }
                File current = path.toFile().getCanonicalFile();
                if (!root.equals(current) && !isInside(root, current)) {
                    throw new IOException("An Outlast game-data path escaped the selected installation root.");
                }
                if (!Files.isRegularFile(path)) continue;
                if (++files > MAX_FILES) {
                    throw new IOException("Outlast installation exceeds the 50,000-file safety limit.");
                }
                long length = Files.size(path);
                if (length < 0L || bytes > MAX_TOTAL_BYTES - length) {
                    throw new IOException("Outlast installation exceeds OAgin's 8 GiB staging limit.");
                }
                bytes += length;
                if (isInside(engine, current)) engineFiles++;
                if (isInside(game, current)) gameFiles++;
            }
        }
        if (files == 0 || engineFiles == 0 || gameFiles == 0) {
            throw new IOException("Outlast Engine/ and OLGame/ must both contain game files; a partial folder is not launchable.");
        }
        return new Result(files, bytes, executable);
    }

    private static File resolveInside(File root, String relative) throws IOException {
        File current = root;
        for (String part : relative.split("/")) {
            current = new File(current, part);
            if (Files.isSymbolicLink(current.toPath())) {
                throw new IOException("Symbolic links are not allowed in the Outlast installation: " + part);
            }
        }
        File canonical = current.getCanonicalFile();
        if (!isInside(root, canonical)) {
            throw new IOException("An Outlast game-data path escaped the selected installation root.");
        }
        return canonical;
    }

    private static boolean isInside(File root, File child) throws IOException {
        String rootPath = root.getCanonicalPath() + File.separator;
        return child.getCanonicalPath().startsWith(rootPath);
    }

    private static void verifyLinuxX86_64Executable(File executable) throws IOException {
        try (RandomAccessFile file = new RandomAccessFile(executable, "r")) {
            if (file.length() < 64L || file.readUnsignedByte() != 0x7f
                    || file.readUnsignedByte() != 'E' || file.readUnsignedByte() != 'L'
                    || file.readUnsignedByte() != 'F' || file.readUnsignedByte() != 2
                    || file.readUnsignedByte() != 1) {
                throw new IOException("Outlast requires a little-endian ELF64 Linux executable, not Windows OLGame.exe.");
            }
            file.seek(18L);
            int machine = file.readUnsignedByte() | (file.readUnsignedByte() << 8);
            if (machine != 62) {
                throw new IOException("Outlast executable must target Linux x86-64 (EM_X86_64).");
            }
        }
    }
}
