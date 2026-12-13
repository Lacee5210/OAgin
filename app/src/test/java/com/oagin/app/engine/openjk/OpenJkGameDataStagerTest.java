package com.oagin.app.engine.openjk;

import org.junit.Test;

import java.io.IOException;
import java.util.Arrays;
import java.util.List;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class OpenJkGameDataStagerTest {
    @Test public void preservesEveryDescendantOfAnOrdinaryBaseDirectory() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("GameData/base/assets0.pk3", "assets0"),
                source("GameData/base/assets1.pk3", "assets1"),
                source("GameData/base/Textures/Custom/extra.pk3", "nested"),
                source("GameData/README.txt", "outside"),
                source("OtherGame/base/assets2.pk3", "other"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles("GameData/base/assets0.pk3", files);

        assertEquals(3, staged.size());
        assertEquals("game-incoming/base/assets0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/base/assets1.pk3", staged.get(1).stagedRelativePath);
        assertEquals("game-incoming/base/Textures/Custom/extra.pk3", staged.get(2).stagedRelativePath);
        assertEquals("nested", staged.get(2).source);
    }

    @Test public void mapsAnArbitrarilyNamedSourceDirectoryIntoPrivateBase() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("Custom Jedi Install/GameData/assets0.pk3", "primary"),
                source("Custom Jedi Install/GameData/assets2.pk3", "academy"),
                source("Custom Jedi Install/GameData/shaders/subdir/example.pk3", "nested"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles("Custom Jedi Install/GameData/assets0.pk3", files);

        assertEquals(3, staged.size());
        assertEquals("game-incoming/base/assets0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/base/assets2.pk3", staged.get(1).stagedRelativePath);
        assertEquals("game-incoming/base/shaders/subdir/example.pk3", staged.get(2).stagedRelativePath);
    }

    @Test public void matchesTheMarkerParentWithoutDependingOnLetterCase() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("JEDIDATA/BASE/ASSETS0.PK3", "primary"),
                source("JediData/Base/Assets1.Pk3", "secondary"),
                source("JediData/Base/Nested/file.dat", "nested"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles("JediData/Base/assets0.pk3", files);

        assertEquals("game-incoming/base/assets0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/base/assets1.pk3", staged.get(1).stagedRelativePath);
        assertEquals("game-incoming/base/Nested/file.dat", staged.get(2).stagedRelativePath);
    }

    @Test public void rejectsCaseCollidingStagedPaths() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("base/assets0.pk3", "primary"),
                source("base/Assets1.pk3", "one"),
                source("base/assets1.pk3", "two"));
        try {
            OpenJkGameDataStager.selectFiles("base/assets0.pk3", files);
            fail("Case-colliding staged paths must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("Duplicate case-insensitive"));
        }
    }

    @Test public void rejectsTraversalAndRequiresThePrimaryPackage() throws Exception {
        try {
            OpenJkGameDataStager.selectFiles("base/assets0.pk3", Arrays.asList(
                    source("base/assets0.pk3", "primary"),
                    source("base/../escape.dat", "unsafe")));
            fail("Traversal in the selected subtree must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("Unsafe"));
        }

        try {
            OpenJkGameDataStager.selectFiles("base/assets0.pk3", Arrays.asList(
                    source("base/assets1.pk3", "secondary")));
            fail("A staging set without assets0.pk3 must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("assets0.pk3"));
        }
    }

    @Test public void includesNestedFilesWhenTheMarkerIsAtTheImportRoot() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("assets0.pk3", "primary"),
                source("assets1.pk3", "secondary"),
                source("subdirectory/configs/default.cfg", "nested"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles("assets0.pk3", files);

        assertEquals(3, staged.size());
        assertEquals("game-incoming/base/subdirectory/configs/default.cfg",
                staged.get(2).stagedRelativePath);
        assertFalse(staged.get(2).stagedRelativePath.contains(".."));
    }

    private static OpenJkGameDataStager.SourceFile<String> source(String path, String token) {
        int slash = path.lastIndexOf('/');
        String name = slash < 0 ? path : path.substring(slash + 1);
        return new OpenJkGameDataStager.SourceFile<>(name, path, token);
    }
}
