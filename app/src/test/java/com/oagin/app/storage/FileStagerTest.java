package com.oagin.app.storage;

import org.junit.Test;

import java.io.File;
import java.io.IOException;

import static org.junit.Assert.assertEquals;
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
