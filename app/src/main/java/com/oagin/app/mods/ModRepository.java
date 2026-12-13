package com.oagin.app.mods;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineRegistry;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.UUID;
import java.util.Locale;

/** Local mod profiles. Original mod files remain in their source locations. */
public final class ModRepository {
    private static final String PREFS = "oagin_mods";
    private static final String KEY = "profiles";
    private static final int MAX_MODS_PER_PROFILE = 256;
    private final SharedPreferences prefs;
    public ModRepository(Context context) { prefs = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE); }

    public JSONArray profiles() {
        try { return new JSONArray(prefs.getString(KEY, "[]")); }
        catch (JSONException e) { return new JSONArray(); }
    }
    private void save(JSONArray profiles) { prefs.edit().putString(KEY, profiles.toString()).apply(); }

    public JSONObject createProfile(String gameId, String name) throws JSONException {
        return createProfile(gameId, name, null);
    }

    public JSONObject createProfile(String gameId, String name, String engineId) throws JSONException {
        GameDefinition game = GameCatalog.byId(gameId);
        if (game == null) throw new JSONException("A supported game ID is required.");
        String effectiveEngineId = engineId == null || engineId.trim().isEmpty() ? game.engineId : engineId.trim();
        EngineAdapter selectedEngine = EngineRegistry.get(effectiveEngineId);
        if (selectedEngine == null || !game.supportsEngine(effectiveEngineId) || !selectedEngine.supportsGame(game.id)) {
            throw new JSONException("The selected engine is not registered for this game.");
        }
        String safeName = name == null ? "" : name.trim();
        if (safeName.isEmpty()) safeName = "Default";
        if (safeName.length() > 48) safeName = safeName.substring(0, 48);
        JSONArray all = profiles();
        JSONObject profile = new JSONObject();
        profile.put("id", UUID.randomUUID().toString());
        profile.put("schemaVersion", 3);
        profile.put("gameId", game.id);
        profile.put("engineId", effectiveEngineId);
        profile.put("name", safeName);
        profile.put("createdAt", System.currentTimeMillis());
        profile.put("mods", new JSONArray());
        all.put(profile);
        save(all);
        return profile;
    }

    /** Compatibility overload for older callers; new imports should include an inspection result. */
    public boolean addMod(String profileId, String name, Uri uri) throws JSONException {
        return addMod(profileId, name, uri, null);
    }

    public boolean addMod(String profileId, String name, Uri uri, ModFileInspector.Inspection inspection) throws JSONException {
        if (profileId == null || uri == null || name == null || name.trim().isEmpty()) return false;
        JSONArray all = profiles();
        JSONObject profile = find(all, profileId);
        if (profile == null) return false;
        JSONArray mods = profile.optJSONArray("mods");
        if (mods == null) mods = new JSONArray();
        if (mods.length() >= MAX_MODS_PER_PROFILE) return false;
        String uriValue = uri.toString();
        for (int i = 0; i < mods.length(); i++) {
            JSONObject existing = mods.optJSONObject(i);
            if (existing != null && uriValue.equals(existing.optString("uri"))) return false;
        }
        String extension = ModFileInspector.extensionOf(name);
        JSONObject mod = new JSONObject();
        mod.put("id", UUID.randomUUID().toString());
        mod.put("name", name.trim());
        mod.put("uri", uriValue);
        mod.put("extension", extension);
        mod.put("enabled", true);
        mod.put("loadOrder", mods.length());
        mod.put("addedAt", System.currentTimeMillis());
        if (inspection != null) {
            mod.put("format", inspection.format);
            mod.put("validation", inspection.state.name());
            mod.put("validationMessage", inspection.message);
            mod.put("sizeBytes", inspection.sizeBytes);
        } else {
            mod.put("format", extension.toUpperCase(java.util.Locale.ROOT));
            mod.put("validation", "NOT_CHECKED");
            mod.put("validationMessage", "File format was not inspected.");
            mod.put("sizeBytes", -1);
        }
        mods.put(mod);
        profile.put("mods", mods);
        save(all);
        return true;
    }

    /**
     * Exports a portable profile manifest. Source URIs are deliberately omitted because
     * SAF document URIs are private to a device/provider and are not portable backups.
     */
    public String exportProfile(String profileId) throws JSONException {
        return ModProfileManifest.exportProfile(profile(profileId));
    }

    /**
     * Imports an untrusted portable manifest as an unlinked profile. Every source must
     * be explicitly reselected by the user; URI strings from another device are never trusted.
     */
    public JSONObject importProfile(String serialized) throws JSONException {
        JSONObject document = ModProfileManifest.parseAndValidate(serialized);
        String gameId = document.getString("gameId");
        String engineId = document.getString("engineId");
        String profileName = document.getString("profileName");
        JSONArray incoming = document.getJSONArray("mods");

        JSONArray mods = new JSONArray();
        for (int i = 0; i < incoming.length(); i++) {
            JSONObject item = incoming.getJSONObject(i);
            String name = item.getString("name");
            String extension = item.getString("extension");
            JSONObject mod = new JSONObject();
            mod.put("id", UUID.randomUUID().toString());
            mod.put("name", name);
            mod.put("uri", "");
            mod.put("extension", extension);
            mod.put("enabled", item.optBoolean("enabled", true));
            mod.put("loadOrder", i);
            mod.put("addedAt", System.currentTimeMillis());
            mod.put("format", item.optString("format", extension.toUpperCase(Locale.ROOT)));
            mod.put("validation", "NOT_CHECKED");
            mod.put("validationMessage", "Source file must be linked again on this device.");
            mod.put("sizeBytes", item.optLong("sizeBytes", -1L));
            mods.put(mod);
        }

        String importedName = profileName + " (Imported)";
        if (importedName.length() > 48) importedName = profileName.substring(0, Math.min(profileName.length(), 37)) + " (Imported)";
        JSONObject imported = new JSONObject();
        imported.put("id", UUID.randomUUID().toString());
        imported.put("schemaVersion", 3);
        imported.put("gameId", gameId);
        imported.put("engineId", engineId);
        imported.put("name", importedName);
        imported.put("createdAt", System.currentTimeMillis());
        imported.put("importedAt", System.currentTimeMillis());
        imported.put("mods", mods);
        JSONArray all = profiles();
        all.put(imported);
        save(all);
        return imported;
    }

    /** Links a manifest placeholder to a user-selected local file after re-inspection. */
    public boolean linkModSource(String profileId, String modId, Uri uri,
                                 ModFileInspector.Inspection inspection) throws JSONException {
        if (profileId == null || modId == null || uri == null || inspection == null || !inspection.isAccepted()) return false;
        JSONArray all = profiles();
        JSONObject profile = find(all, profileId);
        if (profile == null) return false;
        JSONArray mods = profile.optJSONArray("mods");
        if (mods == null) return false;
        String actualName = inspection.fileName == null ? "" : inspection.fileName.trim();
        String actualExtension = ModFileInspector.extensionOf(actualName);
        if (!isSafeLeafName(actualName) || actualExtension.isEmpty()) return false;
        for (int i = 0; i < mods.length(); i++) {
            JSONObject existing = mods.optJSONObject(i);
            if (existing == null) continue;
            if (!modId.equals(existing.optString("id"))) {
                if (uri.toString().equals(existing.optString("uri"))) return false;
                continue;
            }
            if (!existing.optString("extension").equalsIgnoreCase(actualExtension)) return false;
            long recordedSize = existing.optLong("sizeBytes", -1L);
            if (recordedSize >= 0 && inspection.sizeBytes >= 0 && recordedSize != inspection.sizeBytes) return false;
            existing.put("name", actualName);
            existing.put("uri", uri.toString());
            existing.put("format", inspection.format);
            existing.put("validation", inspection.state.name());
            existing.put("validationMessage", inspection.message);
            existing.put("sizeBytes", inspection.sizeBytes);
            profile.put("mods", mods);
            save(all);
            return true;
        }
        return false;
    }

    public void setProfileEngine(String profileId, String engineId) throws JSONException {
        if (profileId == null || engineId == null || engineId.trim().isEmpty()) return;
        JSONArray all = profiles();
        JSONObject profile = find(all, profileId);
        if (profile == null) return;
        GameDefinition game = GameCatalog.byId(profile.optString("gameId", ""));
        EngineAdapter engine = EngineRegistry.get(engineId.trim());
        if (game == null || engine == null || !game.supportsEngine(engineId.trim()) || !engine.supportsGame(game.id)) {
            throw new JSONException("The selected engine is not supported for this profile's game.");
        }
        profile.put("engineId", engineId.trim());
        save(all);
    }

    public void setEnabled(String profileId, String modId, boolean enabled) throws JSONException {
        updateMod(profileId, modId, (mod) -> mod.put("enabled", enabled));
    }
    public void move(String profileId, String modId, int delta) throws JSONException {
        JSONArray all = profiles(); JSONObject profile = find(all, profileId);
        if (profile == null) return;
        JSONArray mods = profile.optJSONArray("mods"); if (mods == null) return;
        int index = -1;
        for (int i = 0; i < mods.length(); i++) if (modId.equals(mods.getJSONObject(i).optString("id"))) { index = i; break; }
        int target = index + delta;
        if (index < 0 || target < 0 || target >= mods.length()) return;
        Object a = mods.get(index), b = mods.get(target);
        mods.put(index, b); mods.put(target, a);
        normalizeLoadOrder(mods);
        profile.put("mods", mods); save(all);
    }
    public void removeMod(String profileId, String modId) throws JSONException {
        JSONArray all = profiles(); JSONObject profile = find(all, profileId);
        if (profile == null) return;
        JSONArray old = profile.optJSONArray("mods"); JSONArray next = new JSONArray();
        if (old != null) for (int i = 0; i < old.length(); i++) {
            JSONObject mod = old.getJSONObject(i);
            if (!modId.equals(mod.optString("id"))) next.put(mod);
        }
        normalizeLoadOrder(next);
        profile.put("mods", next); save(all);
    }
    public void deleteProfile(String profileId) throws JSONException {
        JSONArray all = profiles(); JSONArray next = new JSONArray();
        for (int i = 0; i < all.length(); i++) {
            JSONObject p = all.getJSONObject(i);
            if (!profileId.equals(p.optString("id"))) next.put(p);
        }
        save(next);
    }
    private static boolean isSafeLeafName(String name) {
        if (name == null || name.isEmpty() || name.equals(".") || name.equals("..") || name.length() > 240) return false;
        for (int i = 0; i < name.length(); i++) {
            char ch = name.charAt(i);
            if (ch == '/' || ch == '\\' || ch == ':' || ch == '\0' || Character.isISOControl(ch)) return false;
        }
        return true;
    }
    private interface ModEdit { void apply(JSONObject mod) throws JSONException; }
    private void updateMod(String profileId, String modId, ModEdit edit) throws JSONException {
        JSONArray all = profiles(); JSONObject profile = find(all, profileId);
        if (profile == null) return;
        JSONArray mods = profile.optJSONArray("mods"); if (mods == null) return;
        for (int i = 0; i < mods.length(); i++) {
            JSONObject mod = mods.getJSONObject(i);
            if (modId.equals(mod.optString("id"))) { edit.apply(mod); break; }
        }
        profile.put("mods", mods); save(all);
    }
    public JSONObject profile(String id) { return find(profiles(), id); }
    public JSONArray profilesForGame(String gameId) {
        JSONArray all = profiles(), filtered = new JSONArray();
        for (int i = 0; i < all.length(); i++) {
            JSONObject p = all.optJSONObject(i);
            if (p != null && gameId.equals(p.optString("gameId"))) filtered.put(p);
        }
        return filtered;
    }
    private static void normalizeLoadOrder(JSONArray mods) throws JSONException {
        for (int i = 0; i < mods.length(); i++) {
            JSONObject mod = mods.optJSONObject(i);
            if (mod != null) mod.put("loadOrder", i);
        }
    }
    private static JSONObject find(JSONArray all, String id) {
        if (id == null) return null;
        for (int i = 0; i < all.length(); i++) {
            JSONObject p = all.optJSONObject(i);
            if (p != null && id.equals(p.optString("id"))) return p;
        }
        return null;
    }
}
