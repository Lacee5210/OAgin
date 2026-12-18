package com.oagin.app.cores;

import android.content.Context;
import android.os.Build;

import com.oagin.app.catalog.GameDefinition;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Declarative launch contract embedded in an Engine Core runtime manifest. */
public final class CorePluginDescriptor {
    public static final int SCHEMA_VERSION = 1;
    public static final int HOST_API_VERSION = 1;
    public static final String MANIFEST_KEY = "oaginCorePlugin";
    private static final int MAX_GAMES = 64;
    private static final int MAX_PATHS_PER_GAME = 128;

    public final String engineId;
    public final String displayName;
    public final String entrypointLibrary;
    public final int minimumAndroidApi;
    public final String license;
    public final List<GameSpec> games;

    private CorePluginDescriptor(String engineId, String displayName, String entrypointLibrary,
                                 int minimumAndroidApi, String license, List<GameSpec> games) {
        this.engineId = engineId;
        this.displayName = displayName;
        this.entrypointLibrary = entrypointLibrary;
        this.minimumAndroidApi = minimumAndroidApi;
        this.license = license;
        this.games = Collections.unmodifiableList(new ArrayList<>(games));
    }

    /**
     * Returns null for a legacy Core that has no generic plugin contract.
     * If the property exists but is malformed, installation fails closed.
     */
    public static CorePluginDescriptor fromRuntimeManifest(String expectedEngineId,
                                                            JSONObject runtimeManifest,
                                                            JSONArray packagedLibraries) throws IOException {
        if (runtimeManifest == null) throw new IOException("Core runtime manifest is missing.");
        Object value = runtimeManifest.opt(MANIFEST_KEY);
        if (value == null || value == JSONObject.NULL) return null;
        if (!(value instanceof JSONObject)) throw new IOException("oaginCorePlugin must be a JSON object.");
        Set<String> libraries = new LinkedHashSet<>();
        if (packagedLibraries != null) {
            for (int i = 0; i < packagedLibraries.length(); i++) {
                String name = packagedLibraries.optString(i, "");
                if (!name.isEmpty()) libraries.add(name);
            }
        }
        return parse(expectedEngineId, (JSONObject) value, libraries);
    }

    public static CorePluginDescriptor fromInstalled(Context context,
                                                      EngineCoreInstaller.InstalledCore installed) throws IOException {
        JSONObject runtime = readInstalledRuntimeManifest(context, installed);
        if (runtime == null) return null;
        JSONArray libraries = runtime.optJSONArray("nativeLibrariesPackaged");
        return fromRuntimeManifest(installed.engineId, runtime, libraries);
    }

    /** Reads only the runtime manifest inside an already verified active Core payload. */
    static JSONObject readInstalledRuntimeManifest(Context context,
                                                    EngineCoreInstaller.InstalledCore installed) throws IOException {
        if (context == null || installed == null) return null;
        String relative = installed.metadata.optString("runtimeManifest", "");
        validateRelativePath(relative, "runtime manifest path");
        File payload = new File(installed.versionDirectory, "payload").getCanonicalFile();
        File manifestFile = new File(payload, relative).getCanonicalFile();
        if (java.nio.file.Files.isSymbolicLink(manifestFile.toPath())
                || !manifestFile.getPath().startsWith(payload.getPath() + File.separator)
                || !manifestFile.isFile() || manifestFile.length() > 2L * 1024L * 1024L) {
            throw new IOException("Installed Core runtime manifest path is missing or unsafe.");
        }
        try {
            return new JSONObject(readUtf8(manifestFile));
        } catch (JSONException failure) {
            throw new IOException("Installed Core runtime manifest is not valid JSON.", failure);
        }
    }

    public GameSpec game(String gameId) {
        if (gameId == null) return null;
        for (GameSpec game : games) if (game.id.equals(gameId)) return game;
        return null;
    }

    public File entrypointFile(EngineCoreInstaller.InstalledCore installed) throws IOException {
        if (installed == null || !engineId.equals(installed.engineId)) {
            throw new IOException("Installed Core does not match the plugin descriptor.");
        }
        JSONArray libraries = installed.metadata.optJSONArray("libraries");
        if (libraries == null) throw new IOException("Installed Core has no native library inventory.");
        File payload = new File(installed.versionDirectory, "payload").getCanonicalFile();
        for (int i = 0; i < libraries.length(); i++) {
            JSONObject item = libraries.optJSONObject(i);
            if (item == null || !entrypointLibrary.equals(item.optString("name", ""))) continue;
            String relative = item.optString("path", "");
            validateRelativePath(relative, "Core plugin entrypoint");
            File library = new File(payload, relative).getCanonicalFile();
            if (!library.getPath().startsWith(payload.getPath() + File.separator) || !library.isFile()) {
                throw new IOException("Core plugin entrypoint is missing or unsafe.");
            }
            return library;
        }
        throw new IOException("Core plugin entrypoint is not present in the installed Core inventory.");
    }

    private static CorePluginDescriptor parse(String expectedEngineId, JSONObject plugin,
                                              Set<String> packagedLibraries) throws IOException {
        if (expectedEngineId == null || !expectedEngineId.matches("[a-z0-9][a-z0-9-]{0,79}")) {
            throw new IOException("Core plugin engine ID is invalid.");
        }
        if (plugin.optInt("schemaVersion", -1) != SCHEMA_VERSION) {
            throw new IOException("Unsupported oaginCorePlugin manifest schema.");
        }
        JSONObject api = plugin.optJSONObject("hostApi");
        if (api == null) throw new IOException("Core plugin hostApi range is missing.");
        int minApi = api.optInt("minimum", -1);
        int maxApi = api.optInt("maximum", -1);
        if (minApi < 1 || maxApi < minApi || minApi > HOST_API_VERSION || maxApi < HOST_API_VERSION) {
            throw new IOException("Core plugin does not support OAgin Core Host ABI v1.");
        }
        String entrypoint = plugin.optString("entrypointLibrary", "");
        String expectedEntrypoint = "lib" + expectedEngineId.replace('-', '_') + "_oagin_plugin.so";
        if (!entrypoint.equals(expectedEntrypoint) || !entrypoint.matches("lib[A-Za-z0-9_]+_oagin_plugin\\.so")) {
            throw new IOException("Core plugin entrypoint filename does not match its engine ID.");
        }
        if (!packagedLibraries.contains(entrypoint)) {
            throw new IOException("Core plugin entrypoint is not declared in nativeLibrariesPackaged.");
        }
        String display = boundedText(plugin.optString("displayName", ""), 128, "displayName");
        int minimumAndroidApi = plugin.optInt("minimumAndroidApi", 29);
        if (minimumAndroidApi < 29 || minimumAndroidApi > 100) {
            throw new IOException("Core plugin minimumAndroidApi is invalid.");
        }
        String license = boundedText(plugin.optString("license", "See upstream license"), 96, "license");
        JSONArray gamesJson = plugin.optJSONArray("games");
        if (gamesJson == null || gamesJson.length() == 0 || gamesJson.length() > MAX_GAMES) {
            throw new IOException("Core plugin must declare 1 to " + MAX_GAMES + " supported games.");
        }
        List<GameSpec> games = new ArrayList<>();
        Set<String> gameIds = new LinkedHashSet<>();
        for (int i = 0; i < gamesJson.length(); i++) {
            JSONObject game = gamesJson.optJSONObject(i);
            if (game == null) throw new IOException("Core plugin game entry is invalid.");
            GameSpec spec = GameSpec.parse(expectedEngineId, game);
            if (!gameIds.add(spec.id)) throw new IOException("Core plugin has duplicate game IDs: " + spec.id);
            games.add(spec);
        }
        return new CorePluginDescriptor(expectedEngineId, display, entrypoint,
                minimumAndroidApi, license, games);
    }

    private static String boundedText(String value, int maxLength, String label) throws IOException {
        if (value == null) value = "";
        value = value.trim();
        if (value.isEmpty() || value.length() > maxLength) {
            throw new IOException("Core plugin " + label + " is empty or too long.");
        }
        for (int i = 0; i < value.length(); i++) {
            if (Character.isISOControl(value.charAt(i))) throw new IOException("Core plugin " + label + " contains control characters.");
        }
        return value;
    }

    static void validateRelativePath(String path, String label) throws IOException {
        if (path == null || path.isEmpty() || path.length() > 512 || path.startsWith("/")
                || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0) {
            throw new IOException("Core plugin " + label + " is not a safe relative path.");
        }
        String[] parts = path.split("/", -1);
        if (parts.length > 32) throw new IOException("Core plugin " + label + " is too deeply nested.");
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Core plugin " + label + " contains an unsafe path segment.");
            }
            for (int i = 0; i < part.length(); i++) {
                if (Character.isISOControl(part.charAt(i))) throw new IOException("Core plugin " + label + " contains control characters.");
            }
        }
    }

    private static String defaultLibraryDirectory(String title, String gameId) {
        String source = title == null ? "" : title.trim();
        StringBuilder safe = new StringBuilder();
        for (int i = 0; i < source.length(); i++) {
            char value = source.charAt(i);
            if (Character.isISOControl(value) || value == '/' || value == '\\' || value == ':') {
                safe.append('-');
            } else {
                safe.append(value);
            }
        }
        String result = safe.toString().trim();
        return result.isEmpty() ? gameId : result;
    }

    private static List<String> readPathArray(JSONObject json, String key, boolean required) throws IOException {
        JSONArray array = json.optJSONArray(key);
        if (array == null) {
            if (required) throw new IOException("Core plugin game is missing " + key + ".");
            return Collections.emptyList();
        }
        if (array.length() > MAX_PATHS_PER_GAME || (required && array.length() == 0)) {
            throw new IOException("Core plugin game has an invalid " + key + " count.");
        }
        List<String> result = new ArrayList<>();
        Set<String> unique = new LinkedHashSet<>();
        for (int i = 0; i < array.length(); i++) {
            String path = array.optString(i, "");
            validateRelativePath(path, key);
            String normalized = path.toLowerCase(Locale.ROOT);
            if (!unique.add(normalized)) throw new IOException("Core plugin game has a duplicate " + key + " path.");
            result.add(path);
        }
        return result;
    }

    private static boolean isStaged(String path, List<String> directories, List<String> files) {
        if (files.contains(path)) return true;
        for (String directory : directories) {
            if (path.startsWith(directory + "/")) return true;
        }
        return false;
    }

    private static String readUtf8(File file) throws IOException {
        try (java.io.FileInputStream input = new java.io.FileInputStream(file);
             java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int total = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > 2 * 1024 * 1024) throw new IOException("Core runtime manifest exceeds the size limit.");
                output.write(buffer, 0, count);
            }
            return output.toString("UTF-8");
        }
    }

    public static final class GameSpec {
        public final String engineId;
        public final String id;
        public final String title;
        public final String family;
        public final String description;
        public final List<String> requiredFiles;
        public final List<String> stageDirectories;
        public final List<String> stageFiles;
        public final String libraryDirectory;
        public final String primaryDataFile;
        public final String baseGameDataFile;
        public final List<String> modExtensions;

        private GameSpec(String engineId, String id, String title, String family, String description,
                         List<String> requiredFiles, List<String> stageDirectories, List<String> stageFiles,
                         String libraryDirectory, String primaryDataFile, String baseGameDataFile,
                         List<String> modExtensions) {
            this.engineId = engineId;
            this.id = id;
            this.title = title;
            this.family = family;
            this.description = description;
            this.requiredFiles = Collections.unmodifiableList(new ArrayList<>(requiredFiles));
            this.stageDirectories = Collections.unmodifiableList(new ArrayList<>(stageDirectories));
            this.stageFiles = Collections.unmodifiableList(new ArrayList<>(stageFiles));
            this.libraryDirectory = libraryDirectory;
            this.primaryDataFile = primaryDataFile;
            this.baseGameDataFile = baseGameDataFile;
            this.modExtensions = Collections.unmodifiableList(new ArrayList<>(modExtensions));
        }

        static GameSpec parse(String engineId, JSONObject json) throws IOException {
            String id = json.optString("id", "");
            if (!id.matches("[a-z0-9][a-z0-9_-]{0,79}")) throw new IOException("Core plugin game ID is invalid.");
            String title = boundedText(json.optString("title", ""), 128, "game title");
            String family = boundedText(json.optString("family", ""), 128, "game family");
            String description = boundedText(json.optString("description", "User-supplied game data required."), 512,
                    "game description");
            List<String> required = readPathArray(json, "requiredFiles", true);
            List<String> directories = readPathArray(json, "stageDirectories", false);
            List<String> files = readPathArray(json, "stageFiles", false);
            if (directories.isEmpty() && files.isEmpty()) throw new IOException("Core plugin game has no staged data paths.");
            String libraryDirectory = json.optString("libraryDirectory", "").trim();
            if (libraryDirectory.isEmpty()) libraryDirectory = defaultLibraryDirectory(title, id);
            validateRelativePath(libraryDirectory, "libraryDirectory");
            for (String item : required) {
                if (!isStaged(item, directories, files)) {
                    throw new IOException("Required game data is not covered by the Core plugin staging rules: " + item);
                }
            }
            String primary = json.optString("primaryDataFile", required.get(0));
            validateRelativePath(primary, "primaryDataFile");
            if (!isStaged(primary, directories, files)) throw new IOException("Primary data file is outside the staging rules.");
            String base = json.optString("baseGameDataFile", "");
            if (!base.isEmpty()) {
                validateRelativePath(base, "baseGameDataFile");
                if (!isStaged(base, directories, files)) throw new IOException("Base-game data file is outside the staging rules.");
            }
            JSONArray modsJson = json.optJSONArray("modExtensions");
            List<String> mods = new ArrayList<>();
            if (modsJson != null) {
                if (modsJson.length() > 32) throw new IOException("Core plugin has too many mod extensions.");
                Set<String> unique = new LinkedHashSet<>();
                for (int i = 0; i < modsJson.length(); i++) {
                    String extension = modsJson.optString(i, "").toLowerCase(Locale.ROOT);
                    if (!extension.matches("[a-z0-9]{1,12}") || !unique.add(extension)) {
                        throw new IOException("Core plugin game has an invalid mod extension.");
                    }
                    mods.add(extension);
                }
            }
            return new GameSpec(engineId, id, title, family, description, required,
                    directories, files, libraryDirectory, primary, base, mods);
        }

        public GameDefinition toGameDefinition() {
            return new GameDefinition(id, title, family, engineId, description,
                    requiredFiles, modExtensions);
        }
    }
}
