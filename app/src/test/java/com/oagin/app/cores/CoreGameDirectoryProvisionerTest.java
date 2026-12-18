package com.oagin.app.cores;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.List;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class CoreGameDirectoryProvisionerTest {
    @Rule public final TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test
    public void legacyOutlastCoreReceivesItsGameFilesFolder() throws Exception {
        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor("outlast", new JSONObject());
        assertEquals(1, paths.size());
        assertEquals("Outlast", paths.get(0));
    }

    @Test
    public void legacyBfgCoreReceivesItsBaseFolder() throws Exception {
        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor("doom3bfg", new JSONObject());
        assertEquals(1, paths.size());
        assertEquals("DOOM 3 BFG Edition/base", paths.get(0));
        CoreCatalogDescriptor catalog = CoreCatalogDescriptor.fromRuntimeManifest("doom3bfg", new JSONObject());
        assertEquals("DOOM 3 BFG Edition/base", catalog.games.get(0).libraryDirectory);
    }

    @Test
    public void legacyOpenJkKeepsBothHistoricalGameDirectoriesWithoutManifestHints() throws Exception {
        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor("openjk", new JSONObject());
        assertTrue(paths.contains("Jedi Knight II/GameData/base"));
        assertTrue(paths.contains("Jedi Academy/GameData/base"));
        assertFalse(paths.contains("Openjk"));
    }

    @Test
    public void manifestDeclaredDirectoriesAreRetained() throws Exception {
        JSONObject manifest = new JSONObject()
                .put("gameDataDirectories", new JSONArray()
                        .put("Outlast")
                        .put("Need for Speed Most Wanted"));
        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor("example", manifest);
        assertEquals(Arrays.asList("Outlast", "Need for Speed Most Wanted"), paths);
    }

    @Test
    public void catalogMetadataIsMergedWithManifestDeclaredDirectories() throws Exception {
        JSONObject game = new JSONObject()
                .put("id", "custom-game")
                .put("title", "Custom Game")
                .put("family", "Custom Engine")
                .put("libraryDirectory", "Custom Game")
                .put("dataPatterns", new JSONArray().put("bin/game.dat"))
                .put("requiredFiles", new JSONArray().put("bin/game.dat"))
                .put("stageDirectories", new JSONArray().put("assets"))
                .put("stageFiles", new JSONArray());
        JSONObject catalog = new JSONObject()
                .put("schemaVersion", 1)
                .put("games", new JSONArray().put(game));
        JSONObject manifest = new JSONObject()
                .put("gameDataDirectories", new JSONArray().put("Legacy Folder"))
                .put("oaginCatalog", catalog);

        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor("custom-engine", manifest);
        assertTrue(paths.contains("Legacy Folder"));
        assertTrue(paths.contains("Custom Game"));
        assertTrue(paths.contains("Custom Game/assets"));
        assertTrue(paths.contains("Custom Game/bin"));
    }

    @Test
    public void unknownLegacyCoreGetsAHumanReadableDefaultFolder() throws Exception {
        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor(
                "new-renderer-core", new JSONObject());
        assertEquals(1, paths.size());
        assertEquals("New Renderer Core", paths.get(0));
    }

    @Test
    public void pluginUsesLibraryDirectoryAndCreatesTheDeclaredStagingLayout() throws Exception {
        JSONObject game = new JSONObject()
                .put("id", "example-game")
                .put("title", "Example Game")
                .put("family", "Example Engine")
                .put("requiredFiles", new JSONArray().put("base/pak0.pak"))
                .put("stageDirectories", new JSONArray().put("base"))
                .put("stageFiles", new JSONArray().put("config/settings.cfg"))
                .put("libraryDirectory", "Custom Example Folder")
                .put("primaryDataFile", "base/pak0.pak")
                .put("baseGameDataFile", "")
                .put("modExtensions", new JSONArray());
        JSONObject plugin = new JSONObject()
                .put("schemaVersion", 1)
                .put("displayName", "Example Engine")
                .put("license", "GPL-3.0")
                .put("minimumAndroidApi", 29)
                .put("hostApi", new JSONObject().put("minimum", 1).put("maximum", 1))
                .put("entrypointLibrary", "libexample_oagin_plugin.so")
                .put("games", new JSONArray().put(game));
        JSONObject manifest = new JSONObject()
                .put("nativeLibrariesPackaged", new JSONArray().put("libexample_oagin_plugin.so"))
                .put("oaginCorePlugin", plugin);

        List<String> paths = CoreGameDirectoryProvisioner.directoryPathsFor("example", manifest);
        assertTrue(paths.contains("Custom Example Folder"));
        assertTrue(paths.contains("Custom Example Folder/base"));
        assertTrue(paths.contains("Custom Example Folder/config"));
    }

    @Test
    public void createsFoldersIdempotentlyAndPreservesUserFiles() throws Exception {
        File games = temporaryFolder.newFolder("Games");
        File existing = new File(games, "Outlast");
        assertTrue(existing.mkdir());
        File userFile = new File(existing, "GOG-installed-file.txt");
        try (FileOutputStream output = new FileOutputStream(userFile)) {
            output.write("user data".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        }

        int first = CoreGameDirectoryProvisioner.ensureDirectories(games,
                Arrays.asList("Outlast", "DOOM 3 BFG Edition/base", "Quake 4/q4base"));
        int second = CoreGameDirectoryProvisioner.ensureDirectories(games,
                Arrays.asList("Outlast", "DOOM 3 BFG Edition/base", "Quake 4/q4base"));

        assertTrue(first > 0);
        assertEquals(0, second);
        assertTrue(new File(games, "DOOM 3 BFG Edition/base").isDirectory());
        assertTrue(new File(games, "Quake 4/q4base").isDirectory());
        assertTrue(userFile.isFile());
    }

    @Test(expected = IOException.class)
    public void rejectsDirectoryTraversal() throws Exception {
        File games = temporaryFolder.newFolder("Games");
        CoreGameDirectoryProvisioner.ensureDirectories(games, Arrays.asList("../outside"));
    }

    @Test
    public void rejectsSymbolicLinkFolderEscapeWhenSupported() throws Exception {
        File games = temporaryFolder.newFolder("Games");
        File outside = temporaryFolder.newFolder("outside");
        File link = new File(games, "Outlast");
        try {
            Files.createSymbolicLink(link.toPath(), outside.toPath());
        } catch (UnsupportedOperationException | IOException | SecurityException unavailable) {
            return;
        }
        try {
            CoreGameDirectoryProvisioner.ensureDirectories(games, Arrays.asList("Outlast"));
            throw new AssertionError("Expected symbolic-link rejection.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().toLowerCase(java.util.Locale.ROOT).contains("symbolic"));
        }
    }
}
