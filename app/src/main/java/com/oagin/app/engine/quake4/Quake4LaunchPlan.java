package com.oagin.app.engine.quake4;

import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.openq4.RetailData;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Validates the complete retail 1.4.2 PK4 inventory and confines launch paths to one profile. */
public final class Quake4LaunchPlan {
    public final File gameRoot;
    public final File q4baseDirectory;
    public final File userDirectory;
    public final File primaryPk4;
    public final List<String> arguments;

    private Quake4LaunchPlan(File game, File q4base, File user, File primary, List<String> args) {
        gameRoot = game;
        q4baseDirectory = q4base;
        userDirectory = user;
        primaryPk4 = primary;
        arguments = Collections.unmodifiableList(new ArrayList<>(args));
    }

    public static Quake4LaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !Quake4RuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !Quake4RuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new IOException("The launch request is not assigned to the Quake 4 / idtech4 engine.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External Quake 4 mods are disabled until their Android search paths are verified.");
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private Quake 4 staging directory is missing.");
        }

        File incoming = request.gameDirectory.getCanonicalFile();
        File session = incoming.getParentFile();
        if (session == null || !"game-incoming".equals(incoming.getName())) {
            throw new IOException("Quake 4 data must be staged inside the profile's game-incoming directory.");
        }
        File q4base = childDirectory(incoming, "q4base");
        File primary = canonicalChild(q4base, new File(q4base, "pak001.pk4"), "q4base/pak001.pk4");
        File supplied = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        if (supplied == null || !primary.equals(supplied)) {
            throw new IOException("The primary Quake 4 package must be the staged q4base/pak001.pk4 file.");
        }

        // RetailData is the upstream openQ4 1.4.2 scanner. It checks all required
        // checksums and package payloads, not just filenames or ZIP headers.
        RetailData.Report report = RetailData.scan(q4base);
        if (report == null || !report.ready()) {
            String detail = report == null ? "The retail-data scanner did not return a result." : report.summary();
            throw new IOException("Quake 4 retail data is incomplete or invalid: " + detail);
        }

        File user = childDirectory(session, "user-data");
        childDirectory(user, "logs");
        childDirectory(user, "savegames");
        childDirectory(user, "screenshots");
        childDirectory(session, "cache");

        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "fs_basepath", incoming.getAbsolutePath(),
                "+set", "fs_savepath", user.getAbsolutePath(),
                "+set", "fs_cachepath", new File(session, "cache").getAbsolutePath(),
                "+set", "fs_game", "baseoq4",
                "+set", "si_gameType", "singleplayer",
                "+set", "ui_autoJoin", "0",
                "+set", "net_serverDedicated", "0",
                "+set", "net_port", "0",
                "+set", "r_renderApi", "gles",
                "+set", "r_renderer", "glesd3",
                "+set", "r_fullscreen", "0",
                "+set", "in_tty", "0");
        return new Quake4LaunchPlan(incoming, q4base, user, primary, args);
    }

    private static File childDirectory(File root, String name) throws IOException {
        File candidate = new File(root, name).getCanonicalFile();
        ensureInside(root.getCanonicalFile(), candidate, name);
        if (!candidate.exists() && !candidate.mkdirs() && !candidate.isDirectory()) {
            throw new IOException("Could not create private Quake 4 directory: " + name);
        }
        requireDirectory(candidate);
        return candidate;
    }

    private static File canonicalChild(File root, File child, String label) throws IOException {
        File candidate = child.getCanonicalFile();
        ensureInside(root.getCanonicalFile(), candidate, label);
        if (!candidate.isFile() || !candidate.canRead()) {
            throw new IOException("Required Quake 4 retail archive is missing or unreadable: " + label);
        }
        return candidate;
    }

    private static void requireDirectory(File directory) throws IOException {
        if (!directory.isDirectory() || !directory.canWrite()) {
            throw new IOException("Quake 4 private directory is missing or not writable: " + directory.getName());
        }
    }

    private static void ensureInside(File root, File child, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        if (childPath.equals(rootPath) || !childPath.startsWith(rootPath + File.separator)) {
            throw new IOException(label + " escapes its private Quake 4 profile.");
        }
    }
}
