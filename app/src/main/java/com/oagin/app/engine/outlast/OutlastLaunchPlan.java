package com.oagin.app.engine.outlast;

import android.content.Context;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;

/** Validates a user-owned Linux Outlast installation without copying or modifying its game files. */
final class OutlastLaunchPlan {
    final File gameRoot;
    final File executable;
    final File userDirectory;

    private OutlastLaunchPlan(File gameRoot, File executable, File userDirectory) {
        this.gameRoot = gameRoot;
        this.executable = executable;
        this.userDirectory = userDirectory;
    }

    static OutlastLaunchPlan create(Context context, EngineLaunchRequest request) throws IOException {
        if (context == null || request == null
                || !OutlastRuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !OutlastRuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new IOException("The Outlast launch request is invalid.");
        }
        if (request.gameDirectory == null) {
            throw new IOException("Select a complete Outlast Linux game folder first.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External Outlast mods are disabled until Linux-port compatibility is verified.");
        }

        File requestedRoot = request.gameDirectory.getCanonicalFile();
        if (Files.isSymbolicLink(request.gameDirectory.toPath()) || !requestedRoot.isDirectory()) {
            throw new IOException("The selected Outlast game folder is missing or unsafe.");
        }
        OutlastGameDataInspector.Result inspection = OutlastGameDataInspector.validateBase(requestedRoot);
        File executable = inspection.executable;

        File privateRoot = new File(context.getFilesDir(), "oagin").getCanonicalFile();
        File userDirectory = new File(privateRoot, "outlast-user").getCanonicalFile();
        if (!userDirectory.getPath().startsWith(privateRoot.getPath() + File.separator)) {
            throw new IOException("Outlast save directory escaped OAgin's private app storage.");
        }
        if (Files.isSymbolicLink(privateRoot.toPath()) || Files.isSymbolicLink(userDirectory.toPath())) {
            throw new IOException("Symbolic links are not allowed in Outlast's private save directory.");
        }
        if (!userDirectory.exists() && !userDirectory.mkdirs()) {
            throw new IOException("Could not create Outlast's private save/config directory.");
        }
        if (!userDirectory.isDirectory() || !userDirectory.canWrite()) {
            throw new IOException("Outlast's private save/config directory is not writable.");
        }
        return new OutlastLaunchPlan(requestedRoot, executable, userDirectory);
    }

    private static File resolveInside(File root, String relative) throws IOException {
        File current = root;
        for (String part : relative.split("/")) {
            current = new File(current, part);
            if (Files.isSymbolicLink(current.toPath())) {
                throw new IOException("Symbolic links are not allowed in the Outlast game folder: " + part);
            }
        }
        File canonical = current.getCanonicalFile();
        if (!canonical.getPath().startsWith(root.getCanonicalPath() + File.separator)) {
            throw new IOException("An Outlast game-data path escaped the selected folder.");
        }
        return canonical;
    }

}
