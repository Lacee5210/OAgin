package com.oagin.app.engine.xash3d;

import com.oagin.app.engine.EngineLaunchRequest;

import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.junit.Rule;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Collections;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class Xash3dLaunchPlanTest {
    @Rule public TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test public void buildsHalfLifeLaunchPlanOnlyFromValidPrivatePakFiles() throws Exception {
        File root = temporaryFolder.newFolder("goldsrc");
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"));
        writePak(new File(valve, "pak1.pak"));

        Xash3dLaunchPlan plan = Xash3dLaunchPlan.create(new EngineLaunchRequest(
                "xash3d", "half-life", root, new File(valve, "pak0.pak"),
                Collections.emptyList(), "Default"));
        assertEquals("valve", plan.gameDirectoryName);
        assertEquals("valve", plan.baseGameDirectoryName);
        assertEquals(root.getCanonicalFile(), plan.gameRoot);
        assertEquals("-console -log", plan.toArgumentString());
    }

    @Test public void blueShiftUsesValveAsBaseAndPassesTheModDirectorySwitch() throws Exception {
        File root = temporaryFolder.newFolder("blueshift");
        File valve = new File(root, "valve");
        File bshift = new File(root, "bshift");
        assertTrue(valve.mkdirs());
        assertTrue(bshift.mkdirs());
        writePak(new File(valve, "pak0.pak"));
        writePak(new File(valve, "pak1.pak")); // Base Half-Life pak1 is required for expansions.
        writePak(new File(bshift, "pak0.pak")); // pak1 is optional in the selected mod directory.

        Xash3dLaunchPlan plan = Xash3dLaunchPlan.create(new EngineLaunchRequest(
                "xash3d", "half-life-blueshift", root, new File(bshift, "pak0.pak"),
                Collections.emptyList(), "Blue Shift"));
        assertEquals("bshift", plan.gameDirectoryName);
        assertEquals("valve", plan.baseGameDirectoryName);
        assertEquals("-game bshift -console -log", plan.toArgumentString());
    }

    @Test public void opposingForceIsBlockedUntilItsSeparateArm64GameLibrariesAreManaged() throws Exception {
        File root = temporaryFolder.newFolder("opfor-libs");
        File gearbox = new File(root, "gearbox");
        assertTrue(gearbox.mkdirs());
        writePak(new File(gearbox, "pak0.pak"));
        writePak(new File(gearbox, "pak1.pak"));
        try {
            Xash3dLaunchPlan.create(new EngineLaunchRequest("xash3d", "half-life-opfor", root,
                    new File(gearbox, "pak0.pak"), Collections.emptyList(), "Opposing Force"));
            fail("Opposing Force must not launch before its ARM64 game-library import exists.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("hlsdk-mega-build"));
        }
    }

    @Test public void expansionRequiresBaseHalfLifePakFiles() throws Exception {
        File root = temporaryFolder.newFolder("opfor");
        File bshift = new File(root, "bshift");
        File valve = new File(root, "valve");
        assertTrue(bshift.mkdirs());
        assertTrue(valve.mkdirs());
        writePak(new File(bshift, "pak0.pak")); // Blue Shift commonly needs only pak0 in its own directory.
        writePak(new File(valve, "pak0.pak"));
        try {
            Xash3dLaunchPlan.create(new EngineLaunchRequest("xash3d", "half-life-blueshift", root,
                    new File(bshift, "pak0.pak"), Collections.emptyList(), "Default"));
            fail("Missing base pak1 must block an expansion launch.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("valve/pak1.pak"));
        }
    }

    @Test public void rejectsNonPakFileEvenWhenNamedPak0() throws Exception {
        File root = temporaryFolder.newFolder("badpak");
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        byte[] invalidHeader = new byte[76];
        invalidHeader[0] = 'N'; invalidHeader[1] = 'O'; invalidHeader[2] = 'P'; invalidHeader[3] = 'E';
        writeBytes(new File(valve, "pak0.pak"), invalidHeader);
        writePak(new File(valve, "pak1.pak"));
        assertFails(root, "half-life", new File(valve, "pak0.pak"), "Invalid GoldSrc PAK header");
    }

    @Test public void rejectsMalformedOptionalPak1WhenItIsPresent() throws Exception {
        File root = temporaryFolder.newFolder("bad-optional-pak1");
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"));
        byte[] invalid = new byte[76];
        invalid[0] = 'N'; invalid[1] = 'O'; invalid[2] = 'P'; invalid[3] = 'E';
        writeBytes(new File(valve, "pak1.pak"), invalid);
        assertFails(root, "half-life", new File(valve, "pak0.pak"), "Invalid GoldSrc PAK header");
    }

    @Test public void rejectsOutOfBoundsPakDirectory() throws Exception {
        File root = temporaryFolder.newFolder("badbounds");
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"));
        writePak(new File(valve, "pak1.pak"));
        byte[] invalidBounds = new byte[76];
        invalidBounds[0] = 'P'; invalidBounds[1] = 'A'; invalidBounds[2] = 'C'; invalidBounds[3] = 'K';
        invalidBounds[4] = (byte) 0xff; invalidBounds[5] = (byte) 0xff;
        invalidBounds[6] = (byte) 0xff; invalidBounds[7] = (byte) 0x7f;
        invalidBounds[8] = 64;
        writeBytes(new File(valve, "pak0.pak"), invalidBounds);
        assertFails(root, "half-life", new File(valve, "pak0.pak"), "PAK directory bounds");
    }


    @Test public void rejectsPakEntriesWithUnsafeInternalPaths() throws Exception {
        File root = temporaryFolder.newFolder("unsafe-pak-entry");
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"), "../outside.cfg", 12, 1);
        assertFails(root, "half-life", new File(valve, "pak0.pak"), "unsafe file path");
    }

    @Test public void rejectsPakEntriesOutsideThePackageDataRegion() throws Exception {
        File root = temporaryFolder.newFolder("pak-entry-bounds");
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"), "maps/test.bsp", 0xfffffff0L, 32);
        assertFails(root, "half-life", new File(valve, "pak0.pak"), "out-of-bounds file entry");
    }

    @Test public void rejectsArchiveOnlyModsUntilGoldSrcModDirectoriesAreImplemented() throws Exception {
        File root = validHalfLifeRoot("mods");
        File mod = new File(root, "example.pk3");
        writeBytes(mod, new byte[]{1,2,3});
        try {
            Xash3dLaunchPlan.create(new EngineLaunchRequest("xash3d", "half-life", root,
                    new File(root, "valve/pak0.pak"), Collections.singletonList(mod), "Default"));
            fail("Archive-only GoldSrc mod must not be silently ignored.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("game/mod directory"));
        }
    }

    @Test public void rejectsGameDirectoryTraversal() throws Exception {
        File root = temporaryFolder.newFolder("traversal");
        File outside = temporaryFolder.newFolder("outside");
        File valve = new File(outside, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"));
        writePak(new File(valve, "pak1.pak"));
        try {
            Xash3dLaunchPlan.create(new EngineLaunchRequest("xash3d", "half-life", root,
                    new File(valve, "pak0.pak"), Collections.emptyList(), "Default"));
            fail("Game directory must be inside the selected root.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("Required game directory"));
        }
    }

    @Test public void rejectsUnknownGameAndWrongEngine() throws Exception {
        File root = validHalfLifeRoot("unknown");
        assertPlanFails(new EngineLaunchRequest("fteqw", "half-life", root, null,
                Collections.emptyList(), "Default"));
        assertPlanFails(new EngineLaunchRequest("xash3d", "quake1", root, null,
                Collections.emptyList(), "Default"));
    }

    private File validHalfLifeRoot(String name) throws Exception {
        File root = temporaryFolder.newFolder(name);
        File valve = new File(root, "valve");
        assertTrue(valve.mkdirs());
        writePak(new File(valve, "pak0.pak"));
        writePak(new File(valve, "pak1.pak"));
        return root;
    }

    private void assertFails(File root, String gameId, File primary, String message) throws Exception {
        try {
            Xash3dLaunchPlan.create(new EngineLaunchRequest("xash3d", gameId, root,
                    primary, Collections.emptyList(), "Default"));
            fail("Invalid game data should be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage(), expected.getMessage().contains(message));
        }
    }

    private void assertPlanFails(EngineLaunchRequest request) throws Exception {
        try { Xash3dLaunchPlan.create(request); fail("Invalid request should be rejected."); }
        catch (IOException expected) { assertTrue(!expected.getMessage().isEmpty()); }
    }

    private static void writePak(File file) throws IOException {
        writePak(file, "dummy.txt", 0, 0);
    }

    private static void writePak(File file, String path, long offset, long size) throws IOException {
        byte[] bytes = new byte[76];
        bytes[0] = 'P'; bytes[1] = 'A'; bytes[2] = 'C'; bytes[3] = 'K';
        bytes[4] = 12; bytes[8] = 64;
        byte[] name = path.getBytes(java.nio.charset.StandardCharsets.ISO_8859_1);
        System.arraycopy(name, 0, bytes, 12, Math.min(name.length, 56));
        for (int i = 0; i < 4; i++) {
            bytes[68 + i] = (byte) (offset >>> (8 * i));
            bytes[72 + i] = (byte) (size >>> (8 * i));
        }
        writeBytes(file, bytes);
    }

    private static void writeBytes(File file, byte[] bytes) throws IOException {
        try (FileOutputStream output = new FileOutputStream(file)) { output.write(bytes); }
    }
}
