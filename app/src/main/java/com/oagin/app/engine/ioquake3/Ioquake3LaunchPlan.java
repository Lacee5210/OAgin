package com.oagin.app.engine.ioquake3;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Validates Quake III PK3 archives and constructs a private, path-confined launch plan. */
public final class Ioquake3LaunchPlan {
    private static final int MAX_PK3_ENTRIES = 200000;
    private static final long MAX_PK3_EXPANDED_BYTES = 2L * 1024L * 1024L * 1024L;
    private static final long MAX_PK3_ENTRY_BYTES = 1024L * 1024L * 1024L;

    public final String gameId;
    public final File sessionRoot;
    public final File dataDirectory;
    public final File userDirectory;
    public final File primaryPk3;
    public final File baseGamePk3;
    public final List<String> arguments;

    private Ioquake3LaunchPlan(String gameId, File sessionRoot, File dataDirectory, File userDirectory,
                               File primaryPk3, File baseGamePk3, List<String> arguments) {
        this.gameId = gameId;
        this.sessionRoot = sessionRoot;
        this.dataDirectory = dataDirectory;
        this.userDirectory = userDirectory;
        this.primaryPk3 = primaryPk3;
        this.baseGamePk3 = baseGamePk3;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static Ioquake3LaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !Ioquake3RuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The launch request is not assigned to ioquake3.");
        }
        if (!Ioquake3RuntimeSpec.SUPPORTED_GAMES.contains(request.gameId)) {
            throw new IOException("ioquake3 supports Quake III Arena, Team Arena and OpenArena only.");
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private ioquake3 game-data staging directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External ioquake3 profile mods are disabled until their engine search-path and load-order behavior is verified.");
        }

        File data = request.gameDirectory.getCanonicalFile();
        File session = data.getParentFile();
        if (session == null || !"game-incoming".equals(data.getName())) {
            throw new IOException("ioquake3 game data must be staged under the private game-incoming directory.");
        }
        session = session.getCanonicalFile();
        ensureInside(session, data, "ioquake3 data directory");

        String selectedDir = Ioquake3RuntimeSpec.selectedPackageDirectory(request.gameId);
        File selectedRoot = requireChildDirectory(data, selectedDir);
        File primary = requireExpectedPk3(selectedRoot, "pak0.pk3");
        File suppliedPrimary = canonicalChild(session, request.primaryDataFile, "selected primary PK3");
        if (!primary.equals(suppliedPrimary)) {
            throw new IOException("The selected ioquake3 primary package does not match the detected game profile.");
        }

        File baseGame = null;
        if (Ioquake3RuntimeSpec.requiresMissionPack(request.gameId)) {
            File baseRoot = requireChildDirectory(data, "baseq3");
            baseGame = requireExpectedPk3(baseRoot, "pak0.pk3");
            File suppliedBase = canonicalChild(session, request.baseGameDataFile, "Quake III base-game PK3");
            if (!baseGame.equals(suppliedBase)) {
                throw new IOException("Team Arena must reference the staged baseq3/pak0.pk3 base-game package.");
            }
        } else if (request.baseGameDataFile != null) {
            throw new IOException("A base-game override is only valid for the Team Arena profile.");
        }

        // Validate all staged PK3 archives in the game directories; reject unknown data folders.
        Set<String> allowedDirs = new HashSet<>();
        if ("openarena".equals(request.gameId)) allowedDirs.add("baseoa");
        else {
            allowedDirs.add("baseq3");
            if (Ioquake3RuntimeSpec.requiresMissionPack(request.gameId)) allowedDirs.add("missionpack");
        }
        Set<String> vmFiles = new HashSet<>();
        for (String directory : allowedDirs) {
            File folder = requireChildDirectory(data, directory);
            File[] archives = folder.listFiles((dir, name) -> name.toLowerCase(Locale.ROOT).endsWith(".pk3"));
            if (archives == null) throw new IOException("Could not enumerate staged PK3 archives in " + directory + ".");
            if (archives.length > 128) throw new IOException("Too many PK3 archives in " + directory + ".");
            Set<String> fileNames = new HashSet<>();
            for (File archive : archives) {
                String lowerName = archive.getName().toLowerCase(Locale.ROOT);
                if (!fileNames.add(lowerName)) throw new IOException("Duplicate or case-colliding PK3 filename in " + directory + ".");
                File canonical = archive.getCanonicalFile();
                ensureInside(folder, canonical, archive.getName());
                if (!canonical.isFile() || !canonical.canRead()) throw new IOException("A staged PK3 is not a readable regular file: " + archive.getName());
                for (String vm : validatePk3(canonical)) vmFiles.add(directory.toLowerCase(Locale.ROOT) + "/" + vm);
            }
        }

        String vmPrefix = Ioquake3RuntimeSpec.gameDirectory(request.gameId) + "/vm/";
        requireVm(vmFiles, vmPrefix + "cgame.qvm");
        requireVm(vmFiles, vmPrefix + "ui.qvm");
        requireVm(vmFiles, vmPrefix + "qagame.qvm");
        if (Ioquake3RuntimeSpec.requiresMissionPack(request.gameId)) {
            // Team Arena ships an additional server-side VM with its missionpack data.
            requireVm(vmFiles, "missionpack/vm/qagame.qvm");
        }

        File user = requireChildDirectory(session, "user-data");
        requireChildDirectory(user, Ioquake3RuntimeSpec.gameDirectory(request.gameId));
        if (Ioquake3RuntimeSpec.requiresMissionPack(request.gameId)) requireChildDirectory(user, "missionpack");

        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "com_hunkMegs", "256",
                "+set", "com_zoneMegs", "64",
                "+set", "com_soundMegs", "32",
                "+set", "logfile", "2",
                "+set", "fs_basepath", data.getAbsolutePath(),
                "+set", "fs_homepath", user.getAbsolutePath(),
                "+set", "r_preferOpenGLES", "1",
                "+set", "r_fullscreen", "1");
        if ("openarena".equals(request.gameId)) {
            // OpenArena is a standalone ioquake3 base game, not a Quake III mod.
            // com_basegame selects baseoa before ioquake3 tests for original baseq3 assets.
            Collections.addAll(args,
                    "+set", "com_basegame", "baseoa",
                    "+set", "fs_basegame", "baseoa",
                    "+set", "com_protocol", "71",
                    "+set", "com_legacyProtocol", "71",
                    // The mobile port uses first-person view by default; pin it for a predictable touch HUD.
                    "+set", "cg_thirdPerson", "0");
        } else {
            Collections.addAll(args,
                    "+set", "com_basegame", "baseq3",
                    "+set", "fs_basegame", "baseq3");
        }
        if (Ioquake3RuntimeSpec.requiresMissionPack(request.gameId)) {
            Collections.addAll(args, "+set", "fs_game", "missionpack");
        }
        return new Ioquake3LaunchPlan(request.gameId, session, data, user, primary, baseGame, args);
    }

    /** Returns safe lower-case archive paths after validating the ZIP central directory. */
    public static Set<String> validatePk3(File file) throws IOException {
        if (file == null || !file.isFile() || !file.canRead() || file.length() < 22) {
            throw new IOException("PK3 archive is missing, unreadable or truncated.");
        }
        Set<String> names = new HashSet<>();
        Set<String> qvm = new HashSet<>();
        long totalExpanded = 0;
        int count = 0;
        try (ZipFile zip = new ZipFile(file)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                if (++count > MAX_PK3_ENTRIES) throw new IOException("PK3 contains too many entries: " + file.getName());
                String raw = entry.getName();
                boolean directory = entry.isDirectory();
                String path = directory && raw.endsWith("/") ? raw.substring(0, raw.length() - 1) : raw;
                if (!safeEntryPath(path)) throw new IOException("Unsafe path in PK3: " + raw);
                String lower = path.toLowerCase(Locale.ROOT);
                if (!names.add(lower)) throw new IOException("Duplicate or case-colliding PK3 entry: " + raw);
                long size = entry.getSize();
                if (size < 0 || size > MAX_PK3_ENTRY_BYTES) throw new IOException("Invalid or oversized PK3 entry: " + raw);
                if (!directory) {
                    totalExpanded += size;
                    if (totalExpanded > MAX_PK3_EXPANDED_BYTES) throw new IOException("PK3 expanded size exceeds the safety limit.");
                    if (lower.startsWith("vm/") && lower.endsWith(".qvm")) qvm.add(lower);
                }
            }
        } catch (java.util.zip.ZipException e) {
            throw new IOException("PK3 is not a valid ZIP archive: " + file.getName(), e);
        }
        return qvm;
    }

    private static boolean safeEntryPath(String path) {
        if (path == null || path.isEmpty() || path.startsWith("/") || path.startsWith("\\")
                || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0 || path.indexOf('\0') >= 0) return false;
        for (String part : path.split("/", -1)) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) return false;
            for (int i = 0; i < part.length(); i++) if (part.charAt(i) < 0x20 || part.charAt(i) == 0x7f) return false;
        }
        return true;
    }

    private static void requireVm(Set<String> all, String name) throws IOException {
        if (!all.contains(name.toLowerCase(Locale.ROOT))) throw new IOException("Required Quake III VM is missing from the staged PK3 archives: " + name);
    }

    private static File requireExpectedPk3(File folder, String name) throws IOException {
        File file = new File(folder, name).getCanonicalFile();
        ensureInside(folder, file, name);
        if (!file.isFile() || !file.canRead()) throw new IOException("Required ioquake3 package is missing: " + folder.getName() + "/" + name);
        validatePk3(file);
        return file;
    }

    private static File canonicalChild(File root, File candidate, String label) throws IOException {
        if (candidate == null) throw new IOException(label + " was not supplied.");
        File canonical = candidate.getCanonicalFile();
        ensureInside(root, canonical, label);
        if (!canonical.isFile() || !canonical.canRead()) throw new IOException(label + " is missing or unreadable.");
        return canonical;
    }

    private static File requireChildDirectory(File parent, String name) throws IOException {
        File canonicalParent = parent.getCanonicalFile();
        File child = new File(canonicalParent, name).getCanonicalFile();
        ensureInside(canonicalParent, child, name);
        if (!child.exists() && !child.mkdirs() && !child.isDirectory()) throw new IOException("Could not create private ioquake3 directory: " + name);
        if (!child.isDirectory() || !child.canWrite()) throw new IOException("ioquake3 directory is not writable: " + name);
        return child;
    }

    private static void ensureInside(File root, File candidate, String label) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!candidate.getCanonicalPath().startsWith(prefix)) throw new IOException(label + " escapes the private ioquake3 directory.");
    }
}
