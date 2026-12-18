package com.oagin.app.cores;

import android.content.Context;

import com.oagin.app.catalog.GameDefinition;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Declarative catalogue metadata for an installed Engine Core.
 *
 * Unlike oaginCorePlugin, this descriptor does not grant native launch permission. It allows
 * older/native-only Cores to describe their games in the launcher while the actual launch path
 * remains fail-closed until an APK adapter or ABI v1 plugin is available.
 */
public final class CoreCatalogDescriptor {
    public static final String MANIFEST_KEY = "oaginCatalog";
    public static final int SCHEMA_VERSION = 1;
    private static final int MAX_GAMES = 64;
    private static final int MAX_PATHS_PER_GAME = 128;

    public final String engineId;
    public final boolean explicit;
    public final List<GameSpec> games;

    private CoreCatalogDescriptor(String engineId, boolean explicit, List<GameSpec> games) {
        this.engineId = engineId;
        this.explicit = explicit;
        this.games = Collections.unmodifiableList(new ArrayList<>(games));
    }

    public static CoreCatalogDescriptor fromInstalled(Context context,
                                                       EngineCoreInstaller.InstalledCore installed) throws IOException {
        JSONObject manifest = CorePluginDescriptor.readInstalledRuntimeManifest(context, installed);
        if (manifest == null) return null;
        return fromRuntimeManifest(installed.engineId, manifest);
    }

    public static CoreCatalogDescriptor fromRuntimeManifest(String expectedEngineId,
                                                            JSONObject runtimeManifest) throws IOException {
        if (expectedEngineId == null || !expectedEngineId.matches("[a-z0-9][a-z0-9-]{0,79}")) {
            throw new IOException("Core catalogue engine ID is invalid.");
        }
        if (runtimeManifest == null) throw new IOException("Core runtime manifest is missing.");
        String runtimeEngineId = optionalString(runtimeManifest, "engineId");
        if (!runtimeEngineId.isEmpty() && !expectedEngineId.equals(runtimeEngineId)) {
            throw new IOException("Core catalogue engine ID does not match the runtime manifest.");
        }

        Object value = runtimeManifest.opt(MANIFEST_KEY);
        if (value == null || value == JSONObject.NULL) {
            // ABI v1 already declares its game metadata and staging layout in oaginCorePlugin.
            // Do not synthesize a second fallback folder from its engine display name.
            Object plugin = runtimeManifest.opt(CorePluginDescriptor.MANIFEST_KEY);
            if (plugin instanceof JSONObject) return null;
            return legacyFallback(expectedEngineId, runtimeManifest);
        }
        if (!(value instanceof JSONObject)) {
            throw new IOException("oaginCatalog must be a JSON object.");
        }

        JSONObject catalog = (JSONObject) value;
        if (catalog.optInt("schemaVersion", -1) != SCHEMA_VERSION) {
            throw new IOException("Unsupported oaginCatalog schema version.");
        }
        JSONArray gameJson = catalog.optJSONArray("games");
        if (gameJson == null || gameJson.length() == 0 || gameJson.length() > MAX_GAMES) {
            throw new IOException("oaginCatalog must declare 1 to " + MAX_GAMES + " games.");
        }

        List<GameSpec> games = new ArrayList<>();
        Set<String> ids = new LinkedHashSet<>();
        for (int i = 0; i < gameJson.length(); i++) {
            JSONObject item = gameJson.optJSONObject(i);
            if (item == null) throw new IOException("oaginCatalog contains an invalid game entry.");
            GameSpec game = GameSpec.parse(expectedEngineId, item);
            if (!ids.add(game.id)) throw new IOException("oaginCatalog contains duplicate game IDs: " + game.id);
            games.add(game);
        }
        return new CoreCatalogDescriptor(expectedEngineId, true, games);
    }

    /** Converts these metadata-only entries into normal library catalogue records. */
    public List<GameDefinition> gameDefinitions() {
        List<GameDefinition> result = new ArrayList<>();
        for (GameSpec game : games) result.add(game.toGameDefinition());
        return Collections.unmodifiableList(result);
    }

    /** Adds safe user-visible game folders and any declared staging parents to a caller's set. */
    void appendDirectories(List<String> result, Set<String> unique) throws IOException {
        for (GameSpec game : games) {
            CoreGameDirectoryProvisioner.addDirectory(result, unique, game.libraryDirectory);
            for (String directory : game.stageDirectories) {
                CoreGameDirectoryProvisioner.addDirectory(result, unique,
                        game.libraryDirectory + "/" + directory);
            }
            for (String file : game.stageFiles) {
                CoreGameDirectoryProvisioner.addParentDirectory(result, unique, game.libraryDirectory, file);
            }
            for (String file : game.requiredFiles) {
                CoreGameDirectoryProvisioner.addParentDirectory(result, unique, game.libraryDirectory, file);
            }
            for (String pattern : game.dataPatterns) {
                CoreGameDirectoryProvisioner.addParentDirectory(result, unique, game.libraryDirectory, pattern);
            }
        }
    }

    private static CoreCatalogDescriptor legacyFallback(String engineId, JSONObject manifest) throws IOException {
        // Compatibility path for already-installed legacy Cores. New Core builders should publish
        // an explicit oaginCatalog object, but old manifests still receive a useful catalogue entry.
        String fullName = firstNonEmpty(
                optionalString(manifest, "catalogGameTitle"),
                optionalString(manifest, "engineDisplayName"),
                optionalString(manifest, "displayName"),
                humanize(engineId));
        String title = cleanGameTitle(fullName);
        String family = firstNonEmpty(
                optionalString(manifest, "catalogFamily"),
                optionalString(manifest, "engineFamily"),
                familyFromDisplayName(fullName),
                "Engine Core");

        String id = firstNonEmpty(optionalString(manifest, "catalogGameId"), engineId);
        if (!id.matches("[a-z0-9][a-z0-9_-]{0,79}")) {
            throw new IOException("Legacy Core catalogue game ID is invalid.");
        }
        String libraryDirectory = optionalString(manifest, "catalogLibraryDirectory");
        if (libraryDirectory.isEmpty()) {
            JSONArray directories = manifest.optJSONArray("gameDataDirectories");
            if (directories != null && directories.length() > 0) {
                Object first = directories.opt(0);
                if (!(first instanceof String)) {
                    throw new IOException("Core gameDataDirectories entries must be relative path strings.");
                }
                libraryDirectory = (String) first;
            }
        }
        if (libraryDirectory.isEmpty()) {
            List<String> legacyDirectories = CoreGameDirectoryProvisioner.legacyDirectories(engineId);
            libraryDirectory = legacyDirectories.isEmpty() ? humanize(engineId) : legacyDirectories.get(0);
        }
        CorePluginDescriptor.validateRelativePath(libraryDirectory, "catalogLibraryDirectory");

        List<String> patterns = readPathArray(manifest, "catalogDataPatterns");
        if (patterns.isEmpty()) {
            addManifestPath(patterns, manifest, "linuxExecutableRelativePath");
            addManifestPath(patterns, manifest, "primaryDataFile");
            addManifestPath(patterns, manifest, "gameExecutableRelativePath");
            addManifestPath(patterns, manifest, "executableRelativePath");
            appendUnique(patterns, readPathArray(manifest, "requiredFiles"));
        }
        List<String> requiredFiles = readPathArray(manifest, "requiredFiles");
        List<String> stageDirectories = readPathArray(manifest, "catalogStageDirectories");
        List<String> stageFiles = readPathArray(manifest, "catalogStageFiles");
        List<String> mods = readExtensions(manifest, "catalogModExtensions");

        String description = optionalString(manifest, "catalogDescription");
        if (description.isEmpty()) {
            description = "Original game data is required. This entry was discovered from the installed "
                    + "Core manifest. A compatible launch adapter or Core Host ABI plugin is still required.";
        }
        GameSpec game = new GameSpec(engineId, id, boundedText(title, 128, "game title"),
                boundedText(family, 128, "game family"), boundedText(description, 512, "game description"),
                libraryDirectory, patterns, requiredFiles, stageDirectories, stageFiles, mods);
        return new CoreCatalogDescriptor(engineId, false, Collections.singletonList(game));
    }

    private static void addManifestPath(List<String> result, JSONObject manifest, String key) throws IOException {
        String path = optionalString(manifest, key);
        if (path.isEmpty()) return;
        CorePluginDescriptor.validateRelativePath(path, key);
        if (!containsIgnoreCase(result, path)) result.add(path);
    }

    private static List<String> readPathArray(JSONObject json, String key) throws IOException {
        JSONArray array = json.optJSONArray(key);
        if (array == null) return new ArrayList<>();
        if (array.length() > MAX_PATHS_PER_GAME) {
            throw new IOException("Core catalogue declares too many " + key + " entries.");
        }
        List<String> result = new ArrayList<>();
        Set<String> unique = new LinkedHashSet<>();
        for (int i = 0; i < array.length(); i++) {
            Object value = array.opt(i);
            if (!(value instanceof String)) throw new IOException("Core catalogue " + key + " entries must be strings.");
            String path = ((String) value).trim();
            CorePluginDescriptor.validateRelativePath(path, key);
            if (!unique.add(path.toLowerCase(Locale.ROOT))) {
                throw new IOException("Core catalogue contains a duplicate " + key + " path.");
            }
            result.add(path);
        }
        return result;
    }

    private static List<String> readExtensions(JSONObject json, String key) throws IOException {
        JSONArray array = json.optJSONArray(key);
        if (array == null) return Collections.emptyList();
        if (array.length() > 32) throw new IOException("Core catalogue declares too many mod extensions.");
        List<String> result = new ArrayList<>();
        Set<String> unique = new LinkedHashSet<>();
        for (int i = 0; i < array.length(); i++) {
            Object value = array.opt(i);
            if (!(value instanceof String)) throw new IOException("Core catalogue mod extensions must be strings.");
            String extension = ((String) value).trim().toLowerCase(Locale.ROOT);
            if (!extension.matches("[a-z0-9]{1,12}") || !unique.add(extension)) {
                throw new IOException("Core catalogue contains an invalid or duplicate mod extension.");
            }
            result.add(extension);
        }
        return result;
    }

    private static String optionalString(JSONObject json, String key) throws IOException {
        Object value = json.opt(key);
        if (value == null || value == JSONObject.NULL) return "";
        if (!(value instanceof String)) throw new IOException("Core catalogue field " + key + " must be a string.");
        String result = ((String) value).trim();
        if (result.length() > 2048) throw new IOException("Core catalogue field " + key + " is too long.");
        for (int i = 0; i < result.length(); i++) {
            if (Character.isISOControl(result.charAt(i))) {
                throw new IOException("Core catalogue field " + key + " contains control characters.");
            }
        }
        return result;
    }

    private static String boundedText(String value, int maxLength, String label) throws IOException {
        if (value == null) value = "";
        value = value.trim();
        if (value.isEmpty() || value.length() > maxLength) {
            throw new IOException("Core catalogue " + label + " is empty or too long.");
        }
        for (int i = 0; i < value.length(); i++) {
            if (Character.isISOControl(value.charAt(i))) {
                throw new IOException("Core catalogue " + label + " contains control characters.");
            }
        }
        return value;
    }

    private static String firstNonEmpty(String... values) {
        if (values == null) return "";
        for (String value : values) if (value != null && !value.trim().isEmpty()) return value.trim();
        return "";
    }

    private static String cleanGameTitle(String value) {
        String title = value == null ? "" : value.trim();
        int details = title.indexOf(" (");
        if (details > 0 && title.endsWith(")")) title = title.substring(0, details).trim();
        return title;
    }

    private static String familyFromDisplayName(String value) {
        if (value == null) return "";
        int start = value.indexOf('(');
        int end = value.lastIndexOf(')');
        if (start < 0 || end <= start) return "";
        String details = value.substring(start + 1, end).trim();
        int slash = details.lastIndexOf('/');
        return slash >= 0 ? details.substring(slash + 1).trim() : details;
    }

    private static String humanize(String engineId) {
        String[] parts = engineId.replace('_', '-').split("-");
        StringBuilder result = new StringBuilder();
        for (String part : parts) {
            if (part.isEmpty()) continue;
            if (result.length() > 0) result.append(' ');
            result.append(Character.toUpperCase(part.charAt(0)));
            if (part.length() > 1) result.append(part.substring(1));
        }
        return result.length() == 0 ? "Game Data" : result.toString();
    }

    private static String safeDirectoryName(String title, String id) {
        StringBuilder result = new StringBuilder();
        for (int i = 0; i < title.length(); i++) {
            char value = title.charAt(i);
            result.append(value == '/' || value == '\\' || value == ':' ? '-' : value);
        }
        String name = result.toString().trim();
        return name.isEmpty() ? id : name;
    }

    private static boolean containsIgnoreCase(List<String> values, String candidate) {
        for (String value : values) if (value.equalsIgnoreCase(candidate)) return true;
        return false;
    }

    private static void appendUnique(List<String> target, List<String> values) {
        for (String value : values) if (!containsIgnoreCase(target, value)) target.add(value);
    }

    public static final class GameSpec {
        public final String engineId;
        public final String id;
        public final String title;
        public final String family;
        public final String description;
        public final String libraryDirectory;
        public final List<String> dataPatterns;
        public final List<String> requiredFiles;
        public final List<String> stageDirectories;
        public final List<String> stageFiles;
        public final List<String> modExtensions;

        private GameSpec(String engineId, String id, String title, String family, String description,
                         String libraryDirectory, List<String> dataPatterns, List<String> requiredFiles,
                         List<String> stageDirectories, List<String> stageFiles, List<String> modExtensions) {
            this.engineId = engineId;
            this.id = id;
            this.title = title;
            this.family = family;
            this.description = description;
            this.libraryDirectory = libraryDirectory;
            this.dataPatterns = Collections.unmodifiableList(new ArrayList<>(dataPatterns));
            this.requiredFiles = Collections.unmodifiableList(new ArrayList<>(requiredFiles));
            this.stageDirectories = Collections.unmodifiableList(new ArrayList<>(stageDirectories));
            this.stageFiles = Collections.unmodifiableList(new ArrayList<>(stageFiles));
            this.modExtensions = Collections.unmodifiableList(new ArrayList<>(modExtensions));
        }

        static GameSpec parse(String engineId, JSONObject json) throws IOException {
            String id = optionalString(json, "id");
            if (!id.matches("[a-z0-9][a-z0-9_-]{0,79}")) {
                throw new IOException("Core catalogue game ID is invalid.");
            }
            String title = boundedText(optionalString(json, "title"), 128, "game title");
            String family = boundedText(optionalString(json, "family"), 128, "game family");
            String description = optionalString(json, "description");
            if (description.isEmpty()) description = "Original game data is required.";
            description = boundedText(description, 512, "game description");

            List<String> required = readPathArray(json, "requiredFiles");
            List<String> directories = readPathArray(json, "stageDirectories");
            List<String> files = readPathArray(json, "stageFiles");
            List<String> patterns = readPathArray(json, "dataPatterns");
            if (patterns.isEmpty()) patterns.addAll(required);
            appendUnique(patterns, files);

            String libraryDirectory = optionalString(json, "libraryDirectory");
            if (libraryDirectory.isEmpty()) libraryDirectory = safeDirectoryName(title, id);
            CorePluginDescriptor.validateRelativePath(libraryDirectory, "catalog libraryDirectory");

            List<String> mods = readExtensions(json, "modExtensions");
            return new GameSpec(engineId, id, title, family, description, libraryDirectory,
                    patterns, required, directories, files, mods);
        }

        public GameDefinition toGameDefinition() {
            return new GameDefinition(id, title, family, engineId, description, dataPatterns, modExtensions);
        }
    }
}
