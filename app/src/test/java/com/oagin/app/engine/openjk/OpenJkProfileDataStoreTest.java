package com.oagin.app.engine.openjk;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class OpenJkProfileDataStoreTest {
    @Rule public TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test public void createsMissingGameIncomingAndBaseDirectories() throws Exception {
        File session = temporaryFolder.newFolder("profile");
        OpenJkProfileDataStore.Layout layout = OpenJkProfileDataStore.resolve(session);

        assertTrue(layout.gameRootDirectory.isDirectory());
        assertTrue(layout.baseDirectory.isDirectory());
        assertFalse(layout.gameRootDirectoryExisted);
        assertFalse(layout.baseDirectoryExisted);
    }

    @Test public void reusesExistingBaseDirectoryWithoutChangingItsFiles() throws Exception {
        File session = temporaryFolder.newFolder("existing-profile");
        File existingBase = new File(session, "game-incoming/base");
        assertTrue(existingBase.mkdirs());
        File existingArchive = new File(existingBase, "assets0.pk3");
        byte[] bytes = "existing-game-data".getBytes(StandardCharsets.UTF_8);
        Files.write(existingArchive.toPath(), bytes);
        long modified = existingArchive.lastModified();

        OpenJkProfileDataStore.Layout layout = OpenJkProfileDataStore.resolve(session);

        assertTrue(layout.gameRootDirectoryExisted);
        assertTrue(layout.baseDirectoryExisted);
        assertEquals(existingBase.getCanonicalFile(), layout.baseDirectory.getCanonicalFile());
        assertTrue(java.util.Arrays.equals(bytes, Files.readAllBytes(existingArchive.toPath())));
        assertEquals(modified, existingArchive.lastModified());
    }

    @Test public void rejectsAFileWhereGameIncomingDirectoryMustBe() throws Exception {
        File session = temporaryFolder.newFolder("invalid-root");
        File conflict = new File(session, "game-incoming");
        assertTrue(conflict.createNewFile());
        try {
            OpenJkProfileDataStore.resolve(session);
            fail("A file cannot be accepted as game-incoming/.");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("Unsafe") || expected.getMessage().contains("not a directory"));
        }
    }

    @Test public void rejectsAFileWhereBaseDirectoryMustBe() throws Exception {
        File session = temporaryFolder.newFolder("invalid-base");
        File root = new File(session, "game-incoming");
        assertTrue(root.mkdirs());
        File conflict = new File(root, "base");
        assertTrue(conflict.createNewFile());
        try {
            OpenJkProfileDataStore.resolve(session);
            fail("A file cannot be accepted as base/.");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("Unsafe") || expected.getMessage().contains("not a directory"));
        }
    }

    @Test public void removesOnlyEmptyDirectoriesCreatedByAFailedFirstImport() throws Exception {
        File session = temporaryFolder.newFolder("rollback-profile");
        OpenJkProfileDataStore.Layout layout = OpenJkProfileDataStore.resolve(session);
        OpenJkProfileDataStore.removeEmptyCreatedDirectories(layout);
        assertFalse(layout.baseDirectory.exists());
        assertFalse(layout.gameRootDirectory.exists());

        File existingSession = temporaryFolder.newFolder("keep-existing-profile");
        File existingBase = new File(existingSession, "game-incoming/base");
        assertTrue(existingBase.mkdirs());
        File sentinel = new File(existingBase, "keep.txt");
        Files.write(sentinel.toPath(), new byte[]{1, 2, 3});
        OpenJkProfileDataStore.Layout existingLayout = OpenJkProfileDataStore.resolve(existingSession);
        OpenJkProfileDataStore.removeEmptyCreatedDirectories(existingLayout);
        assertTrue(sentinel.isFile());
    }
}
