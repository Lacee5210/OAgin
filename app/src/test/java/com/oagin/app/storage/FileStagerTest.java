package com.oagin.app.storage;

import org.junit.Test;

import java.io.File;
import java.io.IOException;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class FileStagerTest {
    @Test public void normalizesSafeNestedRelativePaths() throws Exception {
        String actual = FileStager.sanitizeRelativePath("Quake\\id1\\pak0.pak");
        assertEquals("Quake" + File.separator + "id1" + File.separator + "pak0.pak", actual);
    }

    @Test public void rejectsTraversalAndAbsolutePaths() throws Exception {
        assertRejected("../escape.pk3");
        assertRejected("mods/../../escape.pk3");
        assertRejected("/storage/emulated/0/game.wad");
        assertRejected("C:\\games\\mod.pk3");
        assertRejected("~/private/mod.pk3");
        assertRejected("mods/./mod.pk3");
        assertRejected("mods/");
    }

    @Test public void rejectsNullEmptyAndOverlongPaths() throws Exception {
        assertRejected(null);
        assertRejected("   ");
        assertRejected("mods/\u0000bad.pk3");
        assertRejected(repeat("a/", 33) + "mod.pk3");
        assertRejected(repeat("x", 1025) + ".pk3");
    }

    @Test public void launchCacheKeyChangesWhenLibraryScanRevisionChanges() throws Exception {
        FileStager.CacheSource source = new FileStager.CacheSource(
                "game-incoming/base/pak0.pak", "content://games/pak0", 4096L, 123456L);
        String first = FileStager.buildSourceCacheKey(
                java.util.Collections.singletonList(source), 100L);
        String afterExplicitRescan = FileStager.buildSourceCacheKey(
                java.util.Collections.singletonList(source), 101L);
        assertFalse(first.equals(afterExplicitRescan));
    }

    @Test public void launchCacheKeyIncludesSourceUriSizeAndModificationMetadata() throws Exception {
        FileStager.CacheSource original = new FileStager.CacheSource(
                "game-incoming/id1/pak0.pak", "content://games/pak0", 4096L, 123456L);
        FileStager.CacheSource moved = new FileStager.CacheSource(
                "game-incoming/id1/pak0.pak", "content://games/new-pak0", 4096L, 123456L);
        FileStager.CacheSource resized = new FileStager.CacheSource(
                "game-incoming/id1/pak0.pak", "content://games/pak0", 8192L, 123456L);
        FileStager.CacheSource changed = new FileStager.CacheSource(
                "game-incoming/id1/pak0.pak", "content://games/pak0", 4096L, 654321L);
        String key = FileStager.buildSourceCacheKey(java.util.Collections.singletonList(original), 7L);
        assertFalse(key.equals(FileStager.buildSourceCacheKey(java.util.Collections.singletonList(moved), 7L)));
        assertFalse(key.equals(FileStager.buildSourceCacheKey(java.util.Collections.singletonList(resized), 7L)));
        assertFalse(key.equals(FileStager.buildSourceCacheKey(java.util.Collections.singletonList(changed), 7L)));
    }

    @Test public void launchCacheKeyIsStableForUnchangedSourceListAndRevision() throws Exception {
        java.util.List<FileStager.CacheSource> sources = java.util.Arrays.asList(
                new FileStager.CacheSource("game-incoming/base/pak0.pak", "content://games/pak0", 4096L, 123L),
                new FileStager.CacheSource("game-incoming/base/pak1.pak", "content://games/pak1", 8192L, 456L));
        assertEquals(FileStager.buildSourceCacheKey(sources, 55L),
                FileStager.buildSourceCacheKey(sources, 55L));
    }

    private static void assertRejected(String path) throws Exception {
        try {
            FileStager.sanitizeRelativePath(path);
            fail("Expected unsafe path to be rejected: " + path);
        } catch (IOException expected) {
            assertTrue(expected.getMessage() != null && !expected.getMessage().isEmpty());
        }
    }

    private static String repeat(String value, int count) {
        StringBuilder result = new StringBuilder();
        for (int i = 0; i < count; i++) result.append(value);
        return result.toString();
    }
}
