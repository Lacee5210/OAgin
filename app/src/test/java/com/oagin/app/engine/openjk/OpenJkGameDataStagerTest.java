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
                source("GameData/Jedi Knight II/base/assets0.pk3", "assets0"),
                source("GameData/Jedi Knight II/base/assets1.pk3", "assets1"),
                source("GameData/Jedi Knight II/base/Textures/Custom/extra.pk3", "nested"),
                source("GameData/Jedi Knight II/README.txt", "outside"),
                source("GameData/Jedi Academy/base/assets0.pk3", "other"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles("GameData/Jedi Knight II/base/assets0.pk3", files);

        assertEquals(3, staged.size());
        assertEquals("game-incoming/base/assets0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/base/assets1.pk3", staged.get(1).stagedRelativePath);
        assertEquals("game-incoming/base/Textures/Custom/extra.pk3", staged.get(2).stagedRelativePath);
        assertEquals("nested", staged.get(2).source);
    }

    @Test public void mapsAnArbitrarilyNamedInstallRootButRequiresItsBaseDirectory() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("Custom Jedi Install/Jedi Academy/GameData/base/assets0.pk3", "primary"),
                source("Custom Jedi Install/Jedi Academy/GameData/base/assets2.pk3", "academy"),
                source("Custom Jedi Install/Jedi Academy/GameData/base/shaders/subdir/example.pk3", "nested"),
                source("Custom Jedi Install/Jedi Academy/README.txt", "outside"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles(
                        "Custom Jedi Install/Jedi Academy/GameData/base/assets0.pk3", files);

        assertEquals(3, staged.size());
        assertEquals("game-incoming/base/assets0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/base/assets2.pk3", staged.get(1).stagedRelativePath);
        assertEquals("game-incoming/base/shaders/subdir/example.pk3", staged.get(2).stagedRelativePath);
    }

    @Test public void matchesTheBaseDirectoryWithoutDependingOnLetterCase() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("JEDIDATA/JEDI KNIGHT II/BASE/ASSETS0.PK3", "primary"),
                source("JediData/Jedi Knight II/Base/Assets1.Pk3", "secondary"),
                source("JediData/Jedi Knight II/Base/Nested/file.dat", "nested"));

        List<OpenJkGameDataStager.StagedFile<String>> staged =
                OpenJkGameDataStager.selectFiles(
                        "JediData/Jedi Knight II/Base/assets0.pk3", files);

        assertEquals("game-incoming/base/assets0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/base/assets1.pk3", staged.get(1).stagedRelativePath);
        assertEquals("game-incoming/base/Nested/file.dat", staged.get(2).stagedRelativePath);
    }

    @Test public void rejectsCaseCollidingStagedPaths() throws Exception {
        List<OpenJkGameDataStager.SourceFile<String>> files = Arrays.asList(
                source("Jedi Knight II/base/assets0.pk3", "primary"),
                source("Jedi Knight II/base/Assets1.pk3", "one"),
                source("Jedi Knight II/base/assets1.pk3", "two"));
        try {
            OpenJkGameDataStager.selectFiles("Jedi Knight II/base/assets0.pk3", files);
            fail("Case-colliding staged paths must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("Duplicate case-insensitive"));
        }
    }

    @Test public void rejectsTraversalAndRequiresThePrimaryPackage() throws Exception {
        try {
            OpenJkGameDataStager.selectFiles("Jedi Knight II/base/assets0.pk3", Arrays.asList(
                    source("Jedi Knight II/base/assets0.pk3", "primary"),
                    source("Jedi Knight II/base/../escape.dat", "unsafe")));
            fail("Traversal in the selected subtree must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("Unsafe"));
        }

        try {
            OpenJkGameDataStager.selectFiles("Jedi Knight II/base/assets0.pk3", Arrays.asList(
                    source("Jedi Knight II/base/assets1.pk3", "secondary")));
            fail("A staging set without assets0.pk3 must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("assets0.pk3"));
        }
    }

    @Test public void rejectsAnAssetsZeroMarkerOutsideTheBaseDirectory() throws Exception {
        try {
            OpenJkGameDataStager.selectFiles("Jedi Academy/assets0.pk3", Arrays.asList(
                    source("Jedi Academy/assets0.pk3", "primary")));
            fail("The title-folder root must not replace its required base/ subdirectory.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("directly inside"));
        }
    }

    @Test public void rejectsAnAssetsZeroMarkerAtTheSelectedRoot() throws Exception {
        try {
            OpenJkGameDataStager.selectFiles("assets0.pk3", Arrays.asList(
                    source("assets0.pk3", "primary")));
            fail("A selected file or base-only folder cannot satisfy the legacy title/base layout.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("base/"));
        }
    }

    private static OpenJkGameDataStager.SourceFile<String> source(String path, String token) {
        int slash = path.lastIndexOf('/');
        String name = slash < 0 ? path : path.substring(slash + 1);
        return new OpenJkGameDataStager.SourceFile<>(name, path, token);
    }
}
