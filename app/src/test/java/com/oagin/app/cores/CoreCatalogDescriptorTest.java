package com.oagin.app.cores;

import com.oagin.app.catalog.GameDefinition;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class CoreCatalogDescriptorTest {
    @Test
    public void recognisesAnAlreadyInstalledLegacyOutlastCoreFromItsRuntimeManifest() throws Exception {
        JSONObject manifest = new JSONObject()
                .put("engineId", "outlast")
                .put("engineDisplayName", "Outlast (Linux x86-64 / Unreal Engine 3)")
                .put("linuxExecutableRelativePath", "Binaries/Linux/OLGame.x86_64")
                .put("gameDataDirectories", new JSONArray().put("Outlast"));

        CoreCatalogDescriptor descriptor = CoreCatalogDescriptor.fromRuntimeManifest("outlast", manifest);

        assertFalse(descriptor.explicit);
        assertEquals(1, descriptor.games.size());
        CoreCatalogDescriptor.GameSpec game = descriptor.games.get(0);
        assertEquals("outlast", game.id);
        assertEquals("Outlast", game.title);
        assertEquals("Unreal Engine 3", game.family);
        assertEquals("Outlast", game.libraryDirectory);
        assertTrue(game.dataPatterns.contains("Binaries/Linux/OLGame.x86_64"));
        GameDefinition definition = game.toGameDefinition();
        assertTrue(definition.matches(
                "Outlast/Binaries/Linux/OLGame.x86_64", "OLGame.x86_64"));
    }

    @Test
    public void explicitCatalogCanDescribeMultipleGamesWithoutTheNativePluginAbi() throws Exception {
        JSONObject first = new JSONObject()
                .put("id", "custom-game")
                .put("title", "Custom Game")
                .put("family", "Custom Engine")
                .put("description", "User-owned data required.")
                .put("libraryDirectory", "Custom Game")
                .put("dataPatterns", new JSONArray().put("bin/game.dat"))
                .put("requiredFiles", new JSONArray().put("bin/game.dat"))
                .put("stageDirectories", new JSONArray().put("bin").put("assets"))
                .put("stageFiles", new JSONArray())
                .put("modExtensions", new JSONArray().put("pak"));
        JSONObject catalog = new JSONObject()
                .put("schemaVersion", 1)
                .put("games", new JSONArray().put(first));
        JSONObject manifest = new JSONObject()
                .put("engineId", "custom-engine")
                .put("engineDisplayName", "Custom Engine")
                .put("oaginCatalog", catalog);

        CoreCatalogDescriptor descriptor = CoreCatalogDescriptor.fromRuntimeManifest("custom-engine", manifest);

        assertTrue(descriptor.explicit);
        assertEquals(1, descriptor.gameDefinitions().size());
        GameDefinition game = descriptor.gameDefinitions().get(0);
        assertEquals("custom-game", game.id);
        assertEquals("custom-engine", game.engineId);
        assertTrue(game.dataPatterns.contains("bin/game.dat"));
    }

    @Test
    public void unknownLegacyEngineStillGetsReadableCatalogAndDefaultGameFolder() throws Exception {
        JSONObject manifest = new JSONObject()
                .put("engineDisplayName", "New Renderer Core");

        CoreCatalogDescriptor descriptor = CoreCatalogDescriptor.fromRuntimeManifest("new-renderer-core", manifest);

        assertFalse(descriptor.explicit);
        assertEquals("new-renderer-core", descriptor.games.get(0).id);
        assertEquals("New Renderer Core", descriptor.games.get(0).title);
        assertEquals("New Renderer Core", descriptor.games.get(0).libraryDirectory);
    }

    @Test(expected = java.io.IOException.class)
    public void rejectsTraversalInCatalogDataPatterns() throws Exception {
        JSONObject game = new JSONObject()
                .put("id", "custom-game")
                .put("title", "Custom Game")
                .put("family", "Custom Engine")
                .put("dataPatterns", new JSONArray().put("../outside/game.dat"));
        JSONObject manifest = new JSONObject().put("oaginCatalog",
                new JSONObject().put("schemaVersion", 1).put("games", new JSONArray().put(game)));

        CoreCatalogDescriptor.fromRuntimeManifest("custom-engine", manifest);
    }

    @Test(expected = java.io.IOException.class)
    public void rejectsDuplicateCatalogGameIds() throws Exception {
        JSONObject game = new JSONObject()
                .put("id", "custom-game")
                .put("title", "Custom Game")
                .put("family", "Custom Engine");
        JSONObject manifest = new JSONObject().put("oaginCatalog",
                new JSONObject().put("schemaVersion", 1)
                        .put("games", new JSONArray().put(game).put(new JSONObject(game.toString()))));

        CoreCatalogDescriptor.fromRuntimeManifest("custom-engine", manifest);
    }
}
