package com.oagin.app.cores;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Test;

import java.io.IOException;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;

public final class CorePluginDescriptorTest {
    private static final String ENTRYPOINT = "libexample_oagin_plugin.so";

    private JSONObject game(String requiredPath, String stagedDirectory) throws JSONException {
        return new JSONObject()
                .put("id", "example-game")
                .put("title", "Example Game")
                .put("family", "Example Engine")
                .put("description", "User-supplied game data is required.")
                .put("requiredFiles", new JSONArray().put(requiredPath))
                .put("stageDirectories", new JSONArray().put(stagedDirectory))
                .put("stageFiles", new JSONArray())
                .put("primaryDataFile", requiredPath)
                .put("baseGameDataFile", "")
                .put("modExtensions", new JSONArray().put("pk3"));
    }

    private JSONObject plugin(JSONObject game) throws JSONException {
        return new JSONObject()
                .put("schemaVersion", 1)
                .put("displayName", "Example Engine")
                .put("license", "GPL-3.0")
                .put("minimumAndroidApi", 29)
                .put("hostApi", new JSONObject().put("minimum", 1).put("maximum", 1))
                .put("entrypointLibrary", ENTRYPOINT)
                .put("games", new JSONArray().put(game));
    }

    private CorePluginDescriptor parse(JSONObject plugin) throws IOException, JSONException {
        JSONObject manifest = new JSONObject().put(CorePluginDescriptor.MANIFEST_KEY, plugin);
        JSONArray libraries = new JSONArray()
                .put("libexample_engine.so")
                .put(ENTRYPOINT);
        return CorePluginDescriptor.fromRuntimeManifest("example", manifest, libraries);
    }

    @Test
    public void acceptsCompatiblePluginAndCreatesGameSpec() throws Exception {
        CorePluginDescriptor descriptor = parse(plugin(game("base/pak0.pak", "base")));

        assertNotNull(descriptor);
        assertEquals("example", descriptor.engineId);
        assertEquals(ENTRYPOINT, descriptor.entrypointLibrary);
        assertEquals(1, descriptor.games.size());
        assertEquals("example-game", descriptor.game("example-game").id);
        assertEquals("Example Game", descriptor.game("example-game").libraryDirectory);
        assertEquals("pk3", descriptor.game("example-game").modExtensions.get(0));
    }

    @Test
    public void keepsLegacyCoreWithoutPluginDescriptorCompatible() throws Exception {
        assertNull(CorePluginDescriptor.fromRuntimeManifest(
                "legacy", new JSONObject(), new JSONArray().put("liblegacy.so")));
    }

    @Test(expected = IOException.class)
    public void rejectsPluginThatDoesNotSupportHostApiV1() throws Exception {
        JSONObject value = plugin(game("base/pak0.pak", "base"));
        value.put("hostApi", new JSONObject().put("minimum", 2).put("maximum", 2));
        parse(value);
    }

    @Test(expected = IOException.class)
    public void rejectsEntrypointMissingFromPackagedNativeInventory() throws Exception {
        JSONObject manifest = new JSONObject().put(
                CorePluginDescriptor.MANIFEST_KEY, plugin(game("base/pak0.pak", "base")));
        CorePluginDescriptor.fromRuntimeManifest("example", manifest,
                new JSONArray().put("libexample_engine.so"));
    }

    @Test(expected = IOException.class)
    public void rejectsPathTraversalInRequiredGameData() throws Exception {
        parse(plugin(game("../outside/pak0.pak", "base")));
    }

    @Test(expected = IOException.class)
    public void rejectsUnsafeLibraryDirectory() throws Exception {
        JSONObject value = game("base/pak0.pak", "base");
        value.put("libraryDirectory", "../outside");
        parse(plugin(value));
    }

    @Test(expected = IOException.class)
    public void rejectsRequiredFilesOutsideTheStagingAllowList() throws Exception {
        parse(plugin(game("base/pak0.pak", "allowed")));
    }

    @Test(expected = IOException.class)
    public void rejectsDuplicateGameIds() throws Exception {
        JSONObject value = plugin(game("base/pak0.pak", "base"));
        value.put("games", new JSONArray()
                .put(game("base/pak0.pak", "base"))
                .put(game("base/pak1.pak", "base")));
        parse(value);
    }
}
