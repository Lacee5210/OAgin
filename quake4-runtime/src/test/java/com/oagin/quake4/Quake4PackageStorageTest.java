package com.oagin.quake4;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

/** Regression tests for Android private-storage path aliases and symlink rejection. */
public final class Quake4PackageStorageTest {
    @Rule
    public final TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test
    public void canonicalizesSystemManagedParentAliasForFilesDirectory() throws Exception {
        File realAppData = temporaryFolder.newFolder("real-app-data");
        File actualFiles = new File(realAppData, "files");
        assertTrue(actualFiles.mkdir());

        Path userAlias = temporaryFolder.getRoot().toPath().resolve("android-user-path");
        Files.createSymbolicLink(userAlias, realAppData.toPath());
        File contextFilesDir = new File(userAlias.toFile(), "files");

        // The parent path is aliased; the final app-owned "files" entry is not a link.
        assertFalse(Files.isSymbolicLink(contextFilesDir.toPath()));
        File canonical = Quake4PackageStorage.canonicalPrivateRoot(contextFilesDir);
        assertEquals(actualFiles.getCanonicalFile(), canonical);
    }

    @Test
    public void rejectsFilesDirectoryThatIsItselfASymbolicLink() throws Exception {
        File actualFiles = temporaryFolder.newFolder("actual-files");
        Path filesAlias = temporaryFolder.getRoot().toPath().resolve("files-link");
        Files.createSymbolicLink(filesAlias, actualFiles.toPath());

        assertTrue(Files.isSymbolicLink(filesAlias));
        assertThrows(IOException.class,
                () -> Quake4PackageStorage.canonicalPrivateRoot(filesAlias.toFile()));
    }

    @Test
    public void rejectsMissingOrNonDirectoryFilesRoot() throws Exception {
        File notDirectory = new File(temporaryFolder.getRoot(), "not-a-directory");
        assertTrue(notDirectory.createNewFile());
        assertThrows(IOException.class,
                () -> Quake4PackageStorage.canonicalPrivateRoot(notDirectory));
    }
}
