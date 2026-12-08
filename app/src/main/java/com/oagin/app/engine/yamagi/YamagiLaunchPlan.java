package com.oagin.app.engine.yamagi;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Validates Quake II PACK files and creates a profile-confined native launch plan. */
public final class YamagiLaunchPlan {
    public final String gameId;
    public final File dataDirectory;
    public final File userDirectory;
    public final File baseDirectory;
    public final File selectedDirectory;
    public final File basePak0;
    public final File primaryPak;
    public final List<File> basePackages;
    public final List<String> arguments;

    private YamagiLaunchPlan(String game, File data, File user, File base, File selected,
                             File basePak, File primary, List<File> baseFiles, List<String> args) {
        gameId = game;
        dataDirectory = data;
        userDirectory = user;
        baseDirectory = base;
        selectedDirectory = selected;
        basePak0 = basePak;
        primaryPak = primary;
        basePackages = Collections.unmodifiableList(new ArrayList<>(baseFiles));
        arguments = Collections.unmodifiableList(new ArrayList<>(args));
    }

    public static YamagiLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !YamagiRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The launch request is not assigned to Yamagi Quake II.");
        }
        String gameDirectoryName = YamagiRuntimeSpec.selectedDirectory(request.gameId);
        if (gameDirectoryName == null) {
            throw new IOException("Yamagi supports Quake II, The Reckoning and Ground Zero only.");
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private Quake II data directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External Yamagi mods are disabled until Android mod loading has been verified.");
        }

        File data = request.gameDirectory.getCanonicalFile();
        File session = data.getParentFile();
        if (session == null || !"game-incoming".equals(data.getName())) {
            throw new IOException("Yamagi requires a private profile game-incoming directory.");
        }
        File user = new File(session, "user-data").getCanonicalFile();
        requireInside(session, user, "profile user-data");
        File base = child(data, "baseq2");
        List<File> baseFiles = new ArrayList<>();
        for (String name : YamagiRuntimeSpec.REQUIRED_BASE_PACKAGES) {
            baseFiles.add(requiredPak(base, name));
        }
        File basePak0 = baseFiles.get(0);

        File selected = child(data, gameDirectoryName);
        File primary = requiredPak(selected, "pak0.pak");
        if (YamagiRuntimeSpec.requiresExpansion(request.gameId)) {
            File suppliedBase = request.baseGameDataFile == null ? null : request.baseGameDataFile.getCanonicalFile();
            if (suppliedBase == null || !basePak0.equals(suppliedBase)) {
                throw new IOException("The Quake II mission pack must reference the staged baseq2/pak0.pak package.");
            }
        }
        File suppliedPrimary = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        if (suppliedPrimary == null || !primary.equals(suppliedPrimary)) {
            throw new IOException("The primary Quake II package path does not match the selected game profile.");
        }

        List<String> args = new ArrayList<>();
        Collections.addAll(args, "-datadir", data.getAbsolutePath(), "-cfgdir", "oagin-yamagi");
        if (YamagiRuntimeSpec.requiresExpansion(request.gameId)) {
            Collections.addAll(args, "-game", gameDirectoryName);
        }
        Collections.addAll(args, "+set", "vid_renderer", "gles3", "+set", "vid_fullscreen", "1",
                "+set", "cl_maxfps", "60");
        return new YamagiLaunchPlan(request.gameId, data, user, base, selected, basePak0, primary, baseFiles, args);
    }

    private static File requiredPak(File directory, String name) throws IOException {
        File canonicalDirectory = directory.getCanonicalFile();
        File candidate = new File(canonicalDirectory, name).getCanonicalFile();
        requireInside(canonicalDirectory, candidate, name);
        if (!candidate.isFile() || !candidate.canRead() || candidate.length() < 12 || candidate.length() > 0xffffffffL) {
            throw new IOException("Required Quake II package is missing, unreadable or too large: " + name);
        }
        validatePak(candidate);
        return candidate;
    }

    private static void validatePak(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            if (input.read() != 'P' || input.read() != 'A' || input.read() != 'C' || input.read() != 'K') {
                throw new IOException("Invalid Quake II PACK header: " + file.getName());
            }
            long directoryOffset = readUnsignedIntLE(input);
            long directoryLength = readUnsignedIntLE(input);
            long fileLength = input.length();
            if (directoryLength == 0 || directoryLength % 64 != 0 || directoryLength > 64L * 1024L * 1024L
                    || directoryOffset < 12 || directoryOffset > fileLength
                    || directoryLength > fileLength - directoryOffset) {
                throw new IOException("Invalid Quake II PACK directory bounds: " + file.getName());
            }
            long entries = directoryLength / 64;
            if (entries > 65536) throw new IOException("Quake II PACK contains too many directory entries.");
            Set<String> names = new HashSet<>();
            input.seek(directoryOffset);
            for (long i = 0; i < entries; i++) {
                byte[] rawName = new byte[56];
                input.readFully(rawName);
                long offset = readUnsignedIntLE(input);
                long size = readUnsignedIntLE(input);
                int end = 0;
                while (end < rawName.length && rawName[end] != 0) end++;
                if (end == 0) throw new IOException("Quake II PACK contains an empty entry name.");
                String name = new String(rawName, 0, end, java.nio.charset.StandardCharsets.ISO_8859_1)
                        .replace('\\', '/');
                String lower = name.toLowerCase(Locale.ROOT);
                if (name.startsWith("/") || name.matches("^[A-Za-z]:.*")) {
                    throw new IOException("Quake II PACK contains an absolute entry path.");
                }
                for (String component : name.split("/", -1)) {
                    if (component.isEmpty() || ".".equals(component) || "..".equals(component)
                            || component.indexOf(':') >= 0 || component.indexOf('\0') >= 0) {
                        throw new IOException("Quake II PACK contains an unsafe entry path.");
                    }
                }
                if (!names.add(lower)) throw new IOException("Quake II PACK contains duplicate or case-colliding paths.");
                if (offset < 12 || offset > directoryOffset || size > directoryOffset - offset) {
                    throw new IOException("Quake II PACK contains an out-of-range entry.");
                }
            }
        }
    }

    private static long readUnsignedIntLE(RandomAccessFile input) throws IOException {
        long b0 = input.readUnsignedByte();
        long b1 = input.readUnsignedByte();
        long b2 = input.readUnsignedByte();
        long b3 = input.readUnsignedByte();
        return b0 | (b1 << 8) | (b2 << 16) | (b3 << 24);
    }

    private static File child(File parent, String name) throws IOException {
        File root = parent.getCanonicalFile();
        File child = new File(root, name).getCanonicalFile();
        requireInside(root, child, name);
        return child;
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String candidatePath = candidate.getCanonicalPath();
        if (!candidatePath.startsWith(rootPath + File.separator)) {
            throw new IOException("The " + label + " path escapes its private Quake II profile directory.");
        }
    }
}
