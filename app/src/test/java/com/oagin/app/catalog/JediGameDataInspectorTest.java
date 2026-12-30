package com.oagin.app.catalog;

import com.oagin.app.catalog.GameDetectionResult.Status;

import org.junit.Test;

import java.util.Arrays;
import java.util.Collections;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public class JediGameDataInspectorTest {
    @Test public void recognizesOutcastFromLegacyTitleFolderAndBaseLayout() {
        for (String folder : new String[]{
                "Jedi Knight II", "Jedi Outcast", "Star Wars Jedi Knight II Jedi Outcast",
                "Games/JK2", "Library/JediKnightII"
        }) {
            JediGameDataInspector.Result result = JediGameDataInspector.classify(
                    Collections.singletonList(marker(folder + "/base/assets0.pk3")));
            assertEquals(Status.DETECTED, result.statusFor("jko"));
            assertEquals(Status.DETECTED, result.statusFor("jko-mp"));
            assertEquals(Status.NOT_DETECTED, result.statusFor("jka"));
            assertTrue(result.matchesFor("jko").get(0).endsWith("/base/assets0.pk3"));
            assertTrue(result.noteFor("jko-mp").contains("dedicated JK2MV Android multiplayer client"));
        }
    }

    @Test public void recognizesAcademyFromLegacyTitleFolderAndBaseLayout() {
        for (String folder : new String[]{
                "Jedi Academy", "Star Wars Jedi Knight Jedi Academy",
                "Games/JediAcademy", "Library/JKA"
        }) {
            JediGameDataInspector.Result result = JediGameDataInspector.classify(
                    Collections.singletonList(marker(folder + "/GameData/base/assets0.pk3")));
            assertEquals(Status.DETECTED, result.statusFor("jka"));
            assertEquals(Status.DETECTED, result.statusFor("jka-mp"));
            assertEquals(Status.NOT_DETECTED, result.statusFor("jko"));
            assertTrue(result.matchesFor("jka").get(0).endsWith("/base/assets0.pk3"));
        }
    }

    @Test public void detectsOutcastAndAcademyInSeparateFoldersInOneLibrary() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Arrays.asList(
                marker("Games/Jedi Knight II/base/assets0.pk3"),
                marker("Games/Jedi Academy/base/assets0.pk3")));
        assertEquals(Status.DETECTED, result.statusFor("jko"));
        assertEquals(Status.DETECTED, result.statusFor("jka"));
        assertEquals(Status.DETECTED, result.statusFor("jka-mp"));
    }

    @Test public void requiresTheAssetsArchiveToBeDirectlyInsideBase() {
        JediGameDataInspector.Result nested = JediGameDataInspector.classify(Collections.singletonList(
                marker("Jedi Knight II/GameData/assets0.pk3")));
        assertEquals(Status.AMBIGUOUS, nested.statusFor("jko"));
        assertTrue(nested.noteFor("jko").contains("directly inside"));

        JediGameDataInspector.Result wrongParent = JediGameDataInspector.classify(Collections.singletonList(
                marker("Jedi Academy/base/nested/assets0.pk3")));
        assertEquals(Status.AMBIGUOUS, wrongParent.statusFor("jka"));
    }

    @Test public void requiresARecognizedTitleFolderAndDoesNotGuessFromArchiveName() {
        JediGameDataInspector.Result renamed = JediGameDataInspector.classify(Collections.singletonList(
                marker("Games/RenamedInstall/base/assets0.pk3")));
        assertEquals(Status.AMBIGUOUS, renamed.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, renamed.statusFor("jka"));

        JediGameDataInspector.Result markerOnly = JediGameDataInspector.classify(Collections.singletonList(
                marker("assets0.pk3")));
        assertEquals(Status.AMBIGUOUS, markerOnly.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, markerOnly.statusFor("jka"));
    }

    @Test public void conflictingTitleFoldersAreAmbiguous() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Collections.singletonList(
                marker("Games/Jedi Knight II/Jedi Academy/base/assets0.pk3")));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jka"));
    }

    @Test public void ignoresNonAssetsZeroArchivesAndDirectories() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Arrays.asList(
                new JediGameDataInspector.ArchiveMarker("Jedi Academy/base/assets2.pk3",
                        "assets2.pk3", true, "jka", null),
                new JediGameDataInspector.ArchiveMarker("Jedi Academy/base", "base",
                        false, null, null)));
        assertEquals(Status.NOT_DETECTED, result.statusFor("jka"));
        assertEquals(Status.NOT_DETECTED, result.statusFor("jko"));
    }

    private static JediGameDataInspector.ArchiveMarker marker(String path) {
        return new JediGameDataInspector.ArchiveMarker(path, "assets0.pk3", false, null, null);
    }
}
