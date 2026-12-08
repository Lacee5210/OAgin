package com.oagin.app.engine.quakespasm;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Validates Quake PAK archives and constructs a path-confined launch plan. */
public final class QuakeSpasmLaunchPlan {
    public final String gameId;
    public final File dataDirectory;
    public final File userDirectory;
    public final File primaryPak;
    public final File basePak0;
    public final File basePak1;
    public final List<String> arguments;

    private QuakeSpasmLaunchPlan(String game, File data, File user, File primary,
                                 File pak0, File pak1, List<String> args) {
        gameId = game; dataDirectory = data; userDirectory = user; primaryPak = primary;
        basePak0 = pak0; basePak1 = pak1;
        arguments = Collections.unmodifiableList(new ArrayList<>(args));
    }

    public static QuakeSpasmLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !QuakeSpasmRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The launch request is not assigned to QuakeSpasm.");
        }
        String selectedDir = QuakeSpasmRuntimeSpec.gameDirectory(request.gameId);
        if (selectedDir == null) throw new IOException("QuakeSpasm supports Quake, Scourge of Armagon and Dissolution of Eternity only.");
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private QuakeSpasm profile directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External QuakeSpasm mods are disabled until their Android load-order bridge is verified.");
        }
        File session = request.gameDirectory.getCanonicalFile();
        File incoming = child(session, "game-incoming");
        File id1 = child(incoming, "id1");
        File base0 = requiredPak(id1, "pak0.pak");
        File base1 = new File(id1, "pak1.pak").getCanonicalFile();
        requireInside(id1, base1, "pak1.pak");
        if (base1.exists()) validatePak(base1);
        boolean expansion = !"quake1".equals(request.gameId);
        if (expansion && !base1.isFile()) {
            throw new IOException("The registered Quake base game requires id1/pak1.pak for this mission pack.");
        }
        if (expansion) {
            File baseOverride = request.baseGameDataFile == null ? null : request.baseGameDataFile.getCanonicalFile();
            if (baseOverride == null || !base0.equals(baseOverride)) {
                throw new IOException("The mission pack request must reference the staged id1/pak0.pak base package.");
            }
        }
        File selectedRoot = child(incoming, selectedDir);
        File primary = requiredPak(selectedRoot, "pak0.pak");
        File suppliedPrimary = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        if (suppliedPrimary == null || !primary.equals(suppliedPrimary)) {
            throw new IOException("The primary Quake package path does not match the selected game signature.");
        }
        File user = child(session, "user-data");
        List<String> args = new ArrayList<>();
        Collections.addAll(args, "-basedir", incoming.getAbsolutePath(), "-userdir", user.getAbsolutePath());
        if ("quake1-hipnotic".equals(request.gameId)) args.add("-hipnotic");
        if ("quake1-rogue".equals(request.gameId)) args.add("-rogue");
        return new QuakeSpasmLaunchPlan(request.gameId, incoming, user, primary, base0,
                base1.isFile() ? base1 : null, args);
    }

    private static File requiredPak(File directory, String name) throws IOException {
        File candidate = new File(directory, name).getCanonicalFile();
        requireInside(directory, candidate, name);
        if (!candidate.isFile() || !candidate.canRead() || candidate.length() < 76 || candidate.length() > 0xffffffffL) {
            throw new IOException("Required Quake PAK is missing, unreadable or outside the supported size: " + name);
        }
        validatePak(candidate);
        return candidate;
    }

    /** Validate PACK header, directory bounds, entry paths and every referenced data range. */
    public static void validatePak(File file) throws IOException {
        if (file == null || !file.isFile() || file.length() < 76 || file.length() > 0xffffffffL) {
            throw new IOException("Quake PAK is not a valid regular file or is outside the 32-bit PAK size range.");
        }
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] header = new byte[12]; input.readFully(header);
            if (header[0] != 'P' || header[1] != 'A' || header[2] != 'C' || header[3] != 'K') {
                throw new IOException("Invalid Quake PAK signature: " + file.getName());
            }
            long directoryOffset = littleEndian(header, 4);
            long directoryLength = littleEndian(header, 8);
            if (directoryOffset < 12 || directoryLength < 64 || directoryLength % 64 != 0
                    || directoryOffset > file.length() || directoryLength > file.length() - directoryOffset) {
                throw new IOException("Invalid Quake PAK directory bounds: " + file.getName());
            }
            long count = directoryLength / 64;
            if (count > 100000) throw new IOException("Quake PAK has too many directory entries.");
            byte[] entry = new byte[64];
            java.util.HashSet<String> names = new java.util.HashSet<>();
            input.seek(directoryOffset);
            for (long i = 0; i < count; i++) {
                input.readFully(entry);
                int len = 0; while (len < 56 && entry[len] != 0) len++;
                if (len == 0) throw new IOException("Quake PAK contains an empty entry name.");
                String path = new String(entry, 0, len, StandardCharsets.ISO_8859_1);
                if (!safePakPath(path)) throw new IOException("Unsafe path in Quake PAK: " + path);
                if (!names.add(path.toLowerCase(java.util.Locale.ROOT))) {
                    throw new IOException("Duplicate or case-colliding path in Quake PAK: " + path);
                }
                long dataOffset = littleEndian(entry, 56);
                long dataLength = littleEndian(entry, 60);
                if (dataOffset < 12 || dataOffset > directoryOffset || dataLength > directoryOffset - dataOffset) {
                    throw new IOException("Quake PAK entry points outside its data region: " + path);
                }
            }
        }
    }

    private static boolean safePakPath(String path) {
        if (path == null || path.isEmpty() || path.startsWith("/") || path.startsWith("\\")
                || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0 || path.indexOf('\0') >= 0) return false;
        for (String part : path.split("/", -1)) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) return false;
            for (int i = 0; i < part.length(); i++) if (part.charAt(i) < 0x20 || part.charAt(i) == 0x7f) return false;
        }
        return true;
    }

    private static long littleEndian(byte[] bytes, int offset) {
        return (bytes[offset] & 0xffL) | ((bytes[offset + 1] & 0xffL) << 8)
                | ((bytes[offset + 2] & 0xffL) << 16) | ((bytes[offset + 3] & 0xffL) << 24);
    }

    private static File child(File parent, String name) throws IOException {
        File result = new File(parent, name).getCanonicalFile();
        requireInside(parent, result, name);
        if (!result.exists() && !result.mkdirs() && !result.isDirectory()) throw new IOException("Could not create QuakeSpasm directory: " + name);
        if (!result.isDirectory() || !result.canWrite()) throw new IOException("QuakeSpasm directory is not writable: " + name);
        return result;
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!candidate.getCanonicalPath().startsWith(prefix)) throw new IOException(label + " escapes the private QuakeSpasm directory.");
    }
}
