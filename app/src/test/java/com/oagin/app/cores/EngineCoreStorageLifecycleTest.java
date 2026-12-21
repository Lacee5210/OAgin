package com.oagin.app.cores;

import org.junit.Test;

import java.io.File;
import java.nio.file.Files;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class EngineCoreStorageLifecycleTest {
    @Test
    public void cleanupDeletesEveryInactiveVersionExceptOneLoadedByCurrentProcess() throws Exception {
        File root = Files.createTempDirectory("oagin-core-cleanup-").toFile();
        try {
            File engine = new File(root, "fteqw");
            File oldLoaded = new File(engine, "100");
            File obsolete = new File(engine, "101");
            File active = new File(engine, "102");
            assertTrue(oldLoaded.mkdirs());
            assertTrue(obsolete.mkdirs());
            assertTrue(active.mkdirs());

            int removed = EngineCoreInstaller.cleanupOldVersions(engine, "102", "100");

            assertTrue("The obsolete non-loaded version should be deleted.", removed == 1);
            assertTrue(oldLoaded.isDirectory());
            assertFalse(obsolete.exists());
            assertTrue(active.isDirectory());
        } finally {
            deleteRecursively(root);
        }
    }

    @Test
    public void removalDeletesOnlyTheSelectedEngineCoreDirectory() throws Exception {
        File root = Files.createTempDirectory("oagin-core-remove-").toFile();
        try {
            File engine = new File(root, "quake4");
            File payload = new File(engine, "123/payload");
            assertTrue(payload.mkdirs());
            assertTrue(new File(payload, "libquake4.so").createNewFile());
            File sibling = new File(root, "fteqw");
            assertTrue(sibling.mkdirs());
            assertTrue(new File(sibling, "active-core.json").createNewFile());

            assertTrue(EngineCoreInstaller.removeCoreDirectory(root, "quake4", null));

            assertFalse(engine.exists());
            assertTrue("A different engine Core must remain installed.", sibling.isDirectory());
        } finally {
            deleteRecursively(root);
        }
    }

    @Test(expected = java.io.IOException.class)
    public void refusesToRemoveCoreLoadedInCurrentProcess() throws Exception {
        File root = Files.createTempDirectory("oagin-core-loaded-").toFile();
        try {
            File engine = new File(root, "fteqw");
            assertTrue(engine.mkdirs());
            EngineCoreInstaller.removeCoreDirectory(root, "fteqw", "100");
        } finally {
            deleteRecursively(root);
        }
    }

    private static void deleteRecursively(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) deleteRecursively(child);
        file.delete();
    }
}
