package com.oagin.app.engine.outlast;

import android.content.Context;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Collections;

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
        File executable = resolveInside(requestedRoot, "Binaries/Linux/OLGame.x86_64");
        File engine = resolveInside(requestedRoot, "Engine");
        File game = resolveInside(requestedRoot, "OLGame");
        if (!engine.isDirectory() || !game.isDirectory()) {
            throw new IOException("The installation must contain both Engine/ and OLGame/ directories.");
        }
        if (!executable.isFile() || executable.length() < 64L) {
            throw new IOException("Missing Binaries/Linux/OLGame.x86_64. The Windows OLGame.exe cannot be used by this Linux runtime.");
        }
        verifyLinuxX86_64Elf(executable);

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

    private static void verifyLinuxX86_64Elf(File file) throws IOException {
        try (FileInputStream input = new FileInputStream(file)) {
            byte[] header = new byte[64];
            int offset = 0;
            while (offset < header.length) {
                int count = input.read(header, offset, header.length - offset);
                if (count < 0) break;
                offset += count;
            }
            if (offset != header.length
                    || header[0] != 0x7f || header[1] != 'E' || header[2] != 'L' || header[3] != 'F'
                    || header[4] != 2 || header[5] != 1
                    || (header[18] & 0xff) != 62 || header[19] != 0) {
                throw new IOException("OLGame.x86_64 is not a little-endian ELF64 x86-64 Linux executable. Use the Linux GOG installer, not the Windows version.");
            }
        }
    }
}
