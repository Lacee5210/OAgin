package com.oagin.app.engine.uhexen2;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Validated Hexen II / Portal of Praevus launch contract and Quake PAK parser. */
public final class UHexen2LaunchPlan {
    public final String gameId;
    public final File sessionRoot;
    public final File dataDirectory;
    public final File userDirectory;
    public final File pak0;
    public final File pak1;
    public final File portalsPak3;
    public final List<String> arguments;

    private UHexen2LaunchPlan(String gameId, File sessionRoot, File dataDirectory, File userDirectory,
                              File pak0, File pak1, File portalsPak3, List<String> arguments) {
        this.gameId = gameId;
        this.sessionRoot = sessionRoot;
        this.dataDirectory = dataDirectory;
        this.userDirectory = userDirectory;
        this.pak0 = pak0;
        this.pak1 = pak1;
        this.portalsPak3 = portalsPak3;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static UHexen2LaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null) throw new IOException("No uHexen2 launch request was supplied.");
        if (!UHexen2RuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The selected profile is not assigned to uHexen2.");
        }
        if (!UHexen2RuntimeSpec.SUPPORTED_GAMES.contains(request.gameId)) {
            throw new IOException("uHexen2 does not support game ID: " + request.gameId);
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private uHexen2 staging directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("Archive-based profile mods are not supported by this uHexen2 port. Import a complete game/mod directory instead.");
        }

        File root = request.gameDirectory.getCanonicalFile();
        File pak0 = requireExpectedFile(root, new File(root, "game-incoming/data1/pak0.pak"), "Hexen II data1/pak0.pak");
        File pak1 = requireExpectedFile(root, new File(root, "game-incoming/data1/pak1.pak"), "Hexen II data1/pak1.pak");
        validatePak(pak0);
        validatePak(pak1);

        File portalsPak3 = null;
        if (UHexen2RuntimeSpec.GAME_PORTALS.equals(request.gameId)) {
            portalsPak3 = requireExpectedFile(root, new File(root, "game-incoming/portals/pak3.pak"), "Portal of Praevus portals/pak3.pak");
            validatePak(portalsPak3);
            File suppliedBase = requireChildFile(root, request.baseGameDataFile, "Portal of Praevus base-game package");
            if (!suppliedBase.equals(pak0)) {
                throw new IOException("Portal of Praevus base package must be data1/pak0.pak.");
            }
            File suppliedPrimary = requireChildFile(root, request.primaryDataFile, "Portal of Praevus mission-pack package");
            if (!suppliedPrimary.equals(portalsPak3)) {
                throw new IOException("Portal of Praevus primary package must be portals/pak3.pak.");
            }
        } else {
            File suppliedPrimary = requireChildFile(root, request.primaryDataFile, "Hexen II primary package");
            if (!suppliedPrimary.equals(pak0)) {
                throw new IOException("Hexen II primary package must be data1/pak0.pak.");
            }
            if (request.baseGameDataFile != null) {
                throw new IOException("A base-game override is not valid for the standalone Hexen II profile.");
            }
        }

        File dataDirectory = requireChildDirectory(root, "uhexen2-data");
        File userDirectory = requireChildDirectory(root, "uhexen2-user");
        List<String> args = new ArrayList<>();
        args.add("-basedir"); args.add(dataDirectory.getAbsolutePath());
        args.add("-userdir"); args.add(userDirectory.getAbsolutePath());
        args.add("-sndsdl");
        args.add("-nocdaudio");
        args.add("-f");
        if (portalsPak3 != null) args.add("-portals");
        return new UHexen2LaunchPlan(request.gameId, root, dataDirectory, userDirectory, pak0, pak1, portalsPak3, args);
    }

    private static File requireExpectedFile(File root, File file, String label) throws IOException {
        File candidate = file.getCanonicalFile();
        requireInside(root, candidate, label);
        if (!candidate.isFile() || !candidate.canRead() || candidate.length() < 12) {
            throw new IOException(label + " is missing, unreadable or truncated.");
        }
        return candidate;
    }

    private static File requireChildFile(File root, File supplied, String label) throws IOException {
        if (supplied == null) throw new IOException(label + " was not supplied.");
        File candidate = supplied.getCanonicalFile();
        requireInside(root, candidate, label);
        if (!candidate.isFile() || !candidate.canRead() || candidate.length() < 12) {
            throw new IOException(label + " is missing or unreadable.");
        }
        return candidate;
    }

    private static File requireChildDirectory(File parent, String name) throws IOException {
        File child = new File(parent, name).getCanonicalFile();
        requireInside(parent, child, "uHexen2 private directory");
        if (!child.exists() && !child.mkdirs() && !child.isDirectory()) {
            throw new IOException("Could not create uHexen2 private directory: " + name);
        }
        if (!child.isDirectory() || !child.canWrite()) throw new IOException("uHexen2 path is not a writable directory: " + name);
        return child;
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!candidate.getCanonicalPath().startsWith(prefix)) {
            throw new IOException(label + " escapes the private OAgin staging directory.");
        }
    }

    /** Validates the Quake PACK header, directory table and every file extent before the engine opens it. */
    static void validatePak(File file) throws IOException {
        if (file == null || !file.isFile() || file.length() < 12 || file.length() > 0xffffffffL) {
            throw new IOException("Hexen II PAK file size is invalid.");
        }
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] header = new byte[12];
            input.readFully(header);
            if (header[0] != 'P' || header[1] != 'A' || header[2] != 'C' || header[3] != 'K') {
                throw new IOException("Hexen II package does not have a PACK header: " + file.getName());
            }
            long directoryOffset = littleEndianU32(header, 4);
            long directoryLength = littleEndianU32(header, 8);
            if (directoryLength == 0 || directoryLength % 64 != 0 || directoryLength / 64 > 65536
                    || directoryOffset < 12 || directoryOffset > file.length()
                    || directoryLength > file.length() - directoryOffset) {
                throw new IOException("Hexen II PAK directory bounds are invalid: " + file.getName());
            }
            long count = directoryLength / 64;
            byte[] entry = new byte[64];
            for (long i = 0; i < count; i++) {
                input.seek(directoryOffset + i * 64);
                input.readFully(entry);
                int nameLength = 0;
                while (nameLength < 56 && entry[nameLength] != 0) nameLength++;
                if (nameLength == 0) throw new IOException("Hexen II PAK contains an empty directory entry.");
                String name = new String(entry, 0, nameLength, java.nio.charset.StandardCharsets.ISO_8859_1);
                if (name.startsWith("/") || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0
                        || name.contains("../") || name.equals("..") || name.contains("/..")) {
                    throw new IOException("Unsafe path in Hexen II PAK directory: " + name);
                }
                long offset = littleEndianU32(entry, 56);
                long length = littleEndianU32(entry, 60);
                if (offset < 12 || offset > directoryOffset || length > directoryOffset - offset) {
                    throw new IOException("Hexen II PAK entry is outside its data region: " + name);
                }
            }
        }
    }

    private static long littleEndianU32(byte[] bytes, int offset) {
        return (bytes[offset] & 0xffL) | ((bytes[offset + 1] & 0xffL) << 8)
                | ((bytes[offset + 2] & 0xffL) << 16) | ((bytes[offset + 3] & 0xffL) << 24);
    }
}
