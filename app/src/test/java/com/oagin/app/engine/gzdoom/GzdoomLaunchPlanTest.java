package com.oagin.app.engine.gzdoom;

import com.oagin.app.engine.EngineLaunchRequest;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.Collections;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class GzdoomLaunchPlanTest {
    private File root;

    @Before public void setUp() throws Exception {
        root = new File(System.getProperty("java.io.tmpdir"), "oagin-gzdoom-test-" + System.nanoTime());
        assertTrue(root.mkdirs());
    }

    @After public void tearDown() {
        delete(root);
    }

    @Test public void buildsIwadsAndModsInProfileOrder() throws Exception {
        File iwad = create("game/iwad.wad", "IWAD");
        File brutal = create("mods/brutal.pk3", "PK3!");
        File patch = create("mods/patch.deh", "Patch File");
        GzdoomLaunchPlan plan = GzdoomLaunchPlan.create(new EngineLaunchRequest(
                "gzdoom", "doom2", root, iwad, Arrays.asList(brutal, patch), "Test"));
        assertEquals(Arrays.asList("-iwad", iwad.getCanonicalPath(), "-file", brutal.getCanonicalPath(),
                "-deh", patch.getCanonicalPath()), plan.arguments);
        assertTrue(plan.toCommandLine().contains("-iwad"));
        assertFalse(plan.toCommandLine().contains("\n"));
    }

    @Test public void emptyModListIsAllowed() throws Exception {
        File iwad = create("game/iwad.wad", "IWAD");
        GzdoomLaunchPlan plan = GzdoomLaunchPlan.create(new EngineLaunchRequest(
                "gzdoom", "freedoom", root, iwad, Collections.emptyList(), "Default"));
        assertEquals(2, plan.arguments.size());
    }

    @Test public void rejectsNonIwadHeader() throws Exception {
        File iwad = create("game/iwad.wad", "PWAD");
        expectRejected(new EngineLaunchRequest("gzdoom", "doom2", root, iwad,
                Collections.emptyList(), "Default"), "IWAD header");
    }

    @Test public void rejectsUnsupportedGameId() throws Exception {
        File iwad = create("game/iwad.wad", "IWAD");
        expectRejected(new EngineLaunchRequest("gzdoom", "quake1", root, iwad,
                Collections.emptyList(), "Default"), "does not declare support");
    }

    @Test public void rejectsModOutsidePrivateStagingDirectory() throws Exception {
        File iwad = create("game/iwad.wad", "IWAD");
        File outside = new File(root.getParentFile(), "outside-" + System.nanoTime() + ".pk3");
        write(outside, "PK3!");
        try {
            expectRejected(new EngineLaunchRequest("gzdoom", "doom2", root, iwad,
                    Collections.singletonList(outside), "Default"), "outside");
        } finally {
            outside.delete();
        }
    }

    @Test public void rejectsPathsWithSpacesBecauseUpstreamParserSplitsOnSpaces() throws Exception {
        File spacedRoot = new File(root.getParentFile(), "oagin space " + System.nanoTime());
        assertTrue(spacedRoot.mkdirs());
        try {
            File iwad = new File(spacedRoot, "iwad.wad");
            write(iwad, "IWAD");
            expectRejected(new EngineLaunchRequest("gzdoom", "doom2", spacedRoot, iwad,
                    Collections.emptyList(), "Default"), "whitespace");
        } finally {
            delete(spacedRoot);
        }
    }

    @Test public void rejectsDuplicateActiveFile() throws Exception {
        File iwad = create("game/iwad.wad", "IWAD");
        File mod = create("mods/extra.pk3", "PK3!");
        expectRejected(new EngineLaunchRequest("gzdoom", "doom2", root, iwad,
                Arrays.asList(mod, mod), "Default"), "more than once");
    }

    private File create(String relative, String content) throws Exception {
        File file = new File(root, relative);
        File parent = file.getParentFile();
        if (!parent.exists()) assertTrue(parent.mkdirs());
        write(file, content);
        return file;
    }

    private static void write(File file, String content) throws Exception {
        try (FileOutputStream output = new FileOutputStream(file)) {
            output.write(content.getBytes("US-ASCII"));
        }
    }

    private static void expectRejected(EngineLaunchRequest request, String expectedMessage) throws Exception {
        try {
            GzdoomLaunchPlan.create(request);
            fail("Expected launch request to be rejected.");
        } catch (IOException expected) {
            assertTrue("Unexpected error: " + expected.getMessage(), expected.getMessage().contains(expectedMessage));
        }
    }

    private static void delete(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) delete(child);
        file.delete();
    }
}
