package com.oagin.app.storage;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import static org.junit.Assert.*;

public class OAginStorageLayoutTest {
    @Rule public TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test public void ensureStructureCreatesGameFoldersAndPublicLog() throws Exception {
        File storageRoot = temporaryFolder.newFolder("shared");
        File oagin = OAginStorageLayout.ensureStructure(storageRoot);

        assertEquals(new File(storageRoot, "OAgin").getCanonicalFile(), oagin);
        assertTrue(new File(oagin, "Games").isDirectory());
        assertTrue(new File(oagin, "Logs").isDirectory());
        assertTrue(new File(oagin, "Logs/oagin.log").isFile());
        assertTrue(new File(oagin, "README.txt").isFile());
        assertTrue(new File(oagin, ".nomedia").isFile());
        assertTrue(new File(oagin, "Games/.nomedia").isFile());

        for (String relative : OAginStorageLayout.gameDirectories()) {
            assertTrue("Missing Games/" + relative, new File(oagin, "Games/" + relative).isDirectory());
        }
    }

    @Test public void ensureStructureIsIdempotentAndPreservesExistingUserFiles() throws Exception {
        File storageRoot = temporaryFolder.newFolder("shared");
        File oagin = OAginStorageLayout.ensureStructure(storageRoot);
        File readme = new File(oagin, "README.txt");
        Files.write(readme.toPath(), "user-edited".getBytes(StandardCharsets.UTF_8));
        File gameFile = new File(oagin, "Games/DOOM II/doom2.wad");
        Files.write(gameFile.toPath(), new byte[]{1, 2, 3, 4});

        File again = OAginStorageLayout.ensureStructure(storageRoot);

        assertEquals(oagin.getCanonicalPath(), again.getCanonicalPath());
        assertEquals("user-edited", new String(Files.readAllBytes(readme.toPath()), StandardCharsets.UTF_8));
        assertArrayEquals(new byte[]{1, 2, 3, 4}, Files.readAllBytes(gameFile.toPath()));
        assertTrue(new File(oagin, "Logs/oagin.log").isFile());
    }

    @Test public void ensureStructureRejectsMissingStorageRoot() throws Exception {
        try {
            OAginStorageLayout.ensureStructure(new File(temporaryFolder.getRoot(), "missing"));
            fail("A missing shared storage root must be rejected.");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("not available"));
        }
    }
}
