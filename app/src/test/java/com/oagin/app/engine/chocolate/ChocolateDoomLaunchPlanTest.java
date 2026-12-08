package com.oagin.app.engine.chocolate;

import com.oagin.app.engine.EngineLaunchRequest;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.Collections;

import static org.junit.Assert.*;

public class ChocolateDoomLaunchPlanTest {
    @Rule public TemporaryFolder temporary = new TemporaryFolder();

    @Test public void mapsEverySupportedTitleToItsNativeEntrypoint() {
        assertEquals("cdoom", ChocolateDoomRuntimeSpec.engineLibraryForGame("doom1"));
        assertEquals("cdoom", ChocolateDoomRuntimeSpec.engineLibraryForGame("doom2"));
        assertEquals("cdoom", ChocolateDoomRuntimeSpec.engineLibraryForGame("freedoom"));
        assertEquals("cdoom", ChocolateDoomRuntimeSpec.engineLibraryForGame("finaldoom-tnt"));
        assertEquals("cdoom", ChocolateDoomRuntimeSpec.engineLibraryForGame("finaldoom-plutonia"));
        assertEquals("cheretic", ChocolateDoomRuntimeSpec.engineLibraryForGame("heretic"));
        assertEquals("chexen", ChocolateDoomRuntimeSpec.engineLibraryForGame("hexen"));
        assertEquals("cstrife", ChocolateDoomRuntimeSpec.engineLibraryForGame("strife"));
        assertNull(ChocolateDoomRuntimeSpec.engineLibraryForGame("hexen2"));
    }

    @Test public void createsArgvForIwadWadDehAndBexInProfileOrder() throws Exception {
        File root = new File(temporary.getRoot(), "profile");
        File gameDir = new File(root, "game");
        File modsDir = new File(root, "mods");
        assertTrue(gameDir.mkdirs());
        assertTrue(modsDir.mkdirs());
        File iwad = new File(gameDir, "iwad.wad");
        writeWad(iwad, "IWAD");
        File pwad = new File(modsDir, "mod_000.wad");
        writeWad(pwad, "PWAD");
        File deh = new File(modsDir, "mod_001.deh");
        write(deh, "Patch File for DeHackEd v3.0\n");
        File bex = new File(modsDir, "mod_002.bex");
        write(bex, "Patch File for DeHackEd v3.0\nDoom version = 21\n");

        ChocolateDoomLaunchPlan plan = ChocolateDoomLaunchPlan.create(new EngineLaunchRequest(
                "chocolate-doom", "doom2", root, iwad, Arrays.asList(pwad, deh, bex), "Test profile"));

        assertEquals("cdoom", plan.nativeEngineLibrary);
        assertTrue(plan.arguments.contains("-iwad"));
        assertTrue(plan.arguments.contains(iwad.getCanonicalPath()));
        assertTrue(plan.arguments.contains("-savedir"));
        assertEquals(1, Collections.frequency(plan.arguments, "-file"));
        assertEquals(2, Collections.frequency(plan.arguments, "-deh"));
        assertTrue(plan.arguments.indexOf(pwad.getCanonicalPath()) < plan.arguments.indexOf(deh.getCanonicalPath()));
        assertTrue(plan.arguments.indexOf(deh.getCanonicalPath()) < plan.arguments.indexOf(bex.getCanonicalPath()));
        assertTrue(plan.configFile.getPath().contains("user_files"));
        assertTrue(plan.saveDirectory.getPath().contains("savegames"));
    }

    @Test public void acceptsSmallNonemptyPatchFilesAndRejectsTruncatedWads() throws Exception {
        File root = new File(temporary.getRoot(), "short-patch-test");
        File gameDir = new File(root, "game");
        File modsDir = new File(root, "mods");
        assertTrue(gameDir.mkdirs());
        assertTrue(modsDir.mkdirs());
        File iwad = new File(gameDir, "iwad.wad");
        writeWad(iwad, "IWAD");
        File patch = new File(modsDir, "tiny.deh");
        write(patch, "x");

        ChocolateDoomLaunchPlan plan = ChocolateDoomLaunchPlan.create(new EngineLaunchRequest(
                "chocolate-doom", "doom1", root, iwad, Collections.singletonList(patch), "Short patch"));
        assertTrue(plan.arguments.contains(patch.getCanonicalPath()));

        File truncated = new File(modsDir, "truncated.wad");
        write(truncated, "PWAD");
        try {
            ChocolateDoomLaunchPlan.create(new EngineLaunchRequest(
                    "chocolate-doom", "doom1", root, iwad, Collections.singletonList(truncated), "Bad WAD"));
            fail("A WAD shorter than its 12-byte header must be rejected");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("truncated"));
        }
    }

    @Test public void refusesPwadsAsPrimaryGameData() throws Exception {
        File root = new File(temporary.getRoot(), "pw-test");
        File dir = new File(root, "game");
        assertTrue(dir.mkdirs());
        File wad = new File(dir, "iwad.wad");
        writeWad(wad, "PWAD");
        try {
            ChocolateDoomLaunchPlan.create(new EngineLaunchRequest("chocolate-doom", "doom2", root, wad,
                    Collections.emptyList(), "Default"));
            fail("PWAD must not be accepted as the primary IWAD");
        } catch (IOException expected) { assertTrue(expected.getMessage().contains("IWAD header")); }
    }

    @Test public void refusesFilesOutsidePrivateStagingRoot() throws Exception {
        File root = new File(temporary.getRoot(), "path-test");
        File dir = new File(root, "game");
        assertTrue(dir.mkdirs());
        File outside = new File(temporary.getRoot(), "outside.wad");
        writeWad(outside, "IWAD");
        try {
            ChocolateDoomLaunchPlan.create(new EngineLaunchRequest("chocolate-doom", "doom1", root, outside,
                    Collections.emptyList(), "Default"));
            fail("Outside staging paths must be rejected");
        } catch (IOException expected) { assertTrue(expected.getMessage().contains("outside")); }
    }

    @Test public void rejectsUnknownGameAndUnsupportedMods() throws Exception {
        File root = new File(temporary.getRoot(), "mod-test");
        File gameDir = new File(root, "game");
        File modDir = new File(root, "mods");
        assertTrue(gameDir.mkdirs()); assertTrue(modDir.mkdirs());
        File wad = new File(gameDir, "iwad.wad"); writeWad(wad, "IWAD");
        File pk3 = new File(modDir, "unsupported.pk3"); write(pk3, "PK3");
        try {
            ChocolateDoomLaunchPlan.create(new EngineLaunchRequest("chocolate-doom", "hexen2", root, wad,
                    Collections.emptyList(), "Default"));
            fail("Hexen II belongs to uHexen2, not Chocolate Doom");
        } catch (IOException expected) { assertTrue(expected.getMessage().contains("does not support")); }
        try {
            ChocolateDoomLaunchPlan.create(new EngineLaunchRequest("chocolate-doom", "doom2", root, wad,
                    Collections.singletonList(pk3), "Default"));
            fail("PK3 is not supported by Chocolate Doom");
        } catch (IOException expected) { assertTrue(expected.getMessage().contains("Unsupported")); }
    }

    private static void writeWad(File file, String magic) throws IOException {
        byte[] bytes = new byte[28];
        byte[] tag = magic.getBytes(java.nio.charset.StandardCharsets.US_ASCII);
        System.arraycopy(tag, 0, bytes, 0, 4);
        bytes[4] = 1; // one lump
        bytes[8] = 12; // directory immediately follows header
        try (FileOutputStream output = new FileOutputStream(file)) { output.write(bytes); }
    }

    private static void write(File file, String value) throws IOException {
        try (FileOutputStream output = new FileOutputStream(file)) {
            output.write(value.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        }
    }
}
