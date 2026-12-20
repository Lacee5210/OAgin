package com.oagin.app.engine.fteqw;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Validated mapping from OAgin game IDs to the FTE manifest and on-disk game directories. */
public final class FteqwLaunchPlan {
    public final String gameId;
    public final String manifestGame;
    public final String displayName;
    public final String primaryGameDirectory;
    public final List<String> baseGameDirectories;
    public final List<String> dataDirectories;
    public final String primaryPackageRelativePath;
    public final boolean requiresBaseGame;
    /** Explicit allowlist of KEX rerelease support files located at the basedir root. */
    public final List<String> additionalRootFiles;

    private FteqwLaunchPlan(String gameId, String manifestGame, String displayName,
                            String primaryGameDirectory, List<String> baseGameDirectories,
                            String primaryPackageRelativePath, boolean requiresBaseGame,
                            List<String> additionalRootFiles) {
        this.gameId = gameId;
        this.manifestGame = manifestGame;
        this.displayName = displayName;
        this.primaryGameDirectory = primaryGameDirectory;
        this.baseGameDirectories = Collections.unmodifiableList(baseGameDirectories);
        java.util.ArrayList<String> realDirectories = new java.util.ArrayList<>();
        for (String directory : baseGameDirectories) if (!directory.startsWith("*")) realDirectories.add(directory);
        this.dataDirectories = Collections.unmodifiableList(realDirectories);
        this.primaryPackageRelativePath = primaryPackageRelativePath;
        this.requiresBaseGame = requiresBaseGame;
        this.additionalRootFiles = Collections.unmodifiableList(new java.util.ArrayList<>(additionalRootFiles));
    }

    public static FteqwLaunchPlan forGame(String gameId) throws IOException {
        if ("quake1-enhanced".equals(gameId)) return create(gameId, "quake", "Quake Enhanced", "id1",
                Arrays.asList("id1", "qw", "*fte"), "id1/pak0.pak", false,
                Collections.singletonList("QuakeEX.kpf"));
        if ("quake1".equals(gameId)) return create(gameId, "quake", "Quake", "id1",
                Arrays.asList("id1", "qw", "*fte"), "id1/pak0.pak", false);
        if ("quake1-hipnotic".equals(gameId)) return create(gameId, "hipnotic", "Quake: Scourge of Armagon", "hipnotic",
                Arrays.asList("id1", "qw", "hipnotic", "*fte"), "hipnotic/pak0.pak", true);
        if ("quake1-rogue".equals(gameId)) return create(gameId, "rogue", "Quake: Dissolution of Eternity", "rogue",
                Arrays.asList("id1", "qw", "rogue", "*fte"), "rogue/pak0.pak", true);
        if ("quake2".equals(gameId)) return create(gameId, "quake2", "Quake II", "baseq2",
                Arrays.asList("baseq2", "*fteq2"), "baseq2/pak0.pak", false);
        if ("quake2-xatrix".equals(gameId)) return create(gameId, "quake2", "Quake II: The Reckoning", "xatrix",
                Arrays.asList("baseq2", "xatrix", "*fteq2"), "xatrix/pak0.pak", true);
        if ("quake2-rogue".equals(gameId)) return create(gameId, "quake2", "Quake II: Ground Zero", "rogue",
                Arrays.asList("baseq2", "rogue", "*fteq2"), "rogue/pak0.pak", true);
        if ("quake3".equals(gameId)) return create(gameId, "quake3", "Quake III Arena", "baseq3",
                Arrays.asList("baseq3", "*fteq3"), "baseq3/pak0.pk3", false);
        if ("hexen2".equals(gameId)) return create(gameId, "hexen2", "Hexen II", "data1",
                Arrays.asList("data1", "*fteh2"), "data1/pak0.pak", false);
        throw new IOException("FTEQW does not support the selected game ID: " + safe(gameId));
    }

    private static FteqwLaunchPlan create(String gameId, String manifestGame, String displayName,
                                           String primaryDirectory, List<String> baseDirectories,
                                           String packagePath, boolean requiresBaseGame) throws IOException {
        return create(gameId, manifestGame, displayName, primaryDirectory, baseDirectories,
                packagePath, requiresBaseGame, Collections.emptyList());
    }

    private static FteqwLaunchPlan create(String gameId, String manifestGame, String displayName,
                                           String primaryDirectory, List<String> baseDirectories,
                                           String packagePath, boolean requiresBaseGame,
                                           List<String> additionalRootFiles) throws IOException {
        for (String file : additionalRootFiles) {
            if (file == null || file.isEmpty() || file.contains("/") || file.contains("\\")
                    || ".".equals(file) || "..".equals(file) || file.indexOf(':') >= 0) {
                throw new IOException("Unsafe FTEQW basedir support-file mapping.");
            }
        }
        for (String directory : baseDirectories) {
            if (!isSafeGameDirectory(directory)) throw new IOException("Unsafe FTEQW game directory mapping.");
        }
        return new FteqwLaunchPlan(gameId, manifestGame, displayName, primaryDirectory,
                baseDirectories, packagePath, requiresBaseGame, additionalRootFiles);
    }

    public static FteqwLaunchPlan validateRequest(EngineLaunchRequest request) throws IOException {
        if (request == null || !FteqwRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The launch request is not assigned to FTEQW.");
        }
        FteqwLaunchPlan plan = forGame(request.gameId);
        if (request.gameDirectory == null || request.enabledMods == null) {
            throw new IOException("The FTEQW request is missing its private session or mod list.");
        }
        File sessionRoot = request.gameDirectory.getCanonicalFile();
        File incomingRoot = new File(sessionRoot, "game-incoming").getCanonicalFile();
        if (!isInside(incomingRoot, sessionRoot)) {
            throw new IOException("The FTEQW incoming data root escapes its private session.");
        }
        File primary = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        if (primary == null || !primary.isFile()
                || !primary.getPath().startsWith(incomingRoot.getPath() + File.separator)) {
            throw new IOException("The selected FTEQW primary package is missing or outside the staged game-data directory.");
        }
        File expected = new File(incomingRoot, plan.primaryPackageRelativePath).getCanonicalFile();
        if (!expected.equals(primary)) {
            throw new IOException("The selected primary package path does not match the detected game signature.");
        }
        validatePackage(primary);

        for (String rootFileName : plan.additionalRootFiles) {
            File rootFile = new File(incomingRoot, rootFileName).getCanonicalFile();
            if (!isInside(rootFile, incomingRoot) || !rootFile.isFile() || rootFile.length() <= 0) {
                throw new IOException("Quake Enhanced requires the rerelease basedir support file: " + rootFileName);
            }
            if (rootFileName.toLowerCase(Locale.ROOT).endsWith(".kpf")) validatePk3(rootFile);
        }

        if (plan.requiresBaseGame) {
            String baseDirectory = plan.baseGameDirectories.get(0);
            File expectedBase = new File(incomingRoot, baseDirectory + "/pak0.pak").getCanonicalFile();
            File basePackage = request.baseGameDataFile == null ? null : request.baseGameDataFile.getCanonicalFile();
            if (basePackage == null || !expectedBase.equals(basePackage) || !basePackage.isFile()
                    || !basePackage.getPath().startsWith(incomingRoot.getPath() + File.separator)) {
                throw new IOException("This mission pack requires the original base game data: " + baseDirectory + "/pak0.pak.");
            }
            validatePackage(basePackage);
        }
        File modRoot = new File(sessionRoot, "mods").getCanonicalFile();
        if (!request.enabledMods.isEmpty() && !isInside(modRoot, sessionRoot)) {
            throw new IOException("The FTEQW mod staging directory escapes its private session.");
        }
        for (File mod : request.enabledMods) {
            File canonicalMod = mod == null ? null : mod.getCanonicalFile();
            if (canonicalMod == null || !canonicalMod.isFile() || !isInside(canonicalMod, modRoot)) {
                throw new IOException("An enabled FTEQW mod is missing or outside OAgin's private staging directory.");
            }
            validatePackage(canonicalMod);
        }
        return plan;
    }

    public String toManifest() {
        StringBuilder out = new StringBuilder(256);
        out.append("FTEManifestVer 1\n");
        out.append("game ").append(manifestGame).append('\n');
        out.append("name \"").append(displayName.replace("\\", "").replace("\"", "")).append("\"\n");
        for (String directory : baseGameDirectories) out.append("basegame ").append(directory).append('\n');
        out.append("disablehomedir 1\n");
        out.append("-set vid_fullscreen 1\n");
        // FTE executes +set after loading the game config, so saved 90-degree values cannot win.
        out.append("+set gl_screenangle 0\n");
        out.append("+set sys_orientation landscape\n");
        return out.toString();
    }

    public static void validatePackage(File file) throws IOException {
        String name = file.getName().toLowerCase(Locale.ROOT);
        if (name.endsWith(".pak")) validatePak(file);
        else if (name.endsWith(".pk3")) validatePk3(file);
        else throw new IOException("FTEQW only accepts PAK and PK3 package archives: " + safe(name));
    }

    private static void validatePak(File file) throws IOException {
        if (file.length() < 12) throw new IOException("Invalid PAK file: header is too short.");
        try (java.io.RandomAccessFile input = new java.io.RandomAccessFile(file, "r")) {
            byte[] header = new byte[12];
            input.readFully(header);
            if (header[0] != 'P' || header[1] != 'A' || header[2] != 'C' || header[3] != 'K') {
                throw new IOException("Invalid PAK file signature: " + file.getName());
            }
            long directoryOffset = littleEndianUnsignedInt(header, 4);
            long directoryLength = littleEndianUnsignedInt(header, 8);
            if (directoryOffset < 12 || directoryLength <= 0 || directoryLength % 64 != 0
                    || directoryOffset > file.length() || directoryLength > file.length() - directoryOffset) {
                throw new IOException("Invalid PAK directory bounds: " + file.getName());
            }
            long entries = directoryLength / 64;
            if (entries > 100000) throw new IOException("PAK contains too many directory entries: " + file.getName());
            input.seek(directoryOffset);
            byte[] entry = new byte[64];
            for (long index = 0; index < entries; index++) {
                input.readFully(entry);
                int nameLength = 0;
                while (nameLength < 56 && entry[nameLength] != 0) nameLength++;
                if (nameLength == 0) throw new IOException("PAK contains an empty file path: " + file.getName());
                String entryPath = new String(entry, 0, nameLength, java.nio.charset.StandardCharsets.ISO_8859_1);
                if (!isSafePakEntryPath(entryPath)) {
                    throw new IOException("PAK contains an unsafe file path: " + file.getName());
                }
                long dataOffset = littleEndianUnsignedInt(entry, 56);
                long dataLength = littleEndianUnsignedInt(entry, 60);
                if (dataOffset > directoryOffset
                        || (dataLength > 0 && (dataOffset < 12 || dataLength > directoryOffset - dataOffset))) {
                    throw new IOException("PAK contains an out-of-bounds file entry: " + file.getName());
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

    private static long littleEndianUnsignedInt(byte[] bytes, int offset) {
        return (bytes[offset] & 0xffL) | ((bytes[offset + 1] & 0xffL) << 8)
                | ((bytes[offset + 2] & 0xffL) << 16) | ((bytes[offset + 3] & 0xffL) << 24);
    }

    private static void validatePk3(File file) throws IOException {
        try (ZipFile zip = new ZipFile(file)) {
            java.util.Enumeration<? extends ZipEntry> entries = zip.entries();
            if (!entries.hasMoreElements()) throw new IOException("PK3 archive is empty: " + file.getName());
            int examined = 0;
            while (entries.hasMoreElements() && examined++ < 100000) {
                ZipEntry entry = entries.nextElement();
                String path = entry.getName().replace('\\', '/');
                String[] components = path.split("/", -1);
                boolean traversal = false;
                for (String component : components) if ("..".equals(component)) traversal = true;
                if (path.isEmpty() || path.startsWith("/") || path.matches("(?i)^[a-z]:.*")
                        || path.indexOf('\0') >= 0 || traversal || path.startsWith("//")) {
                    throw new IOException("PK3 contains an unsafe entry path: " + file.getName());
                }
            }
            if (entries.hasMoreElements()) throw new IOException("PK3 contains too many entries: " + file.getName());
        } catch (java.util.zip.ZipException e) {
            throw new IOException("Invalid PK3 ZIP archive: " + file.getName(), e);
        }
    }

    private static boolean isInside(File candidate, File root) throws IOException {
        String rootPath = root.getCanonicalPath();
        String candidatePath = candidate.getCanonicalPath();
        return candidatePath.startsWith(rootPath + File.separator);
    }

    private static boolean isSafeGameDirectory(String value) {
        return value != null && value.matches("\\*?[A-Za-z0-9_-]{1,32}");
    }

    private static String safe(String value) {
        if (value == null) return "unknown";
        return value.replace('\n', ' ').replace('\r', ' ');
    }
}
