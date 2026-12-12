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
        GameDetectionResult outcastMp = result(results, "jko-mp");
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, outcastMp.status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, outcast.status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, academy.status);
    }

    @Test public void identifiesJediOutcastFromJediKnightIiFolderName() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Knight II/base/assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jko").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jko-mp").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jka").status);
    }

    @Test public void identifiesJediAcademyFromItsFolderName() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Games/Jedi Academy/base/assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jko").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jka").status);
    }

    @Test public void identifiesJediGamesWhenAssetPackagesAreDirectlyInNamedGameFolders() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "Jedi outcast/assets0.pk3", null, false),
                new StorageRepository.FileEntry("assets1.pk3", "Jedi outcast/assets1.pk3", null, false),
                new StorageRepository.FileEntry("assets0.pk3", "Jedi academy/assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jko").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jko-mp").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jka").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(results, "jka-mp").status);
    }

    @Test public void flatJediAssetPackageRemainsAmbiguousWithoutTitleContext() {
        List<StorageRepository.FileEntry> files = Arrays.asList(
                new StorageRepository.FileEntry("assets0.pk3", "assets0.pk3", null, false));
        List<GameDetectionResult> results = GameCatalog.detectDetailed(files);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jko").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jko-mp").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jka").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(results, "jka-mp").status);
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
        assertTrue(openjk.supportsGame("jko-mp"));
        assertFalse(openjk.isRuntimeBundled());
        assertTrue(openjk.supportedModExtensions().isEmpty());
    }

    @Test public void separatesJediOutcastMultiplayerReadinessFromOpenJKSinglePlayer() {
        com.oagin.app.engine.openjk.OpenJkRuntimeAdapter adapter =
                new com.oagin.app.engine.openjk.OpenJkRuntimeAdapter();
        assertFalse(adapter.isRuntimeReadyForGame("jko-mp"));
        assertTrue(adapter.runtimeStatusForGame("jko-mp").contains("JK2MV"));
        assertFalse(adapter.isRuntimeReadyForGame("jko"));
        assertTrue(adapter.runtimeStatusForGame("jko").contains("OpenJK"));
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

    @Test public void identifiesJediGamesFromTheSelectedSafTreeRootName() {
        StorageRepository.FileEntry outcastFile =
                new StorageRepository.FileEntry("assets0.pk3", "base/assets0.pk3", null, false, "Jedi Knight II");
        assertEquals("base/assets0.pk3", outcastFile.relativePath);
        assertEquals("Jedi Knight II/base/assets0.pk3", outcastFile.detectionPath());
        List<GameDetectionResult> outcast = GameCatalog.detectDetailed(Arrays.asList(outcastFile));
        assertEquals(GameDetectionResult.Status.DETECTED, result(outcast, "jko").status);
        assertEquals(GameDetectionResult.Status.DETECTED, result(outcast, "jko-mp").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(outcast, "jka").status);

        StorageRepository.FileEntry academyFile =
                new StorageRepository.FileEntry("assets0.pk3", "base/assets0.pk3", null, false, "Jedi Academy");
        List<GameDetectionResult> academy = GameCatalog.detectDetailed(Arrays.asList(academyFile));
        assertEquals(GameDetectionResult.Status.DETECTED, result(academy, "jka").status);
        assertEquals(GameDetectionResult.Status.AMBIGUOUS, result(academy, "jko").status);
    }

    @Test public void recognizesSyntheticSignaturesForAllReportedGameDataFolders() {
        List<StorageRepository.FileEntry> simulated = Arrays.asList(
                new StorageRepository.FileEntry("DOOM2.WAD", "DOOM2.WAD", null, false),
                new StorageRepository.FileEntry("pak0.pk3", "baseoa/pak0.pk3", null, false),
                new StorageRepository.FileEntry("pak001.pk4", "q4base/pak001.pk4", null, false),
                new StorageRepository.FileEntry("pak0.pk3", "main/pak0.pk3", null, false),
                new StorageRepository.FileEntry("assets0.pk3", "base/assets0.pk3", null, false, "Jedi Knight II"));
        Map<String, String> detected = GameCatalog.detect(simulated);
        assertTrue(detected.containsKey("doom2"));
        assertTrue(detected.containsKey("openarena"));
        assertTrue(detected.containsKey("quake4"));
        assertTrue(detected.containsKey("rtcw"));
        assertTrue(detected.containsKey("jko"));
        assertTrue(detected.containsKey("jko-mp"));
        assertFalse(detected.containsKey("jka"));
    }

    @Test public void rtcwAndQuake4RemainCataloguedButCannotBeLaunchedWithoutNativeRuntimes() {
        EngineAdapter rtcw = EngineRegistry.get("iortcw");
        EngineAdapter quake4 = EngineRegistry.get("idtech4");
        assertTrue(rtcw instanceof com.oagin.app.engine.EngineDescriptor);
        assertTrue(quake4 instanceof com.oagin.app.engine.EngineDescriptor);
        assertTrue(rtcw.supportsGame("rtcw"));
        assertTrue(quake4.supportsGame("quake4"));
        assertFalse(rtcw.isRuntimeBundled());
        assertFalse(quake4.isRuntimeBundled());
    }

    private static GameDetectionResult result(List<GameDetectionResult> results, String id) {
        for (GameDetectionResult result : results) if (result.game.id.equals(id)) return result;
        throw new AssertionError("Missing game result: " + id);
    }
}
