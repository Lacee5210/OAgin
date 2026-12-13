package com.oagin.app.catalog;

import com.oagin.app.catalog.GameDetectionResult.Status;

import org.junit.Test;

import java.util.Arrays;
import java.util.Collections;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

public class JediGameDataInspectorTest {
    @Test public void recognizesOutcastFromByteExactProductIdInAssets0RegardlessOfFolderName() {
        for (String folder : new String[]{"Jedi Knight II", "RenamedInstall", "123", "Games/CustomTitle"}) {
            JediGameDataInspector.Result result = JediGameDataInspector.classify(Collections.singletonList(
                    marker(folder + "/base/assets0.pk3", "assets0.pk3", true, "jko", null)));
            assertEquals(Status.DETECTED, result.statusFor("jko"));
            assertEquals(Status.DETECTED, result.statusFor("jko-mp"));
            assertEquals(Status.NOT_DETECTED, result.statusFor("jka"));
            assertTrue(result.matchesFor("jko").get(0).endsWith("assets0.pk3"));
            assertTrue(result.noteFor("jko-mp").contains("catalog-only"));
        }
    }

    @Test public void recognizesAcademyFromByteExactProductIdInAssets2AndRequiresAssets0() {
        JediGameDataInspector.Result complete = JediGameDataInspector.classify(Arrays.asList(
                marker("arbitrary-folder/base/assets0.pk3", "assets0.pk3", false, null, null),
                marker("arbitrary-folder/base/assets2.pk3", "assets2.pk3", true, "jka", null)));
        assertEquals(Status.NOT_DETECTED, complete.statusFor("jko"));
        assertEquals(Status.DETECTED, complete.statusFor("jka"));
        assertEquals(Status.DETECTED, complete.statusFor("jka-mp"));
        assertTrue(complete.matchesFor("jka").get(0).endsWith("assets0.pk3"));

        JediGameDataInspector.Result incomplete = JediGameDataInspector.classify(Collections.singletonList(
                marker("completely-renamed/assets2.pk3", "assets2.pk3", true, "jka", null)));
        assertEquals(Status.AMBIGUOUS, incomplete.statusFor("jka"));
        assertEquals(Status.AMBIGUOUS, incomplete.statusFor("jka-mp"));
    }

    @Test public void detectsDifferentGamesInSeparateArbitraryDirectories() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Arrays.asList(
                marker("folder-A/base/assets0.pk3", "assets0.pk3", true, "jko", null),
                marker("folder-B/data/assets0.pk3", "assets0.pk3", false, null, null),
                marker("folder-B/data/assets2.pk3", "assets2.pk3", true, "jka", null)));
        assertEquals(Status.DETECTED, result.statusFor("jko"));
        assertEquals(Status.DETECTED, result.statusFor("jka"));
        assertEquals(Status.DETECTED, result.statusFor("jka-mp"));
    }

    @Test public void reportsConflictingIdentifiersInOneDataDirectoryAsAmbiguous() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Arrays.asList(
                marker("renamed/base/assets0.pk3", "assets0.pk3", true, "jko", null),
                marker("renamed/base/assets2.pk3", "assets2.pk3", true, "jka", null)));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jka"));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jka-mp"));
    }

    @Test public void doesNotAcceptAProductIdInTheWrongArchive() {
        JediGameDataInspector.Result academyKeyInAssets0 = JediGameDataInspector.classify(Collections.singletonList(
                marker("one/base/assets0.pk3", "assets0.pk3", true, "jka", null)));
        assertEquals(Status.AMBIGUOUS, academyKeyInAssets0.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, academyKeyInAssets0.statusFor("jka"));

        JediGameDataInspector.Result outcastKeyInAssets2 = JediGameDataInspector.classify(Arrays.asList(
                marker("two/base/assets0.pk3", "assets0.pk3", false, null, null),
                marker("two/base/assets2.pk3", "assets2.pk3", true, "jko", null)));
        assertEquals(Status.AMBIGUOUS, outcastKeyInAssets2.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, outcastKeyInAssets2.statusFor("jka"));
    }

    @Test public void rejectsUnknownProductIdContentsEvenWhenTheEntryExists() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Collections.singletonList(
                marker("renamed/base/assets0.pk3", "assets0.pk3", true, null, null)));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jka"));
    }

    @Test public void mapsOnlyTheTwoOriginalProductIdDigests() {
        assertEquals("jko", JediGameDataInspector.gameIdForProductIdDigest(
                "ed1ddcecb0a6aba1b428ff2f6857fdb282f418275152eef18c53bfea8deadaab"));
        assertEquals("jka", JediGameDataInspector.gameIdForProductIdDigest(
                "911d40c629e668deb9fff8d16d393d661215e66313c45d4a9209153e9e08105c"));
        assertNull(JediGameDataInspector.gameIdForProductIdDigest("0".repeat(64)));
    }

    @Test public void rejectsShortOrUnrecognizedProductIdByteArrays() {
        assertNull(JediGameDataInspector.identifyProductId(new byte[PRODUCT_ID_TEST_LENGTH - 1]));
        assertNull(JediGameDataInspector.identifyProductId(new byte[PRODUCT_ID_TEST_LENGTH]));
    }

    @Test public void reportsUnreadableOrUninspectedArchivesInsteadOfGuessingFromNames() {
        JediGameDataInspector.Result result = JediGameDataInspector.classify(Collections.singletonList(
                marker("random/base/assets0.pk3", "assets0.pk3", false, null, "permission denied")));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jko"));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jko-mp"));
        assertEquals(Status.AMBIGUOUS, result.statusFor("jka"));
        assertTrue(result.noteFor("jko").contains("could not be inspected"));
    }

    private static final int PRODUCT_ID_TEST_LENGTH = 165;

    private static JediGameDataInspector.ArchiveMarker marker(String path, String name,
                                                               boolean entryExists,
                                                               String identifiedGameId,
                                                               String error) {
        return new JediGameDataInspector.ArchiveMarker(path, name, entryExists, identifiedGameId, error);
    }
}
