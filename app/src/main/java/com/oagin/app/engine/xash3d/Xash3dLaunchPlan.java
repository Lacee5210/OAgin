package com.oagin.app.engine.xash3d;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.RandomAccessFile;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Safe launch request for the upstream XashActivity Android entry point. */
public final class Xash3dLaunchPlan {
    public final File gameRoot;
    public final File selectedGameDirectory;
    /** Selected game/mod directory, for example valve or bshift. */
    public final String gameDirectoryName;
    /** Upstream Xash Android launcher expects the base game directory in its gamedir extra. */
    public final String baseGameDirectoryName;
    public final List<String> arguments;

    private Xash3dLaunchPlan(File gameRoot, File selectedGameDirectory, String gameDirectoryName,
                             String baseGameDirectoryName, List<String> arguments) {
        this.gameRoot = gameRoot;
        this.selectedGameDirectory = selectedGameDirectory;
        this.gameDirectoryName = gameDirectoryName;
        this.baseGameDirectoryName = baseGameDirectoryName;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public String toArgumentString() {
        StringBuilder result = new StringBuilder();
        for (String argument : arguments) {
            if (result.length() > 0) result.append(' ');
            result.append(argument);
        }
        return result.toString();
    }

    public static Xash3dLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null) throw new IOException("No Xash3D launch request was provided.");
        if (!Xash3dRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The selected request is not for Xash3D.");
        }
        if (!Xash3dRuntimeSpec.SUPPORTED_GAMES.contains(request.gameId)) {
            throw new IOException("Xash3D does not declare support for game ID: " + request.gameId);
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private Xash3D game-data directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("Xash3D GoldSrc mods require a complete game/mod directory and native game library; archive-only OAgin profiles are not supported yet.");
        }

        if (Xash3dRuntimeSpec.requiresExternalGameLibraries(request.gameId)) {
            throw new IOException("Opposing Force requires separately built ARM64 game libraries from the upstream hlsdk-mega-build flow; OAgin does not import or verify those libraries yet.");
        }

        File root = request.gameDirectory.getCanonicalFile();
        String gameDirName = Xash3dRuntimeSpec.gameDirectoryName(request.gameId);
        File selectedDir = childDirectory(root, gameDirName);
        // pak0.pak is the catalogued identity package. pak1.pak is optional in
        // legitimate GoldSrc distributions, but if present it must also be valid.
        requirePak(selectedDir, "pak0.pak", true);
        requirePak(selectedDir, "pak1.pak", false);

        if (Xash3dRuntimeSpec.requiresBaseHalfLife(request.gameId)) {
            File base = childDirectory(root, "valve");
            requirePak(base, "pak0.pak", true);
            requirePak(base, "pak1.pak", false);
        }

        if (request.primaryDataFile != null) {
            File primary = request.primaryDataFile.getCanonicalFile();
            String rootPrefix = root.getCanonicalPath() + File.separator;
            if (!primary.getPath().startsWith(rootPrefix) || !primary.isFile()) {
                throw new IOException("The detected primary package is outside the private Xash3D game-data directory.");
            }
            if (!primary.equals(new File(selectedDir, "pak0.pak").getCanonicalFile())) {
                throw new IOException("The selected primary package does not match the detected game's pak0.pak.");
            }
            if (!"pak0.pak".equalsIgnoreCase(primary.getName())) {
                throw new IOException("The selected Xash3D primary package must be pak0.pak.");
            }
        }

        List<String> args = new ArrayList<>();
        if (!Xash3dRuntimeSpec.BASE_GAME_DIRECTORY.equals(gameDirName)) {
            args.add("-game");
            args.add(gameDirName);
        }
        args.add("-console");
        args.add("-log");
        return new Xash3dLaunchPlan(root, selectedDir, gameDirName,
                Xash3dRuntimeSpec.BASE_GAME_DIRECTORY, args);
    }

    private static File childDirectory(File root, String name) throws IOException {
        if (name == null || !name.matches("[A-Za-z0-9_-]{1,32}")) {
            throw new IOException("Unsupported Xash3D game directory.");
        }
        File child = new File(root, name).getCanonicalFile();
        String prefix = root.getCanonicalPath() + File.separator;
        if (!child.getPath().startsWith(prefix) || !child.isDirectory()) {
            throw new IOException("Required game directory is missing or escapes the private staging directory: " + name);
        }
        return child;
    }

    private static long littleEndianUnsignedInt(byte[] bytes, int offset) {
        return (bytes[offset] & 0xffL) | ((bytes[offset + 1] & 0xffL) << 8)
                | ((bytes[offset + 2] & 0xffL) << 16) | ((bytes[offset + 3] & 0xffL) << 24);
    }

    private static void requirePak(File gameDir, String name, boolean required) throws IOException {
        File candidate = new File(gameDir, name);
        if (!candidate.exists() && !required) return;
        File pak = candidate.getCanonicalFile();
        String prefix = gameDir.getCanonicalPath() + File.separator;
        if (!pak.getPath().startsWith(prefix) || !pak.isFile() || pak.length() < 76) {
            throw new IOException("Required or malformed GoldSrc package: " + gameDir.getName() + "/" + name);
        }
        try (RandomAccessFile input = new RandomAccessFile(pak, "r")) {
            byte[] header = new byte[12];
            input.readFully(header);
            if (header[0] != 'P' || header[1] != 'A' || header[2] != 'C' || header[3] != 'K') {
                throw new IOException("Invalid GoldSrc PAK header: " + gameDir.getName() + "/" + name);
            }
            long directoryOffset = littleEndianUnsignedInt(header, 4);
            long directoryLength = littleEndianUnsignedInt(header, 8);
            if (directoryOffset < 12 || directoryLength < 64 || directoryLength % 64 != 0
                    || directoryOffset > pak.length() || directoryLength > pak.length() - directoryOffset) {
                throw new IOException("GoldSrc PAK directory bounds are invalid: " + gameDir.getName() + "/" + name);
            }
            long entries = directoryLength / 64;
            if (entries > 100000) {
                throw new IOException("GoldSrc PAK contains too many entries: " + gameDir.getName() + "/" + name);
            }
            input.seek(directoryOffset);
            byte[] entry = new byte[64];
            for (long index = 0; index < entries; index++) {
                input.readFully(entry);
                int nameLength = 0;
                while (nameLength < 56 && entry[nameLength] != 0) nameLength++;
                if (nameLength == 0) throw new IOException("GoldSrc PAK contains an empty file path.");
                String entryPath = new String(entry, 0, nameLength, java.nio.charset.StandardCharsets.ISO_8859_1);
                if (!isSafePakEntryPath(entryPath)) {
                    throw new IOException("GoldSrc PAK contains an unsafe file path: " + gameDir.getName() + "/" + name);
                }
                long dataOffset = littleEndianUnsignedInt(entry, 56);
                long dataLength = littleEndianUnsignedInt(entry, 60);
                if (dataOffset > directoryOffset
                        || (dataLength > 0 && (dataOffset < 12 || dataLength > directoryOffset - dataOffset))) {
                    throw new IOException("GoldSrc PAK contains an out-of-bounds file entry: " + gameDir.getName() + "/" + name);
                }
            }
        }
    }

    private static boolean isSafePakEntryPath(String path) {
        if (path == null || path.isEmpty() || path.startsWith("/") || path.indexOf('\\') >= 0
                || path.indexOf(':') >= 0 || path.indexOf('\0') >= 0) return false;
        String[] components = path.split("/", -1);
        for (String component : components) {
            if (component.isEmpty() || ".".equals(component) || "..".equals(component)) return false;
            for (int i = 0; i < component.length(); i++) {
                char c = component.charAt(i);
                if (c < 0x20 || c == 0x7f) return false;
            }
        }
        return true;
    }
}
