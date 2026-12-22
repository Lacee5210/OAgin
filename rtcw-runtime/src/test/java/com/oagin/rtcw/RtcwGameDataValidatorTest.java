package com.oagin.rtcw;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.junit.Assert.*;

public class RtcwGameDataValidatorTest {
    @Rule public final TemporaryFolder temporary = new TemporaryFolder();

    @Test public void acceptsTheCompleteSinglePlayerCampaignSet() throws Exception {
        File root = temporary.newFolder("game-incoming");
        File main = new File(root, "main");
        assertTrue(main.mkdir());
        createPk3(new File(main, "pak0.pk3"), "maps/assault.bsp");
        for (int i = 1; i <= 4; i++) createPk3(new File(main, "sp_pak" + i + ".pk3"), "maps/sp" + i + ".bsp");

        assertEquals(main.getCanonicalFile(), RtcwGameDataValidator.validate(root));
    }

    @Test public void rejectsMissingSinglePlayerPak() throws Exception {
        File root = temporary.newFolder("game-incoming");
        File main = new File(root, "main");
        assertTrue(main.mkdir());
        createPk3(new File(main, "pak0.pk3"), "maps/assault.bsp");
        createPk3(new File(main, "sp_pak1.pk3"), "maps/sp1.bsp");
        createPk3(new File(main, "sp_pak2.pk3"), "maps/sp2.bsp");
        createPk3(new File(main, "sp_pak3.pk3"), "maps/sp3.bsp");

        try {
            RtcwGameDataValidator.validate(root);
            fail("Missing sp_pak4.pk3 must block RTCW launch.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("sp_pak4.pk3"));
        }
    }

    @Test public void rejectsCampaignWithoutPak0Marker() throws Exception {
        File root = temporary.newFolder("game-incoming");
        File main = new File(root, "main");
        assertTrue(main.mkdir());
        createPk3(new File(main, "pak0.pk3"), "maps/not-the-campaign.bsp");
        for (int i = 1; i <= 4; i++) createPk3(new File(main, "sp_pak" + i + ".pk3"), "maps/sp" + i + ".bsp");

        try {
            RtcwGameDataValidator.validate(root);
            fail("pak0.pk3 with no campaign marker must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("campaign marker"));
        }
    }

    @Test public void rejectsZipPathTraversalInsidePk3() throws Exception {
        File root = temporary.newFolder("game-incoming");
        File main = new File(root, "main");
        assertTrue(main.mkdir());
        createPk3(new File(main, "pak0.pk3"), "maps/assault.bsp");
        createPk3(new File(main, "sp_pak1.pk3"), "../escape.txt");
        for (int i = 2; i <= 4; i++) createPk3(new File(main, "sp_pak" + i + ".pk3"), "maps/sp" + i + ".bsp");

        try {
            RtcwGameDataValidator.validate(root);
            fail("Path traversal in a PK3 must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("unsafe archive path"));
        }
    }

    @Test public void rejectsCaseCollidingPk3Entries() throws Exception {
        File archive = temporary.newFile("duplicate.pk3");
        try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(archive))) {
            put(zip, "maps/assault.bsp");
            put(zip, "MAPS/ASSAULT.BSP");
        }
        try {
            RtcwGameDataValidator.validatePk3(archive, true);
            fail("Case-colliding ZIP entries must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("duplicate case-insensitive"));
        }
    }

    @Test public void rejectsInvalidPathForms() {
        assertFalse(RtcwGameDataValidator.isSafeEntryPath("/absolute/file"));
        assertFalse(RtcwGameDataValidator.isSafeEntryPath("../escape"));
        assertFalse(RtcwGameDataValidator.isSafeEntryPath("maps/../escape"));
        assertFalse(RtcwGameDataValidator.isSafeEntryPath("maps\\\\escape"));
        assertFalse(RtcwGameDataValidator.isSafeEntryPath("C:/absolute"));
        assertFalse(RtcwGameDataValidator.isSafeEntryPath("maps/" + (char) 1 + "bad"));
        assertTrue(RtcwGameDataValidator.isSafeEntryPath("maps/assault.bsp"));
    }

    @Test public void rejectsTruncatedOrNonZipPk3() throws Exception {
        File archive = temporary.newFile("truncated.pk3");
        try (FileOutputStream stream = new FileOutputStream(archive)) {
            stream.write("not a zip archive".getBytes(StandardCharsets.US_ASCII));
        }
        try {
            RtcwGameDataValidator.validatePk3(archive, false);
            fail("Invalid PK3 archive must be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("valid PK3/ZIP"));
        }
    }

    private static void createPk3(File archive, String entry) throws IOException {
        try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(archive))) {
            put(zip, entry);
        }
    }

    private static void put(ZipOutputStream zip, String name) throws IOException {
        zip.putNextEntry(new ZipEntry(name));
        zip.write("fixture".getBytes(StandardCharsets.US_ASCII));
        zip.closeEntry();
    }
}