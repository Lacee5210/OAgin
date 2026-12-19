package com.oagin.app.engine.doom3bfg;

import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.storage.PersistentGameDataCache;
import com.oagin.app.storage.OAginLogger;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Validates the BFG resource layout and creates a path-confined offline launch plan. */
public final class Doom3BfgLaunchPlan {
    public final File sessionRoot;
    public final File gameRoot;
    public final File baseDirectory;
    public final File userDirectory;
    public final File primaryResource;
    public final List<String> arguments;

    private Doom3BfgLaunchPlan(File session, File data, File base, File user,
                               File primary, List<String> args) {
        sessionRoot = session;
        gameRoot = data;
        baseDirectory = base;
        userDirectory = user;
        primaryResource = primary;
        arguments = Collections.unmodifiableList(new ArrayList<>(args));
    }

    public static Doom3BfgLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !Doom3BfgRuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !Doom3BfgRuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new IOException("The launch request is not assigned to DOOM 3 BFG.");
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private DOOM 3 BFG game-data staging directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External DOOM 3 BFG mods are disabled in this runtime.");
        }
        File data = request.gameDirectory.getCanonicalFile();
        File session = data.getParentFile();
        if (session == null || !"game-incoming".equals(data.getName())) {
            throw new IOException("DOOM 3 BFG data must be staged inside the private game-incoming directory.");
        }
        session = session.getCanonicalFile();
        ensureInside(session, data, "BFG game-data directory");
        File base = new File(data, "base").getCanonicalFile();
        ensureInside(data, base, "BFG base directory");
        if (!base.isDirectory()) throw new IOException("BFG base directory is missing.");
        String[] generatedNativeOutput = {"base/stdout.txt", "base/stderr.txt"};
        if (!PersistentGameDataCache.isValidationCached(data, "bfg-resource-container", 1,
                generatedNativeOutput)) {
            int containers = Doom3BfgResourceInspector.validateBase(base);
            try {
                PersistentGameDataCache.markValidationCached(data, "bfg-resource-container", 1,
                        generatedNativeOutput);
            } catch (IOException cacheError) {
                OAginLogger.warn("BFG_RESOURCE_VALIDATION_CACHE_WRITE_FAILED",
                        "The resource container was validated; its result will be checked again next launch.");
            }
        } else {
            OAginLogger.info("BFG_RESOURCE_VALIDATION_CACHE_HIT",
                    "profile=" + session.getName() + " validation=bfg-resource-container");
        }
        File primary = new File(base, "_common.resources").getCanonicalFile();
        if (!primary.isFile() || !primary.canRead()) throw new IOException("BFG _common.resources is missing or unreadable.");

        File user = new File(session, "user-data").getCanonicalFile();
        ensureInside(session, user, "BFG user-data directory");
        ensureDirectory(user);
        ensureDirectory(new File(user, "base"));
        ensureDirectory(new File(user, "savegames"));
        ensureDirectory(new File(user, "screenshots"));
        ensureDirectory(new File(user, "logs"));

        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "fs_basepath", data.getAbsolutePath(),
                "+set", "fs_savepath", user.getAbsolutePath(),
                "+set", "fs_cdpath", data.getAbsolutePath(),
                "+set", "net_serverDedicated", "0",
                "+set", "net_port", "0",
                "+set", "com_allowConsole", "1",
                "+set", "fs_game", "base");
        return new Doom3BfgLaunchPlan(session, data, base, user, primary, args);
    }

    private static void ensureDirectory(File directory) throws IOException {
        File canonical = directory.getCanonicalFile();
        if (!canonical.exists() && !canonical.mkdirs() && !canonical.isDirectory()) {
            throw new IOException("Could not create DOOM 3 BFG user-data directory: " + canonical.getName());
        }
        if (!canonical.isDirectory() || !canonical.canWrite()) throw new IOException("DOOM 3 BFG user-data directory is not writable.");
    }

    private static void ensureInside(File root, File child, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        if (!childPath.equals(rootPath) && !childPath.startsWith(rootPath + File.separator)) {
            throw new IOException(label + " escapes its private staging root.");
        }
    }
}
