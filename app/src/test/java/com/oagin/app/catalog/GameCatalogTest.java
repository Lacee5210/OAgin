package com.oagin.app.catalog;

import com.oagin.app.storage.StorageRepository;
import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineRegistry;

import org.junit.Test;

import java.util.Arrays;
import java.util.List;
import java.util.Map;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public class GameCatalogTest {
    @Test public void freedoomDoesNotMasqueradeAsCommercialDoom() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("freedoom1.wad", "freedoom/freedoom1.wad", null, false),
                new StorageRepository.FileEntry("freedoom2.wad", "freedoom/freedoom2.wad", null, false));
        Map<String, String> detected = GameCatalog.detect(files);
        assertTrue(detected.containsKey("freedoom"));
        assertFalse(detected.containsKey("doom1"));
        assertFalse(detected.containsKey("doom2"));
    }

    @Test public void recognizesHacxAsStandaloneDoomFamilyData() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("hacx.wad", "Hacx/hacx.wad", null, false));
        assertTrue(GameCatalog.detect(files).containsKey("hacx"));
    }

    @Test public void keepsJediTitlesAmbiguousWithoutFolderContext() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "base/assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        GameDetectionResult outcast = result(results, "jko");
        GameDetectionResult academy = result(results, "jka");
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, outcast.status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, academy.status);
    }

    @Test public void identifiesJediOutcastFromJediKnightIiFolderName() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Knight II/base/assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jko").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jka").status);
    }

    @Test public void identifiesJediAcademyFromItsFolderName() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Academy/base/assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jko").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jka").status);
    }

    @Test public void detectsJediOutcastMultiplayerOnlyWithCompleteAssetSet() {
        List<StorageRepository.FileEntry> complete = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Knight II/base/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Games/Jedi Knight II/base/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets2.pk3", "Games/Jedi Knight II/base/assets2.pk3", null, false),
                new StorageRepository.FileEntry("assets5.pk3", "Games/Jedi Knight II/base/assets5.pk3", null, false));
        List<GameDetectionResult> detected = GameCatalog.detectDetailed(complete);
        assertEquals(GameDetectionResult.Status.DETECTED, result(detected, "jko-mp").status);
        assertEquals("jk2mv", result(detected, "jko-mp").game.engineId);

        List<GameDetectionResult> incomplete = GameCatalog.detectDetailed(complete.subList(0, 3));
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(incomplete, "jko-mp").status);
        assertTrue(result(incomplete, "jko-mp").matchedFiles.isEmpty());
    }

    @Test public void detectsJediAcademyMultiplayerOnlyWithCompleteAssetSet() {
        List<StorageRepository.FileEntry> complete = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Academy/base/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Games/Jedi Academy/base/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets2.pk3", "Games/Jedi Academy/base/assets2.pk3", null, false),
                new StorageRepository.FileEntry("assets3.pk3", "Games/Jedi Academy/base/assets3.pk3", null, false));
        List<GameDetectionResult> detected = GameCatalog.detectDetailed(complete);
        assertEquals(GameDetectionResult.Status.DETECTED, result(detected, "jka-mp").status);
        assertEquals("openjk", result(detected, "jka-mp").game.engineId);

        List<GameDetectionResult> incomplete = GameCatalog.detectDetailed(complete.subList(0, 3));
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(incomplete, "jka-mp").status);
        assertTrue(result(incomplete, "jka-mp").matchedFiles.isEmpty());
    }

    @Test public void detectsCompleteJediMultiplayerInstallWhenEarlierInstallIsIncomplete() {
        List<StorageRepository.FileEntry> academy = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Academy Incomplete/base/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Games/Jedi Academy Incomplete/base/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Academy Complete/base/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Games/Jedi Academy Complete/base/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets2.pk3", "Games/Jedi Academy Complete/base/assets2.pk3", null, false),
                new StorageRepository.FileEntry("assets3.pk3", "Games/Jedi Academy Complete/base/assets3.pk3", null, false));
        assertEquals(GameDetectionResult.Status.DETECTED,
                result(GameCatalog.detectDetailed(academy), "jka-mp").status);

        List<StorageRepository.FileEntry> outcast = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Knight II Incomplete/base/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Games/Jedi Knight II Incomplete/base/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Knight II Complete/base/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Games/Jedi Knight II Complete/base/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets2.pk3", "Games/Jedi Knight II Complete/base/assets2.pk3", null, false),
                new StorageRepository.FileEntry("assets5.pk3", "Games/Jedi Knight II Complete/base/assets5.pk3", null, false));
        assertEquals(GameDetectionResult.Status.DETECTED,
                result(GameCatalog.detectDetailed(outcast), "jko-mp").status);
    }

    @Test public void offersMultipleEngineChoicesForSharedFamilies() {
        GameDefinition doom = GameCatalog.byId("doom2");
        GameDefinition quake = GameCatalog.byId("quake1");
        assertTrue(doom.supportsEngine("gzdoom"));
        assertTrue(doom.supportsEngine("zandronum"));
        assertTrue(quake.supportsEngine("fteqw"));
        assertTrue(quake.supportsEngine("quakespasm"));
        assertTrue(quake.supportsEngine("darkplaces"));
    }

    @Test public void everyCatalogEngineIsRegisteredForItsGame() {
        for (GameDefinition game : GameCatalog.all()) {
            for (String engineId : game.engineIds) {
                EngineAdapter engine = EngineRegistry.get(engineId);
                assertTrue("Missing engine " + engineId + " for " + game.id, engine != null);
                assertTrue("Engine " + engineId + " does not list " + game.id, engine.supportsGame(game.id));
                assertFalse("Runtime must remain unavailable until built", engine.isRuntimeBundled());
            }
        }
    }

    @Test public void identifiesQuakeMissionPacksFromTheirParentGameFolder() {
        List<StorageRepository.FileEntry> quakeOne = Arrays.asList(
                new StorageRepository.FileEntry("pak0.pak", "Quake/rogue/pak0.pak", null, false));
        Map<String, String> quakeOneMatches = GameCatalog.detect(quakeOne);
        assertTrue(quakeOneMatches.containsKey("quake1-rogue"));
        assertFalse(quakeOneMatches.containsKey("quake2-rogue"));

        List<StorageRepository.FileEntry> quakeTwo = Arrays.asList(
                new StorageRepository.FileEntry("pak0.pak", "Quake II/rogue/pak0.pak", null, false));
        Map<String, String> quakeTwoMatches = GameCatalog.detect(quakeTwo);
        assertTrue(quakeTwoMatches.containsKey("quake2-rogue"));
        assertFalse(quakeTwoMatches.containsKey("quake1-rogue"));
    }

    @Test public void detectsFinalDoomHexenTwoAndTeamArenaSeparately() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("tnt.wad", "Final Doom/TNT/tnt.wad", null, false),
                new StorageRepository.FileEntry("pak0.pak", "Hexen II/data1/pak0.pak", null, false),
                new StorageRepository.FileEntry("pak0.pk3", "Quake III/missionpack/pak0.pk3", null, false));
        Map<String, String> detected = GameCatalog.detect(files);
        assertTrue(detected.containsKey("finaldoom-tnt"));
        assertTrue(detected.containsKey("hexen2"));
        assertTrue(detected.containsKey("quake3-team-arena"));
        assertFalse(detected.containsKey("quake3"));
    }

    @Test public void recognizesQuakeMissionPackDirectoriesIndependently() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("pak0.pak", "Quake/hipnotic/pak0.pak", null, false),
                new StorageRepository.FileEntry("pak0.pak", "Quake II/xatrix/pak0.pak", null, false));
        Map<String, String> detected = GameCatalog.detect(files);
        assertTrue(detected.containsKey("quake1-hipnotic"));
        assertTrue(detected.containsKey("quake2-xatrix"));
    }

    @Test public void rogueExpansionContextUsesExactParentFolderSegments() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("pak0.pak", "Quake/q2-mods/rogue/pak0.pak", null, false));
        Map<String, String> detected = GameCatalog.detect(files);
        assertTrue(detected.containsKey("quake1-rogue"));
        assertFalse(detected.containsKey("quake2-rogue"));
    }

    @Test public void reportsRogueMissionPackWithoutGameContextAsAmbiguous() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("pak0.pak", "rogue/pak0.pak", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "quake1-rogue").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "quake2-rogue").status);
    }

    @Test public void recognizesGoldSrcTitlesFromTheirGameDirectorySignatures() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("pak0.pak", "Half-Life/valve/pak0.pak", null, false),
                new StorageRepository.FileEntry("pak0.pak", "Half-Life/gearbox/pak0.pak", null, false),
                new StorageRepository.FileEntry("pak0.pak", "Half-Life/bshift/pak0.pak", null, false));
        Map<String, String> detected = GameCatalog.detect(files);
        assertTrue(detected.containsKey("half-life"));
        assertTrue(detected.containsKey("half-life-opfor"));
        assertTrue(detected.containsKey("half-life-blueshift"));
    }

    @Test public void registersOpenJkAsConcreteButFailClosedAdapterForBothJediGames() {
        EngineAdapter openjk = EngineRegistry.get("openjk");
        assertTrue(openjk instanceof com.oagin.app.engine.openjk.OpenJkRuntimeAdapter);
        assertTrue(openjk.supportsGame("jko"));
        assertTrue(openjk.supportsGame("jka"));
        assertFalse(openjk.isRuntimeBundled());
        assertTrue(openjk.supportedModExtensions().isEmpty());
    }

    @Test public void seriousSamDescriptionDoesNotReportTheNativeBuildAsPending() {
        GameDefinition seriousSam = GameCatalog.byId("serioussam-se2");
        assertTrue(seriousSam.description.contains("all eight GRO packages"));
        assertTrue(seriousSam.description.contains("bundled ARM64 manifest"));
        assertFalse(seriousSam.description.toLowerCase().contains("pending"));
    }

    @Test public void registersSeriousSamAsSourceOnlyAndDoesNotClaimRuntimeReady() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("SE1_00.gro", "Serious Sam/SE1_00.gro", null, false));
        assertTrue(GameCatalog.detect(files).containsKey("serioussam-se2"));
        EngineAdapter engine = EngineRegistry.get("serioussam");
        assertTrue(engine != null);
        assertFalse(engine.isRuntimeBundled());
        assertTrue(engine.supportsGame("serioussam-se2"));
    }

    @Test public void exposesConcreteFailClosedChocolateDoomAndUHexen2Adapters() {
        GameDefinition doom = GameCatalog.byId("doom2");
        GameDefinition hexen2 = GameCatalog.byId("hexen2");
        GameDefinition portals = GameCatalog.byId("hexen2-portals");
        assertTrue(doom.supportsEngine("chocolate-doom"));
        assertTrue(hexen2.supportsEngine("uhexen2"));
        assertTrue(portals.supportsEngine("uhexen2"));
        assertTrue(EngineRegistry.get("chocolate-doom") instanceof com.oagin.app.engine.chocolate.ChocolateDoomRuntimeAdapter);
        assertTrue(EngineRegistry.get("uhexen2") instanceof com.oagin.app.engine.uhexen2.UHexen2RuntimeAdapter);
        assertFalse(EngineRegistry.get("chocolate-doom").isRuntimeBundled());
        assertFalse(EngineRegistry.get("uhexen2").isRuntimeBundled());
    }

    private static GameDetectionResult result(List<GameDetectionResult> results, String id) {
        for (GameDetectionResult result : results) if (result.game.id.equals(id)) return result;
        throw new AssertionError("Missing game result: " + id);
    }
}
