package com.oagin.app.mods;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.catalog.GameDetectionResult;
import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineDescriptor;

import org.junit.Test;

import java.util.Arrays;
import java.util.Collections;

import static org.junit.Assert.*;

public class LaunchReadinessAnalyzerTest {
    private static EngineAdapter runtime(String id, String gameId, String... extensions) {
        return new TestEngine(id, gameId, extensions);
    }

    private static GameDetectionResult detected(GameDefinition game) {
        return new GameDetectionResult(game, GameDetectionResult.Status.DETECTED,
                Collections.singletonList("doom2.wad"), "signature found");
    }

    @Test public void blocksWhenNativeRuntimeIsNotBundled() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter engine = new EngineDescriptor("gzdoom", "GZDoom", new String[]{"doom2"}, new String[]{"wad", "pk3"});
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(game, engine, detected(game), Collections.emptyList());
        assertTrue(report.hasBlockers());
        assertFalse(report.canLaunch());
        assertEquals("Blocked — Android engine runtime is not installed", report.headline());
    }

    @Test public void blocksWhenGameDataIsMissingOrAmbiguous() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter engine = runtime("gzdoom", "doom2", "wad", "pk3");
        GameDetectionResult missing = new GameDetectionResult(game, GameDetectionResult.Status.NOT_DETECTED,
                Collections.emptyList(), "not found");
        assertTrue(LaunchReadinessAnalyzer.analyze(game, engine, missing, Collections.emptyList()).hasBlockers());
        GameDetectionResult ambiguous = new GameDetectionResult(game, GameDetectionResult.Status.AMBIGUOUS,
                Collections.emptyList(), "ambiguous");
        assertTrue(LaunchReadinessAnalyzer.analyze(game, engine, ambiguous, Collections.emptyList()).hasBlockers());
    }

    @Test public void blocksEngineMismatchAndUnsupportedExtension() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter wrong = runtime("fteqw", "quake1", "pak", "pk3");
        LaunchReadinessAnalyzer.ModItem mod = new LaunchReadinessAnalyzer.ModItem(
                "one", "not-a-doom-mod.pak", "pak", true, "VERIFIED_HEADER", "content://mods/one", 0);
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(game, wrong, detected(game), Collections.singletonList(mod));
        assertTrue(report.hasBlockers());
        assertTrue(report.count(LaunchReadinessAnalyzer.Severity.BLOCKER) >= 2);
    }

    @Test public void disabledInvalidModDoesNotBlockProfile() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter engine = runtime("gzdoom", "doom2", "wad", "pk3");
        LaunchReadinessAnalyzer.ModItem mod = new LaunchReadinessAnalyzer.ModItem(
                "one", "broken.pk3", "pk3", false, "INVALID", "content://mods/one", 0);
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(game, engine, detected(game), Collections.singletonList(mod));
        assertEquals(0, report.enabledMods);
        assertEquals(0, report.count(LaunchReadinessAnalyzer.Severity.BLOCKER));
    }

    @Test public void warnsForExtensionOnlyInspectionButAcceptsVerifiedMod() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter engine = runtime("gzdoom", "doom2", "wad", "pk3");
        LaunchReadinessAnalyzer.ModItem mod = new LaunchReadinessAnalyzer.ModItem(
                "one", "brutal.pk3", "pk3", true, "VERIFIED_HEADER", "content://mods/one", 0);
        LaunchReadinessAnalyzer.Report good = LaunchReadinessAnalyzer.analyze(game, engine, detected(game), Collections.singletonList(mod));
        assertEquals(0, good.count(LaunchReadinessAnalyzer.Severity.BLOCKER));
        LaunchReadinessAnalyzer.ModItem uninspected = new LaunchReadinessAnalyzer.ModItem(
                "two", "script.deh", "deh", true, "FORMAT_ONLY", "content://mods/two", 0);
        LaunchReadinessAnalyzer.Report warning = LaunchReadinessAnalyzer.analyze(game, engine, detected(game), Collections.singletonList(uninspected));
        assertEquals(1, warning.count(LaunchReadinessAnalyzer.Severity.WARNING));
    }

    @Test public void detectsDuplicateModSourcesAndMissingUris() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter engine = runtime("gzdoom", "doom2", "wad", "pk3");
        LaunchReadinessAnalyzer.ModItem first = new LaunchReadinessAnalyzer.ModItem(
                "one", "a.pk3", "pk3", true, "VERIFIED_HEADER", "content://mods/a", 0);
        LaunchReadinessAnalyzer.ModItem second = new LaunchReadinessAnalyzer.ModItem(
                "two", "b.pk3", "pk3", true, "VERIFIED_HEADER", "content://mods/a", 1);
        LaunchReadinessAnalyzer.ModItem third = new LaunchReadinessAnalyzer.ModItem(
                "three", "c.pk3", "pk3", true, "VERIFIED_HEADER", "", 2);
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(
                game, engine, detected(game), Arrays.asList(first, second, third));
        assertTrue(report.count(LaunchReadinessAnalyzer.Severity.BLOCKER) >= 2);
    }


    @Test public void blocksWhenStoredExtensionDisagreesWithFilename() {
        GameDefinition game = GameCatalog.byId("doom2");
        EngineAdapter engine = runtime("gzdoom", "doom2", "wad", "pk3");
        LaunchReadinessAnalyzer.ModItem mod = new LaunchReadinessAnalyzer.ModItem(
                "one", "archive.pk4", "pk3", true, "VERIFIED_HEADER", "content://mods/one", 0);
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(
                game, engine, detected(game), Collections.singletonList(mod));
        assertTrue(report.hasBlockers());
        boolean found = false;
        for (LaunchReadinessAnalyzer.Issue issue : report.issues) {
            if ("MOD_EXTENSION_MISMATCH".equals(issue.code)) found = true;
        }
        assertTrue(found);
    }

    @Test public void blocksWhenDetectedGameBelongsToAnotherTitle() {
        GameDefinition game = GameCatalog.byId("doom2");
        GameDefinition wrongGame = GameCatalog.byId("doom1");
        EngineAdapter engine = runtime("gzdoom", "doom2", "wad", "pk3");
        GameDetectionResult wrongDetection = new GameDetectionResult(wrongGame,
                GameDetectionResult.Status.DETECTED, Collections.singletonList("doom.wad"), "wrong title");
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(
                game, engine, wrongDetection, Collections.emptyList());
        assertTrue(report.hasBlockers());
    }

    private static final class TestEngine implements EngineAdapter {
        private final String id;
        private final String game;
        private final java.util.List<String> extensions;
        TestEngine(String id, String game, String... extensions) {
            this.id = id; this.game = game; this.extensions = Arrays.asList(extensions);
        }
        public String id() { return id; }
        public String displayName() { return id; }
        public boolean isRuntimeBundled() { return true; }
        public java.util.List<String> supportedGames() { return Collections.singletonList(game); }
        public java.util.List<String> supportedModExtensions() { return extensions; }
        public void launch(com.oagin.app.engine.EngineLaunchRequest request) { }
    }
}
