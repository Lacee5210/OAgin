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
    public static final String README_FILE_NAME = "README.txt";

    // Per-game folders are provisioned only after the matching Engine Core is installed.
    // The initial Games root stays empty so it cannot imply that any title is installed.
    private static final List<String> GAME_DIRECTORIES = Collections.emptyList();

    private static final String README_CONTENT =
            "OAgin shared game library\\n" +
            "========================\\n\\n" +
            "Install the matching Engine Core from OAgin\\u0027s CORES tab first.\\n" +
            "The Core installer then creates the game-data folder(s) required by that engine.\\n" +
            "Copy game data that you are legally entitled to use into those folders.\\n" +
            "Empty folders are not games and will not appear in the OAgin library.\\n" +
            "OAgin does not include commercial game assets.\\n\\n" +
            "Logs/oagin.log contains OAgin app, scan, staging and engine hand-off events.\\n" +
            "Engine game data is copied into OAgin\\u0027s private profile directory before launch.\\n";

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
