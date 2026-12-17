package com.oagin.app.storage;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/**
 * Creates the user-visible OAgin directory tree in Android's shared-storage root.
 * The method is deliberately idempotent and never replaces an existing user file.
 */
public final class OAginStorageLayout {
    public static final String ROOT_NAME = "OAgin";
    public static final String GAMES_NAME = "Games";
    public static final String LOGS_NAME = "Logs";
    public static final String LOG_FILE_NAME = "oagin.log";
    public static final String OUTLAST_DIRECTORY_NAME = "Outlast";
    public static final String README_FILE_NAME = "README.txt";

    private static final List<String> GAME_DIRECTORIES = Collections.unmodifiableList(Arrays.asList(
            "DOOM", "DOOM II", "Freedoom",
            "Final Doom/TNT - Evilution", "Final Doom/Plutonia",
            "Heretic", "Hexen", "Hexen II/data1", "Hexen II/portals",
            "Half-Life/valve", "Half-Life/gearbox", "Half-Life/bshift",
            "Serious Sam - The Second Encounter", "Strife", "Chex Quest", "Hacx",
            "Quake/id1", "Quake/hipnotic", "Quake/rogue",
            "Quake II/baseq2", "Quake II/xatrix", "Quake II/rogue",
            "Quake III Arena/baseq3", "Quake III Arena/missionpack",
            "DOOM 3/base", "DOOM 3/d3xp", "Quake 4/q4base",
            "Jedi Knight II/GameData/base", "Jedi Academy/GameData/base",
            "OpenArena/baseoa",
            "Outlast/Engine", "Outlast/OLGame", "Outlast/Binaries/Linux",
            "Outlast/OLGame/CookedLinuxDLC"
    ));

    private static final String README_CONTENT =
            "OAgin shared game library\n" +
            "========================\n\n" +
            "Copy game data that you are legally entitled to use into the matching folder below.\n" +
            "OAgin scans the Games folder automatically when shared-storage access is enabled.\n" +
            "The application does not include commercial game assets.\n\n" +
            "Suggested layout:\n" +
            "  Games/DOOM/                         doom.wad\n" +
            "  Games/DOOM II/                      doom2.wad\n" +
            "  Games/Freedoom/                     freedoom1.wad / freedoom2.wad\n" +
            "  Games/Final Doom/TNT - Evilution/   tnt.wad\n" +
            "  Games/Final Doom/Plutonia/          plutonia.wad\n" +
            "  Games/Heretic/                      heretic.wad\n" +
            "  Games/Hexen/                        hexen.wad\n" +
            "  Games/Hexen II/data1/               pak0.pak / pak1.pak\n" +
            "  Games/Hexen II/portals/             pak3.pak\n" +
            "  Games/Half-Life/valve/              valve game data\n" +
            "  Games/Half-Life/gearbox/            Opposing Force data\n" +
            "  Games/Half-Life/bshift/             Blue Shift data\n" +
            "  Games/Serious Sam - The Second Encounter/  all eight GRO files\n" +
            "  Games/Strife/                       strife1.wad or strife.wad\n" +
            "  Games/Chex Quest/                   chex.wad / chexquest.wad / chex3.wad\n" +
            "  Games/Hacx/                         hacx.wad\n" +
            "  Games/Quake/id1/                    Quake id1 data\n" +
            "  Games/Quake/hipnotic/               Scourge of Armagon data\n" +
            "  Games/Quake/rogue/                  Dissolution of Eternity data\n" +
            "  Games/Quake II/baseq2/              baseq2 data\n" +
            "  Games/Quake II/xatrix/              The Reckoning data\n" +
            "  Games/Quake II/rogue/               Ground Zero data\n" +
            "  Games/Quake III Arena/baseq3/       baseq3 data\n" +
            "  Games/Quake III Arena/missionpack/  Team Arena data\n" +
            "  Games/DOOM 3/base/                  pak000.pk4 through pak008.pk4\n" +
            "  Games/DOOM 3/d3xp/                  Resurrection of Evil data\n" +
            "  Games/Quake 4/q4base/               Quake 4 data\n" +
            "  Games/Jedi Knight II/GameData/base/ Jedi Outcast assets*.pk3\n" +
            "  Games/Jedi Academy/GameData/base/  Jedi Academy assets*.pk3\n" +
            "  Games/OpenArena/baseoa/            OpenArena data\n" +
            "  Games/Outlast/                       complete Linux x86-64 installation\n" +
            "    Engine/ and OLGame/                Outlast engine and game content\n" +
            "    Binaries/Linux/OLGame.x86_64       Linux game executable\n" +
            "    OLGame/CookedLinuxDLC/             optional Whistleblower data\n\n" +
            "Jedi title recognition uses the Jedi Knight II / Jedi Outcast and Jedi Academy\n" +
            "parent-folder names. Keep those folder names even when the intermediate GameData\n" +
            "folder is renamed. Quake I and Quake II rogue mission packs must stay under their\n" +
            "respective Quake or Quake II folders.\n\n" +
            "For Outlast, copy the CONTENTS of the complete Linux x86-64 installation into Games/Outlast.\n" +
            "Keep Engine/, OLGame/ and Binaries/Linux/OLGame.x86_64 directly under that folder;\n" +
            "do not add an extra nested Outlast/ directory. Whistleblower data belongs under\n" +
            "OLGame/CookedLinuxDLC/ and is optional until the campaign is validated.\n\n" +
            "Logs/oagin.log contains OAgin app, scan, staging and engine hand-off events.\n" +
            "Engine game data is copied into OAgin's private profile directory before launch.\n";

    private OAginStorageLayout() { }

    public static List<String> gameDirectories() {
        return GAME_DIRECTORIES;
    }

    /** @param sharedStorageRoot Android shared-storage root, such as /storage/emulated/0. */
    public static File ensureStructure(File sharedStorageRoot) throws IOException {
        if (sharedStorageRoot == null || !sharedStorageRoot.isDirectory()) {
            throw new IOException("Android shared storage is not available.");
        }
        File storageRoot = sharedStorageRoot.getCanonicalFile();
        if (!storageRoot.canWrite()) throw new IOException("Android shared storage is not writable.");

        File requestedRoot = new File(storageRoot, ROOT_NAME);
        rejectSymbolicLink(requestedRoot);
        if (!requestedRoot.exists() && !requestedRoot.mkdir()) {
            throw new IOException("Could not create the OAgin folder in shared storage.");
        }
        File root = requestedRoot.getCanonicalFile();
        if (!storageRoot.equals(root.getParentFile()) || !root.isDirectory()) {
            throw new IOException("The OAgin folder is not a safe directory under shared storage.");
        }
        if (!root.canWrite()) throw new IOException("The OAgin folder is not writable.");

        File games = ensureDirectory(root, GAMES_NAME, root);
        File logs = ensureDirectory(root, LOGS_NAME, root);
        for (String relative : GAME_DIRECTORIES) ensureNestedDirectory(games, relative, root);

        createMarkerIfMissing(new File(root, ".nomedia"));
        createMarkerIfMissing(new File(games, ".nomedia"));
        createReadmeIfMissing(new File(root, README_FILE_NAME));
        createMarkerIfMissing(new File(logs, LOG_FILE_NAME));
        return root;
    }

    private static File ensureNestedDirectory(File base, String relative, File root) throws IOException {
        if (relative == null || relative.trim().isEmpty()) throw new IOException("Empty OAgin folder path.");
        String normalized = relative.replace('\\', '/');
        if (normalized.startsWith("/") || normalized.indexOf('\0') >= 0) throw new IOException("Unsafe OAgin folder path.");
        File current = base;
        for (String segment : normalized.split("/")) {
            if (segment.isEmpty() || ".".equals(segment) || "..".equals(segment) || segment.indexOf(':') >= 0) {
                throw new IOException("Unsafe OAgin folder path segment.");
            }
            current = ensureDirectory(current, segment, root);
        }
        return current;
    }

    private static File ensureDirectory(File parent, String name, File root) throws IOException {
        File directory = new File(parent, name);
        rejectSymbolicLink(directory);
        if (!directory.exists() && !directory.mkdir() && !directory.isDirectory()) {
            throw new IOException("Could not create OAgin folder: " + name);
        }
        File canonicalRoot = root.getCanonicalFile();
        File canonicalDirectory = directory.getCanonicalFile();
        String rootPrefix = canonicalRoot.getPath() + File.separator;
        if (!canonicalDirectory.getPath().equals(canonicalRoot.getPath())
                && !canonicalDirectory.getPath().startsWith(rootPrefix)) {
            throw new IOException("OAgin folder escaped the shared OAgin directory.");
        }
        if (!canonicalDirectory.isDirectory()) throw new IOException("OAgin path is not a directory: " + name);
        return canonicalDirectory;
    }

    private static void rejectSymbolicLink(File file) throws IOException {
        if (Files.isSymbolicLink(file.toPath())) throw new IOException("Symbolic links are not allowed in the OAgin folder tree.");
    }

    private static void createMarkerIfMissing(File file) throws IOException {
        rejectSymbolicLink(file);
        if (!file.exists() && !file.createNewFile()) throw new IOException("Could not create OAgin file: " + file.getName());
        if (!file.isFile()) throw new IOException("OAgin marker path is not a regular file: " + file.getName());
    }

    private static void createReadmeIfMissing(File file) throws IOException {
        rejectSymbolicLink(file);
        if (file.exists()) {
            if (!file.isFile()) throw new IOException("OAgin README path is not a regular file.");
            return;
        }
        try (FileOutputStream output = new FileOutputStream(file, false)) {
            output.write(README_CONTENT.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            output.flush();
        }
    }
}
