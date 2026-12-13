package com.oagin.app.mods;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineRegistry;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Portable OAgin profile manifest codec. The manifest contains configuration only;
 * SAF URIs and original game/mod assets are intentionally never exported.
 */
public final class ModProfileManifest {
    public static final String FORMAT = "oagin-mod-profile";
    public static final int VERSION = 1;
    public static final int MAX_CHARS = 1_000_000;
    public static final int MAX_MODS = 256;
    private static final long MAX_RECORDED_FILE_BYTES = 4L * 1024L * 1024L * 1024L;

    private ModProfileManifest() { }

    public static String exportProfile(JSONObject profile) throws JSONException {
        if (profile == null) throw new JSONException("The selected profile no longer exists.");
        GameDefinition game = GameCatalog.byId(profile.optString("gameId", ""));
        String engineId = profile.optString("engineId", game == null ? "" : game.engineId);
        EngineAdapter engine = EngineRegistry.get(engineId);
        if (game == null || engine == null || !game.supportsEngine(engineId) || !engine.supportsGame(game.id)) {
            throw new JSONException("The profile references an unsupported game or engine.");
        }

        JSONObject document = new JSONObject();
        document.put("format", FORMAT);
        document.put("version", VERSION);
        document.put("exportedAt", System.currentTimeMillis());
        document.put("sourceReferencesIncluded", false);
        document.put("gameId", game.id);
        document.put("engineId", engineId);
        document.put("profileName", cleanProfileName(profile.optString("name", "Default")));

        JSONArray sourceMods = profile.optJSONArray("mods");
        if (sourceMods == null) sourceMods = new JSONArray();
        if (sourceMods.length() > MAX_MODS) throw new JSONException("The profile contains too many add-ons to export.");
        List<JSONObject> ordered = new ArrayList<>();
        for (int i = 0; i < sourceMods.length(); i++) {
            JSONObject mod = sourceMods.optJSONObject(i);
            if (mod == null) throw new JSONException("The profile contains an invalid add-on entry.");
            ordered.add(mod);
        }
        Collections.sort(ordered, Comparator.comparingInt(o -> o.optInt("loadOrder", Integer.MAX_VALUE)));

        JSONArray exportedMods = new JSONArray();
        Set<Integer> seenOrders = new HashSet<>();
        for (int i = 0; i < ordered.size(); i++) {
            JSONObject source = ordered.get(i);
            String name = requiredString(source, "name").trim();
            String extension = ModFileInspector.extensionOf(name);
            int oldOrder = requiredInteger(source, "loadOrder", 0, MAX_MODS - 1);
            if (!portableFileName(name) || name.length() > 240 || extension.isEmpty()
                    || !engine.supportsModExtension(extension) || !seenOrders.add(oldOrder)) {
                throw new JSONException("A profile add-on has invalid filename, engine format or order metadata.");
            }
            long size = optionalLong(source, "sizeBytes", -1L);
            if (size < -1L || size > MAX_RECORDED_FILE_BYTES) {
                throw new JSONException("A profile add-on has an invalid size value.");
            }
            JSONObject mod = new JSONObject();
            mod.put("name", name);
            mod.put("extension", extension);
            mod.put("format", boundedText(optionalString(source, "format", extension.toUpperCase(Locale.ROOT)), 32));
            mod.put("enabled", optionalBoolean(source, "enabled", true));
            mod.put("loadOrder", i);
            mod.put("sizeBytes", size);
            exportedMods.put(mod);
        }
        document.put("mods", exportedMods);
        String result = document.toString(2);
        if (result.length() > MAX_CHARS) throw new JSONException("The exported profile is too large.");
        return result;
    }

    /** Parses and validates untrusted JSON, returning a normalized manifest. */
    public static JSONObject parseAndValidate(String serialized) throws JSONException {
        if (serialized == null || serialized.trim().isEmpty() || serialized.length() > MAX_CHARS) {
            throw new JSONException("The profile file is empty or exceeds the 1 MB import limit.");
        }
        validateJsonComplexity(serialized);
        JSONObject input = new JSONObject(serialized);
        if (!FORMAT.equals(requiredString(input, "format"))) throw new JSONException("This is not an OAgin mod profile file.");
        if (requiredInteger(input, "version", 1, Integer.MAX_VALUE) != VERSION) {
            throw new JSONException("This OAgin profile format version is not supported.");
        }
        Object sourceMarker = input.opt("sourceReferencesIncluded");
        if (!(sourceMarker instanceof Boolean) || ((Boolean) sourceMarker)) {
            throw new JSONException("The profile manifest must explicitly declare that it contains no source references.");
        }

        String gameId = requiredString(input, "gameId");
        String engineId = requiredString(input, "engineId");
        GameDefinition game = GameCatalog.byId(gameId);
        EngineAdapter engine = EngineRegistry.get(engineId);
        if (game == null || engine == null || !game.supportsEngine(engineId) || !engine.supportsGame(gameId)) {
            throw new JSONException("The profile refers to a game or engine not supported by this OAgin version.");
        }

        Object modsValue = input.opt("mods");
        if (!(modsValue instanceof JSONArray)) throw new JSONException("The profile add-on list is missing or invalid.");
        JSONArray incoming = (JSONArray) modsValue;
        if (incoming.length() > MAX_MODS) throw new JSONException("The profile contains more than 256 add-ons.");

        List<JSONObject> ordered = new ArrayList<>();
        Set<Integer> seenOrders = new HashSet<>();
        for (int i = 0; i < incoming.length(); i++) {
            JSONObject item = incoming.optJSONObject(i);
            if (item == null) throw new JSONException("The profile contains an invalid add-on entry.");
            String name = requiredString(item, "name").trim();
            String extension = requiredString(item, "extension").trim().toLowerCase(Locale.ROOT);
            int order = requiredInteger(item, "loadOrder", 0, MAX_MODS - 1);
            if (!portableFileName(name) || name.length() > 240 || extension.isEmpty()
                    || !extension.matches("[a-z0-9]{1,12}")
                    || !extension.equals(ModFileInspector.extensionOf(name))
                    || !engine.supportsModExtension(extension)) {
                throw new JSONException("The profile contains an invalid filename or extension.");
            }
            if (order < 0 || order >= MAX_MODS || !seenOrders.add(order)) {
                throw new JSONException("The profile contains a duplicate or invalid load order.");
            }
            long size = optionalLong(item, "sizeBytes", -1L);
            if (size < -1L || size > MAX_RECORDED_FILE_BYTES) {
                throw new JSONException("The profile contains an invalid add-on size value.");
            }
            optionalBoolean(item, "enabled", true);
            optionalString(item, "format", extension.toUpperCase(Locale.ROOT));
            ordered.add(item);
        }
        Collections.sort(ordered, Comparator.comparingInt(o -> o.optInt("loadOrder", 0)));

        JSONArray normalizedMods = new JSONArray();
        for (int i = 0; i < ordered.size(); i++) {
            JSONObject item = ordered.get(i);
            String name = item.optString("name").trim();
            String extension = item.optString("extension").toLowerCase(Locale.ROOT);
            JSONObject mod = new JSONObject();
            mod.put("name", name);
            mod.put("extension", extension);
            mod.put("format", boundedText(optionalString(item, "format", extension.toUpperCase(Locale.ROOT)), 32));
            mod.put("enabled", optionalBoolean(item, "enabled", true));
            mod.put("loadOrder", i);
            mod.put("sizeBytes", optionalLong(item, "sizeBytes", -1L));
            normalizedMods.put(mod);
        }

        JSONObject normalized = new JSONObject();
        normalized.put("format", FORMAT);
        normalized.put("version", VERSION);
        normalized.put("sourceReferencesIncluded", false);
        normalized.put("gameId", gameId);
        normalized.put("engineId", engineId);
        normalized.put("profileName", cleanProfileName(optionalString(input, "profileName", "Imported profile")));
        normalized.put("mods", normalizedMods);
        return normalized;
    }

    /** Bounds parser work before JSONObject sees untrusted input. Braces inside JSON strings are ignored. */
    private static void validateJsonComplexity(String value) throws JSONException {
        final int maxDepth = 32;
        final int maxContainers = 1024;
        char[] stack = new char[maxDepth];
        int depth = 0;
        int containers = 0;
        boolean inString = false;
        boolean escaped = false;
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (inString) {
                if (escaped) escaped = false;
                else if (ch == '\\') escaped = true;
                else if (ch == '"') inString = false;
                continue;
            }
            if (ch == '"') {
                inString = true;
            } else if (ch == '{' || ch == '[') {
                if (++containers > maxContainers) throw new JSONException("The profile JSON contains too many nested containers.");
                if (depth >= maxDepth) throw new JSONException("The profile JSON nesting depth exceeds the safety limit.");
                stack[depth++] = ch;
            } else if (ch == '}' || ch == ']') {
                if (depth == 0) throw new JSONException("The profile JSON structure is malformed.");
                char open = stack[--depth];
                if ((ch == '}' && open != '{') || (ch == ']' && open != '[')) {
                    throw new JSONException("The profile JSON structure is malformed.");
                }
            }
        }
        if (inString || depth != 0) throw new JSONException("The profile JSON structure is incomplete.");
    }

    private static String requiredString(JSONObject object, String key) throws JSONException {
        Object value = object.opt(key);
        if (!(value instanceof String) || ((String) value).trim().isEmpty()) {
            throw new JSONException("The profile field '" + key + "' must be a non-empty string.");
        }
        return (String) value;
    }

    private static String optionalString(JSONObject object, String key, String fallback) throws JSONException {
        Object value = object.opt(key);
        if (value == null) return fallback;
        if (!(value instanceof String)) throw new JSONException("The profile field '" + key + "' must be a string.");
        return (String) value;
    }

    private static int requiredInteger(JSONObject object, String key, int min, int max) throws JSONException {
        long value = requiredLongNumber(object, key);
        if (value < min || value > max) throw new JSONException("The profile field '" + key + "' is outside the allowed range.");
        return (int) value;
    }

    private static long optionalLong(JSONObject object, String key, long fallback) throws JSONException {
        Object value = object.opt(key);
        if (value == null) return fallback;
        if (!(value instanceof Number)) throw new JSONException("The profile field '" + key + "' must be an integer.");
        return exactLong((Number) value, key);
    }

    private static long requiredLongNumber(JSONObject object, String key) throws JSONException {
        Object value = object.opt(key);
        if (!(value instanceof Number)) throw new JSONException("The profile field '" + key + "' must be an integer.");
        return exactLong((Number) value, key);
    }

    private static long exactLong(Number number, String key) throws JSONException {
        double doubleValue = number.doubleValue();
        long longValue = number.longValue();
        if (!Double.isFinite(doubleValue) || doubleValue != (double) longValue) {
            throw new JSONException("The profile field '" + key + "' must be an exact integer.");
        }
        return longValue;
    }

    private static boolean optionalBoolean(JSONObject object, String key, boolean fallback) throws JSONException {
        Object value = object.opt(key);
        if (value == null) return fallback;
        if (!(value instanceof Boolean)) throw new JSONException("The profile field '" + key + "' must be a boolean.");
        return (Boolean) value;
    }

    private static String cleanProfileName(String value) throws JSONException {
        String clean = value == null ? "" : value.trim();
        if (clean.isEmpty()) clean = "Default";
        for (int i = 0; i < clean.length(); i++) {
            if (Character.isISOControl(clean.charAt(i))) throw new JSONException("The profile name contains control characters.");
        }
        return clean.length() > 48 ? clean.substring(0, 48) : clean;
    }

    private static String boundedText(String value, int max) {
        if (value == null) return "";
        String clean = value.trim();
        StringBuilder safe = new StringBuilder();
        for (int i = 0; i < clean.length() && safe.length() < max; i++) {
            char ch = clean.charAt(i);
            if (!Character.isISOControl(ch)) safe.append(ch);
        }
        return safe.toString();
    }

    private static boolean portableFileName(String name) {
        if (name == null || name.trim().isEmpty() || name.equals(".") || name.equals("..")) return false;
        if (name.indexOf('/') >= 0 || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0 || name.indexOf('\0') >= 0) return false;
        for (int i = 0; i < name.length(); i++) if (Character.isISOControl(name.charAt(i))) return false;
        return true;
    }
}
