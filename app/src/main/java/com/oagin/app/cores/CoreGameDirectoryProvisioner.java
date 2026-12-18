package com.oagin.app.cores;

import android.content.ContentResolver;
import android.content.Context;
import android.content.UriPermission;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;

import com.oagin.app.storage.OAginLogger;
import com.oagin.app.storage.OAginPublicStorage;
import com.oagin.app.storage.OAginStorageLayout;
import com.oagin.app.storage.StorageRepository;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Creates the user-visible game-data folders only after a Core has passed package verification
 * and its active pointer has been committed. It never writes game content or deletes user data.
 */
public final class CoreGameDirectoryProvisioner {
    private static final int MAX_DIRECTORY_PATHS = 8192;
    private static final long MAX_MANIFEST_BYTES = 2L * 1024L * 1024L;

    private CoreGameDirectoryProvisioner() { }

    public static Result provision(Context context, EngineCoreInstaller.InstalledCore installed) {
        if (context == null || installed == null) {
            return Result.failed("Core install context is unavailable.");
        }
        try {
            JSONObject manifest = readRuntimeManifest(installed);
            List<String> directories = directoryPathsFor(installed.engineId, manifest);
            if (directories.isEmpty()) {
                directories = Collections.singletonList(humanizeEngineId(installed.engineId));
            }

            if (OAginPublicStorage.hasAccess(context)) {
                File oaginRoot = OAginPublicStorage.ensureCreated(context);
                File gamesRoot = new File(oaginRoot, OAginStorageLayout.GAMES_NAME).getCanonicalFile();
                int created = ensureDirectories(gamesRoot, directories);
                String location = new File(gamesRoot, directories.get(0)).getCanonicalPath();
                Result result = Result.ready("shared", location, directories.size(), created);
                if (created > 0) {
                    OAginLogger.info("CORE_GAME_DIRECTORIES_CREATED",
                            "engineId=" + installed.engineId + " count=" + created
                                    + " firstPath=" + location);
                }
                return result;
            }

            Uri tree = new StorageRepository(context).getTree();
            if (tree != null && hasPersistedWritePermission(context, tree)) {
                ensureSafDirectories(context, tree, directories);
                String location = "selected SAF game folder/" + directories.get(0);
                OAginLogger.info("CORE_GAME_DIRECTORIES_CREATED",
                        "engineId=" + installed.engineId + " backend=SAF count=" + directories.size()
                                + " firstPath=" + location);
                return Result.ready("saf", location, directories.size(), directories.size());
            }

            return Result.deferred(directories.size(),
                    "grant Android all-files access or select a writable SAF game folder");
        } catch (Exception failure) {
            String message = failure.getMessage() == null ? failure.getClass().getSimpleName() : failure.getMessage();
            OAginLogger.warn("CORE_GAME_DIRECTORY_SETUP_FAILED",
                    "engineId=" + installed.engineId + " message=" + message);
            return Result.failed(message);
        }
    }

    private static JSONObject readRuntimeManifest(EngineCoreInstaller.InstalledCore installed) throws Exception {
        String relative = installed.metadata.optString("runtimeManifest", "");
        CorePluginDescriptor.validateRelativePath(relative, "installed runtime manifest path");
        File payload = new File(installed.versionDirectory, "payload").getCanonicalFile();
        File manifestFile = new File(payload, relative).getCanonicalFile();
        if (Files.isSymbolicLink(manifestFile.toPath())
                || !manifestFile.getPath().startsWith(payload.getPath() + File.separator)
                || !manifestFile.isFile() || manifestFile.length() > MAX_MANIFEST_BYTES) {
            throw new IOException("Installed Core runtime manifest is missing or unsafe.");
        }
        try (FileInputStream input = new FileInputStream(manifestFile);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int total = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > MAX_MANIFEST_BYTES) throw new IOException("Installed Core runtime manifest exceeds the size limit.");
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        }
    }

    /** Package-visible for deterministic JVM regression tests. */
    static List<String> directoryPathsFor(String engineId, JSONObject runtimeManifest) throws IOException {
        if (engineId == null || !engineId.matches("[a-z0-9][a-z0-9-]{0,79}")) {
            throw new IOException("Core engine ID is invalid for game-folder creation.");
        }
        if (runtimeManifest == null) throw new IOException("Core runtime manifest is missing.");

        List<String> result = new ArrayList<>();
        Set<String> unique = new LinkedHashSet<>();

        // Merge all safe directory sources. A top-level directory declaration must not
        // short-circuit nested game-specific paths from an ABI plugin or catalogue descriptor.
        JSONArray declared = runtimeManifest.optJSONArray("gameDataDirectories");
        if (declared != null && declared.length() > 0) {
            if (declared.length() > MAX_DIRECTORY_PATHS) {
                throw new IOException("Core manifest declares too many game-data directories.");
            }
            for (int i = 0; i < declared.length(); i++) {
                Object value = declared.opt(i);
                if (!(value instanceof String)) {
                    throw new IOException("Core gameDataDirectories entries must be relative path strings.");
                }
                addDirectory(result, unique, (String) value);
            }
        }

        JSONArray packaged = runtimeManifest.optJSONArray("nativeLibrariesPackaged");
        CorePluginDescriptor descriptor =
                CorePluginDescriptor.fromRuntimeManifest(engineId, runtimeManifest, packaged);
        if (descriptor != null) {
            for (CorePluginDescriptor.GameSpec game : descriptor.games) {
                String base = game.libraryDirectory;
                addDirectory(result, unique, base);
                for (String directory : game.stageDirectories) {
                    addDirectory(result, unique, base + "/" + directory);
                }
                for (String file : game.stageFiles) addParentDirectory(result, unique, base, file);
                for (String file : game.requiredFiles) addParentDirectory(result, unique, base, file);
            }
        }

        CoreCatalogDescriptor catalog = CoreCatalogDescriptor.fromRuntimeManifest(engineId, runtimeManifest);
        if (catalog != null) {
            if (!catalog.explicit && !hasDeclaredGameDirectory(runtimeManifest)) {
                // Older known engines retain their historical folder layout when their runtime
                // manifest has no directory declaration. Unknown IDs receive the readable fallback.
                for (String path : legacyDirectories(engineId)) addDirectory(result, unique, path);
            }
            // Explicit and legacy-fallback catalogue metadata both determine the user's game folder.
            catalog.appendDirectories(result, unique);
        }

        if (result.isEmpty()) {
            for (String path : legacyDirectories(engineId)) addDirectory(result, unique, path);
        }
        return Collections.unmodifiableList(result);
    }

    private static boolean hasDeclaredGameDirectory(JSONObject manifest) {
        JSONArray directories = manifest.optJSONArray("gameDataDirectories");
        if (directories != null && directories.length() > 0) return true;
        String catalogDirectory = manifest.optString("catalogLibraryDirectory", "").trim();
        return !catalogDirectory.isEmpty();
    }

    static List<String> legacyDirectories(String engineId) {
        if ("outlast".equals(engineId) || engineId.startsWith("outlast-")) {
            return Collections.singletonList("Outlast");
        }
        if ("doom3bfg".equals(engineId)) {
            return Collections.singletonList("DOOM 3 BFG Edition/base");
        }
        if ("quake4".equals(engineId)) {
            return Collections.singletonList("Quake 4/q4base");
        }
        if ("nfsmw".equals(engineId) || engineId.startsWith("nfsmw-")) {
            return Collections.singletonList("Need for Speed Most Wanted");
        }
        if ("openjk".equals(engineId)) {
            List<String> paths = new ArrayList<>();
            paths.add("Jedi Knight II/GameData/base");
            paths.add("Jedi Academy/GameData/base");
            return paths;
        }
        if ("xash3d".equals(engineId)) {
            List<String> paths = new ArrayList<>();
            paths.add("Half-Life/valve");
            paths.add("Half-Life/gearbox");
            paths.add("Half-Life/bshift");
            return paths;
        }
        if ("fteqw".equals(engineId)) {
            List<String> paths = new ArrayList<>();
            paths.add("Quake/id1");
            paths.add("Quake/hipnotic");
            paths.add("Quake/rogue");
            paths.add("Quake II/baseq2");
            paths.add("Quake II/xatrix");
            paths.add("Quake II/rogue");
            return paths;
        }
        if ("quakespasm".equals(engineId)) {
            return java.util.Arrays.asList("Quake/id1", "Quake/hipnotic", "Quake/rogue");
        }
        if ("yamagi".equals(engineId)) {
            return java.util.Arrays.asList("Quake II/baseq2", "Quake II/xatrix", "Quake II/rogue");
        }
        if ("ioquake3".equals(engineId)) {
            return java.util.Arrays.asList("Quake III Arena/baseq3", "Quake III Arena/missionpack",
                    "OpenArena/baseoa");
        }
        if ("dhewm3".equals(engineId)) {
            return java.util.Arrays.asList("DOOM 3/base", "DOOM 3/d3xp");
        }
        if ("uhexen2".equals(engineId)) {
            return java.util.Arrays.asList("Hexen II/data1", "Hexen II/portals");
        }
        if ("serioussam".equals(engineId)) {
            return Collections.singletonList("Serious Sam - The Second Encounter");
        }
        if ("gzdoom".equals(engineId) || "chocolate-doom".equals(engineId)) {
            return java.util.Arrays.asList("DOOM", "DOOM II", "Heretic", "Hexen", "Strife");
        }
        return Collections.singletonList(humanizeEngineId(engineId));
    }

    private static String humanizeEngineId(String engineId) {
        String[] parts = engineId.replace('_', '-').split("-");
        StringBuilder output = new StringBuilder();
        for (String part : parts) {
            if (part.isEmpty()) continue;
            if (output.length() > 0) output.append(' ');
            output.append(Character.toUpperCase(part.charAt(0)));
            if (part.length() > 1) output.append(part.substring(1));
        }
        return output.length() == 0 ? "Game Data" : output.toString();
    }

    static void addParentDirectory(List<String> result, Set<String> unique,
                                           String base, String file) throws IOException {
        int slash = file.lastIndexOf('/');
        if (slash < 0) return;
        addDirectory(result, unique, base + "/" + file.substring(0, slash));
    }

    static void addDirectory(List<String> result, Set<String> unique, String path) throws IOException {
        CorePluginDescriptor.validateRelativePath(path, "game-data directory");
        if (result.size() >= MAX_DIRECTORY_PATHS) {
            throw new IOException("Core declares too many game-data folders.");
        }
        String key = path.toLowerCase(Locale.ROOT);
        if (unique.add(key)) result.add(path);
    }

    /** Creates folders one segment at a time and rejects symlinks, files and path escapes. */
    static int ensureDirectories(File gamesRoot, List<String> directories) throws IOException {
        if (gamesRoot == null || directories == null || directories.size() > MAX_DIRECTORY_PATHS) {
            throw new IOException("Core game-data folder request is invalid.");
        }
        if (Files.isSymbolicLink(gamesRoot.toPath())) {
            throw new IOException("The OAgin Games root cannot be a symbolic link.");
        }
        File root = gamesRoot.getCanonicalFile();
        if (!root.isDirectory() || !root.canWrite()) {
            throw new IOException("The OAgin Games root is not a writable directory.");
        }

        int created = 0;
        String rootPrefix = root.getPath() + File.separator;
        for (String relative : directories) {
            CorePluginDescriptor.validateRelativePath(relative, "game-data directory");
            File current = root;
            for (String segment : relative.split("/", -1)) {
                File next = new File(current, segment);
                if (Files.isSymbolicLink(next.toPath())) {
                    throw new IOException("Symbolic links are not allowed in Core game-data folders.");
                }
                if (!next.exists()) {
                    if (!next.mkdir()) throw new IOException("Could not create game-data folder: " + segment);
                    created++;
                } else if (!next.isDirectory()) {
                    throw new IOException("A game-data folder path is occupied by a non-directory: " + segment);
                }
                File canonical = next.getCanonicalFile();
                if (!canonical.getPath().startsWith(rootPrefix) || !canonical.isDirectory()) {
                    throw new IOException("Core game-data folder escaped OAgin/Games.");
                }
                current = canonical;
            }
        }
        return created;
    }

    private static boolean hasPersistedWritePermission(Context context, Uri tree) {
        try {
            for (UriPermission permission : context.getContentResolver().getPersistedUriPermissions()) {
                if (tree.toString().equals(permission.getUri().toString()) && permission.isWritePermission()) {
                    return true;
                }
            }
        } catch (RuntimeException ignored) {
            return false;
        }
        return false;
    }

    private static void ensureSafDirectories(Context context, Uri tree, List<String> directories) throws IOException {
        ContentResolver resolver = context.getContentResolver();
        final Uri root;
        try {
            root = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
        } catch (RuntimeException failure) {
            throw new IOException("The saved SAF game-folder grant is invalid.", failure);
        }
        for (String relative : directories) {
            CorePluginDescriptor.validateRelativePath(relative, "SAF game-data directory");
            Uri current = root;
            for (String segment : relative.split("/", -1)) {
                current = findOrCreateSafDirectory(resolver, tree, current, segment);
            }
        }
    }

    private static Uri findOrCreateSafDirectory(ContentResolver resolver, Uri tree,
                                                Uri parent, String name) throws IOException {
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(
                tree, DocumentsContract.getDocumentId(parent));
        String foundId = null;
        try (Cursor cursor = resolver.query(children,
                new String[] {
                        DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                        DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                        DocumentsContract.Document.COLUMN_MIME_TYPE
                }, null, null, null)) {
            if (cursor == null) throw new IOException("The selected SAF provider did not return its child folders.");
            int idIndex = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_DOCUMENT_ID);
            int nameIndex = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_DISPLAY_NAME);
            int mimeIndex = cursor.getColumnIndex(DocumentsContract.Document.COLUMN_MIME_TYPE);
            if (idIndex < 0 || nameIndex < 0 || mimeIndex < 0) {
                throw new IOException("The selected SAF provider returned incomplete folder metadata.");
            }
            while (cursor.moveToNext()) {
                if (!name.equals(cursor.getString(nameIndex))) continue;
                if (!DocumentsContract.Document.MIME_TYPE_DIR.equals(cursor.getString(mimeIndex))) {
                    throw new IOException("A non-directory item already uses the required game-folder name: " + name);
                }
                if (foundId != null) throw new IOException("The selected SAF provider has ambiguous duplicate folders: " + name);
                foundId = cursor.getString(idIndex);
            }
        } catch (SecurityException failure) {
            throw new IOException("Android denied write access to the selected SAF game folder.", failure);
        }

        if (foundId != null) {
            return DocumentsContract.buildDocumentUriUsingTree(tree, foundId);
        }
        try {
            Uri created = DocumentsContract.createDocument(
                    resolver, parent, DocumentsContract.Document.MIME_TYPE_DIR, name);
            if (created == null) throw new IOException("The SAF provider did not create game folder: " + name);
            return created;
        } catch (SecurityException failure) {
            throw new IOException("Android denied creation of SAF game folder: " + name, failure);
        }
    }

    public static final class Result {
        public final boolean ready;
        public final String backend;
        public final String location;
        public final int directoryCount;
        public final int createdDirectoryCount;
        public final String message;

        private Result(boolean ready, String backend, String location, int directoryCount,
                       int createdDirectoryCount, String message) {
            this.ready = ready;
            this.backend = backend == null ? "" : backend;
            this.location = location == null ? "" : location;
            this.directoryCount = directoryCount;
            this.createdDirectoryCount = createdDirectoryCount;
            this.message = message == null ? "" : message;
        }

        static Result ready(String backend, String location, int directoryCount, int created) {
            return new Result(true, backend, location, directoryCount, created, "");
        }

        static Result deferred(int directoryCount, String message) {
            return new Result(false, "", "", directoryCount, 0, message);
        }

        static Result failed(String message) {
            return new Result(false, "", "", 0, 0, message);
        }

        public String summarySuffix() {
            if (ready) return " · game files folder ready: " + location;
            return " · folder setup pending: " + message;
        }

        public String userMessage() {
            if (ready) return "Game files folder is ready: " + location;
            return "Core is installed, but game-folder setup is pending: " + message;
        }
    }
}
