package com.oagin.app.mods;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

public class ModProfileManifestTest {
    @Test public void exportOmitsPrivateSourceUrisAndSortsLoadOrder() throws Exception {
        JSONObject profile = profile("doom2", "gzdoom");
        JSONArray mods = new JSONArray();
        mods.put(mod("later.pk3", "content://private/provider/2", 1, true));
        mods.put(mod("base.wad", "content://private/provider/1", 0, false));
        profile.put("mods", mods);

        String exported = ModProfileManifest.exportProfile(profile);
        JSONObject document = new JSONObject(exported);
        JSONArray exportedMods = document.getJSONArray("mods");
        assertEquals("base.wad", exportedMods.getJSONObject(0).getString("name"));
        assertEquals("later.pk3", exportedMods.getJSONObject(1).getString("name"));
        assertFalse(exported.contains("content://"));
        assertFalse(exportedMods.getJSONObject(0).has("uri"));
        assertFalse(document.getBoolean("sourceReferencesIncluded"));
    }

    @Test public void roundTripPreservesEngineEnabledStateAndOrder() throws Exception {
        JSONObject profile = profile("doom2", "gzdoom");
        JSONArray mods = new JSONArray();
        mods.put(mod("second.pk3", "content://one", 1, false));
        mods.put(mod("first.wad", "content://two", 0, true));
        profile.put("mods", mods);

        JSONObject restored = ModProfileManifest.parseAndValidate(ModProfileManifest.exportProfile(profile));
        assertEquals("doom2", restored.getString("gameId"));
        assertEquals("gzdoom", restored.getString("engineId"));
        JSONArray resultMods = restored.getJSONArray("mods");
        assertEquals("first.wad", resultMods.getJSONObject(0).getString("name"));
        assertTrue(resultMods.getJSONObject(0).getBoolean("enabled"));
        assertEquals("second.pk3", resultMods.getJSONObject(1).getString("name"));
        assertFalse(resultMods.getJSONObject(1).getBoolean("enabled"));
    }

    @Test public void rejectsEngineThatDoesNotSupportSelectedGame() throws Exception {
        JSONObject profile = profile("quake4", "gzdoom");
        try {
            ModProfileManifest.exportProfile(profile);
            throw new AssertionError("Expected invalid game/engine pair to fail.");
        } catch (JSONException expected) {
            assertTrue(expected.getMessage().contains("unsupported game or engine"));
        }
    }

    @Test public void rejectsManifestContainingSourceUris() throws Exception {
        JSONObject document = minimalManifest();
        document.put("sourceReferencesIncluded", true);
        assertRejected(document.toString(), "source references");

        JSONObject textMarker = minimalManifest();
        textMarker.put("sourceReferencesIncluded", "false");
        assertRejected(textMarker.toString(), "explicitly declare");
    }

    @Test public void rejectsTraversalFilenameAndExtensionMismatch() throws Exception {
        JSONObject traversal = minimalManifest();
        traversal.getJSONArray("mods").getJSONObject(0).put("name", "../payload.pk3");
        assertRejected(traversal.toString(), "filename");

        JSONObject mismatch = minimalManifest();
        mismatch.getJSONArray("mods").getJSONObject(0).put("name", "archive.pk4");
        assertRejected(mismatch.toString(), "filename");
    }

    @Test public void rejectsDuplicateLoadOrderAndUnsupportedFormatVersion() throws Exception {
        JSONObject duplicate = minimalManifest();
        JSONObject next = new JSONObject(duplicate.getJSONArray("mods").getJSONObject(0).toString());
        next.put("name", "other.pk3");
        duplicate.getJSONArray("mods").put(next);
        assertRejected(duplicate.toString(), "load order");

        JSONObject unsupported = minimalManifest();
        unsupported.put("version", 999);
        assertRejected(unsupported.toString(), "version");
    }


    @Test public void ignoresAnyInjectedUriEvenWhenManifestFlagIsFalse() throws Exception {
        JSONObject document = minimalManifest();
        document.getJSONArray("mods").getJSONObject(0).put("uri", "content://attacker/private");
        JSONObject parsed = ModProfileManifest.parseAndValidate(document.toString());
        assertFalse(parsed.getJSONArray("mods").getJSONObject(0).has("uri"));
    }

    @Test public void rejectsRecordedFileSizeAboveStagingCeiling() throws Exception {
        JSONObject document = minimalManifest();
        document.getJSONArray("mods").getJSONObject(0).put("sizeBytes", 4L * 1024L * 1024L * 1024L + 1L);
        assertRejected(document.toString(), "size");
    }

    @Test public void rejectsModExtensionNotDeclaredBySelectedEngine() throws Exception {
        JSONObject document = minimalManifest();
        JSONObject mod = document.getJSONArray("mods").getJSONObject(0);
        mod.put("name", "not-a-doom-package.exe");
        mod.put("extension", "exe");
        assertRejected(document.toString(), "filename");
    }

    @Test public void rejectsWrongTypesForEnabledAndRequiredOrder() throws Exception {
        JSONObject enabled = minimalManifest();
        enabled.getJSONArray("mods").getJSONObject(0).put("enabled", "false");
        assertRejected(enabled.toString(), "boolean");

        JSONObject order = minimalManifest();
        order.getJSONArray("mods").getJSONObject(0).put("loadOrder", 0.5);
        assertRejected(order.toString(), "integer");
    }

    @Test public void rejectsMissingOrNonArrayModList() throws Exception {
        JSONObject missing = minimalManifest();
        missing.remove("mods");
        assertRejected(missing.toString(), "add-on list");

        JSONObject wrongType = minimalManifest();
        wrongType.put("mods", "none");
        assertRejected(wrongType.toString(), "add-on list");
    }

    @Test public void rejectsStringSizeAndNonStringGameIdentity() throws Exception {
        JSONObject size = minimalManifest();
        size.getJSONArray("mods").getJSONObject(0).put("sizeBytes", "100");
        assertRejected(size.toString(), "integer");

        JSONObject game = minimalManifest();
        game.put("gameId", 2);
        assertRejected(game.toString(), "gameId");
    }


    @Test public void rejectsExcessivelyNestedJsonBeforeParsing() throws Exception {
        StringBuilder nested = new StringBuilder();
        for (int i = 0; i < 40; i++) nested.append('[');
        nested.append('0');
        for (int i = 0; i < 40; i++) nested.append(']');
        assertRejected(nested.toString(), "nesting depth");
    }

    @Test public void rejectsOversizedManifest() {
        try {
            ModProfileManifest.parseAndValidate(repeat('x', ModProfileManifest.MAX_CHARS + 1));
            throw new AssertionError("Expected oversized manifest to fail.");
        } catch (JSONException expected) {
            assertTrue(expected.getMessage().contains("1 MB"));
        }
    }

    private static void assertRejected(String json, String fragment) throws Exception {
        try {
            ModProfileManifest.parseAndValidate(json);
            throw new AssertionError("Expected malformed profile to fail.");
        } catch (JSONException expected) {
            assertNotNull(expected.getMessage());
            assertTrue("Unexpected rejection message: " + expected.getMessage(),
                    expected.getMessage().toLowerCase().contains(fragment.toLowerCase()));
        }
    }

    private static JSONObject minimalManifest() throws Exception {
        JSONObject document = new JSONObject();
        document.put("format", ModProfileManifest.FORMAT);
        document.put("version", ModProfileManifest.VERSION);
        document.put("sourceReferencesIncluded", false);
        document.put("gameId", "doom2");
        document.put("engineId", "gzdoom");
        document.put("profileName", "Portable profile");
        JSONArray mods = new JSONArray();
        mods.put(mod("test.pk3", "", 0, true));
        document.put("mods", mods);
        return document;
    }

    private static JSONObject profile(String game, String engine) throws Exception {
        JSONObject profile = new JSONObject();
        profile.put("id", "profile-id");
        profile.put("gameId", game);
        profile.put("engineId", engine);
        profile.put("name", "Test profile");
        profile.put("mods", new JSONArray());
        return profile;
    }

    private static JSONObject mod(String name, String uri, int order, boolean enabled) throws Exception {
        JSONObject mod = new JSONObject();
        mod.put("name", name);
        mod.put("extension", name.substring(name.lastIndexOf('.') + 1));
        mod.put("format", name.substring(name.lastIndexOf('.') + 1).toUpperCase(java.util.Locale.ROOT));
        mod.put("uri", uri);
        mod.put("loadOrder", order);
        mod.put("enabled", enabled);
        mod.put("sizeBytes", 100L);
        return mod;
    }

    private static String repeat(char value, int count) {
        StringBuilder result = new StringBuilder(count);
        for (int i = 0; i < count; i++) result.append(value);
        return result.toString();
    }
}
