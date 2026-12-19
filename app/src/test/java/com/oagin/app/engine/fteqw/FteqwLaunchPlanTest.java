package com.oagin.app.engine.fteqw;

import com.oagin.app.engine.EngineLaunchRequest;

import org.junit.Test;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collections;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.junit.Assert.*;

public class FteqwLaunchPlanTest {
    @Test public void mapsAllSupportedGamesToKnownSafeFolders() throws Exception {
        assertEquals("id1/pak0.pak", FteqwLaunchPlan.forGame("quake1").primaryPackageRelativePath);
        assertTrue(FteqwLaunchPlan.forGame("quake1").toManifest().contains("game quake\n"));
        assertEquals("hipnotic/pak0.pak", FteqwLaunchPlan.forGame("quake1-hipnotic").primaryPackageRelativePath);
        assertEquals("rogue/pak0.pak", FteqwLaunchPlan.forGame("quake1-rogue").primaryPackageRelativePath);
        assertEquals("baseq2/pak0.pak", FteqwLaunchPlan.forGame("quake2").primaryPackageRelativePath);
        assertEquals("xatrix/pak0.pak", FteqwLaunchPlan.forGame("quake2-xatrix").primaryPackageRelativePath);
        assertEquals("rogue/pak0.pak", FteqwLaunchPlan.forGame("quake2-rogue").primaryPackageRelativePath);
        assertEquals("baseq3/pak0.pk3", FteqwLaunchPlan.forGame("quake3").primaryPackageRelativePath);
        assertEquals("data1/pak0.pak", FteqwLaunchPlan.forGame("hexen2").primaryPackageRelativePath);
    }

    @Test public void mapsQuakeEnhancedToRereleaseBasedirAndRequiresQuakeExKpf() throws Exception {
        FteqwLaunchPlan plan = FteqwLaunchPlan.forGame("quake1-enhanced");
        assertEquals("quake", plan.manifestGame);
        assertEquals("id1/pak0.pak", plan.primaryPackageRelativePath);
        assertEquals(Collections.singletonList("QuakeEX.kpf"), plan.additionalRootFiles);
        assertTrue(plan.toManifest().contains("game quake\\n"));

        File session = Files.createTempDirectory("fteqw-quake-enhanced").toFile();
        File incoming = new File(session, "game-incoming");
        File id1 = new File(incoming, "id1");
        assertTrue(id1.mkdirs());
        File primary = new File(id1, "pak0.pak");
        createPakAt(primary);
        File kpf = new File(incoming, "QuakeEX.kpf");
        try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(kpf.toPath()))) {
            out.putNextEntry(new ZipEntry("localization/en.loc"));
            out.write(new byte[]{1, 2, 3});
            out.closeEntry();
        }

        EngineLaunchRequest request = new EngineLaunchRequest("fteqw", "quake1-enhanced", session,
                primary, null, Collections.emptyList(), "Quake Enhanced");
        FteqwLaunchPlan.validateRequest(request);

        assertTrue(kpf.delete());
        try {
            FteqwLaunchPlan.validateRequest(request);
            fail("Quake Enhanced was accepted without its required QuakeEX.kpf basedir file.");
        } catch (Exception expected) {
            assertTrue(expected.getMessage().contains("QuakeEX.kpf"));
        }
        deleteTree(session);
    }

    @Test public void missionPackManifestIncludesOriginalBaseGame() throws Exception {
        String q1 = FteqwLaunchPlan.forGame("quake1-hipnotic").toManifest();
        assertTrue(q1.contains("game hipnotic\n"));
        assertTrue(q1.contains("basegame id1\n"));
        String q2 = FteqwLaunchPlan.forGame("quake2-xatrix").toManifest();
        assertTrue(q2.contains("game quake2\n"));
        assertTrue(q2.contains("basegame baseq2\n"));
        assertTrue(q2.contains("basegame xatrix\n"));
    }

    @Test public void rejectsUnknownGameIds() {
        try {
            FteqwLaunchPlan.forGame("quake4");
            fail("Unknown engine/game combination was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("does not support")); }
    }

    @Test public void validatesPakHeaderAndDirectoryBounds() throws Exception {
        File valid = createPak();
        FteqwLaunchPlan.validatePackage(valid);
        File invalid = File.createTempFile("bad", ".pak");
        Files.write(invalid.toPath(), new byte[]{'B', 'A', 'D', '!'});
        try {
            FteqwLaunchPlan.validatePackage(invalid);
            fail("Invalid PAK signature was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("Invalid PAK")); }
        valid.delete();
        invalid.delete();
    }

    @Test public void validatesPk3AsZipAndRejectsEmptyArchive() throws Exception {
        File zip = File.createTempFile("good", ".pk3");
        try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(zip.toPath()))) {
            out.putNextEntry(new ZipEntry("maps/test.bsp"));
            out.write(new byte[]{1, 2, 3});
            out.closeEntry();
        }
        FteqwLaunchPlan.validatePackage(zip);
        File empty = File.createTempFile("empty", ".pk3");
        try (ZipOutputStream ignored = new ZipOutputStream(Files.newOutputStream(empty.toPath()))) { }
        try {
            FteqwLaunchPlan.validatePackage(empty);
            fail("An empty PK3 archive was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("empty")); }
        zip.delete();
        empty.delete();
    }

    @Test public void validatesMissionPackRequiresBasePackageAndExactPrimaryPath() throws Exception {
        File session = Files.createTempDirectory("fteqw-session").toFile();
        File incoming = new File(session, "game-incoming");
        File hipnotic = new File(incoming, "hipnotic");
        File id1 = new File(incoming, "id1");
        assertTrue(hipnotic.mkdirs());
        assertTrue(id1.mkdirs());
        File primary = new File(hipnotic, "pak0.pak");
        File base = new File(id1, "pak0.pak");
        createPakAt(primary);
        createPakAt(base);
        EngineLaunchRequest request = new EngineLaunchRequest("fteqw", "quake1-hipnotic", session,
                primary, base, new ArrayList<>(), "Test");
        FteqwLaunchPlan.validateRequest(request);
        base.delete();
        EngineLaunchRequest missingBase = new EngineLaunchRequest("fteqw", "quake1-hipnotic", session,
                primary, null, Collections.emptyList(), "Test");
        try {
            FteqwLaunchPlan.validateRequest(missingBase);
            fail("Mission pack without the base game was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("base game")); }
        deleteTree(session);
    }


    @Test public void rejectsPakEntriesThatEscapeThePackageDataArea() throws Exception {
        File invalid = File.createTempFile("bad-entry", ".pak");
        try (RandomAccessFile output = new RandomAccessFile(invalid, "rw")) {
            output.setLength(0);
            output.write(new byte[]{'P', 'A', 'C', 'K'});
            writeLittleEndian(output, 12);
            writeLittleEndian(output, 64);
            byte[] entry = new byte[64];
            byte[] name = "maps/test.bsp".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
            System.arraycopy(name, 0, entry, 0, name.length);
            // First PAK directory entry points beyond the directory and the file end.
            entry[56] = (byte) 0xf0;
            entry[57] = (byte) 0xff;
            entry[58] = (byte) 0xff;
            entry[59] = (byte) 0xff;
            entry[60] = 32;
            output.write(entry);
        }
        try {
            FteqwLaunchPlan.validatePackage(invalid);
            fail("PAK entry with out-of-bounds data offset was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("out-of-bounds")); }
        invalid.delete();
    }

    @Test public void rejectsPakEntriesWithUnsafeInternalPaths() throws Exception {
        File invalid = File.createTempFile("unsafe-entry", ".pak");
        try (RandomAccessFile output = new RandomAccessFile(invalid, "rw")) {
            output.setLength(0);
            output.write(new byte[]{'P', 'A', 'C', 'K'});
            writeLittleEndian(output, 12);
            writeLittleEndian(output, 64);
            byte[] entry = new byte[64];
            byte[] name = "../outside.cfg".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
            System.arraycopy(name, 0, entry, 0, name.length);
            output.write(entry);
        }
        try {
            FteqwLaunchPlan.validatePackage(invalid);
            fail("PAK entry with parent traversal was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("unsafe file path")); }
        invalid.delete();
    }

    @Test public void rejectsPk3TraversalAndAbsolutePaths() throws Exception {
        for (String unsafePath : new String[]{"maps/../outside.cfg", "C:/outside.cfg", "/absolute.cfg"}) {
            File archive = File.createTempFile("unsafe", ".pk3");
            try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(archive.toPath()))) {
                out.putNextEntry(new ZipEntry(unsafePath));
                out.write(new byte[]{1});
                out.closeEntry();
            }
            try {
                FteqwLaunchPlan.validatePackage(archive);
                fail("Unsafe PK3 path was accepted: " + unsafePath);
            } catch (Exception expected) { assertTrue(expected.getMessage().contains("unsafe entry path")); }
            archive.delete();
        }
    }

    @Test public void rejectsModsOutsidePrivateModsDirectory() throws Exception {
        File session = Files.createTempDirectory("fteqw-mod-session").toFile();
        File incoming = new File(session, "game-incoming/id1");
        assertTrue(incoming.mkdirs());
        File primary = new File(incoming, "pak0.pak");
        createPakAt(primary);
        File siblingMods = new File(session, "mods-escape");
        assertTrue(siblingMods.mkdirs());
        File mod = new File(siblingMods, "mod.pak");
        createPakAt(mod);
        EngineLaunchRequest request = new EngineLaunchRequest("fteqw", "quake1", session,
                primary, null, Collections.singletonList(mod), "Test");
        try {
            FteqwLaunchPlan.validateRequest(request);
            fail("A mod outside the exact private mods directory was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("private staging")); }
        deleteTree(session);
    }

    private static File createPak() throws Exception {
        File file = File.createTempFile("valid", ".pak");
        createPakAt(file);
        return file;
    }

    private static void createPakAt(File file) throws Exception {
        try (RandomAccessFile output = new RandomAccessFile(file, "rw")) {
            output.setLength(0);
            output.write(new byte[]{'P', 'A', 'C', 'K'});
            writeLittleEndian(output, 12);
            writeLittleEndian(output, 64);
            byte[] entry = new byte[64];
            byte[] name = "maps/test.bsp".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
            System.arraycopy(name, 0, entry, 0, name.length);
            output.write(entry);
        }
    }

    private static void writeLittleEndian(RandomAccessFile output, int value) throws Exception {
        output.write(value & 0xff);
        output.write((value >>> 8) & 0xff);
        output.write((value >>> 16) & 0xff);
        output.write((value >>> 24) & 0xff);
    }

    private static void deleteTree(File file) {
        File[] children = file.listFiles();
        if (children != null) for (File child : children) deleteTree(child);
        file.delete();
    }
}
