package com.oagin.app.engine.uhexen2;

import com.oagin.app.engine.EngineLaunchRequest;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.Collections;

import static org.junit.Assert.*;

public class UHexen2LaunchPlanTest {
    @Rule public TemporaryFolder temporary = new TemporaryFolder();

    @Test public void retailHexen2PlanValidatesBothBasePaksAndCreatesArguments() throws Exception {
        File root = session();
        File pak0 = makePak(new File(root, "game-incoming/data1/pak0.pak"), "maps/e1m1.bsp");
        makePak(new File(root, "game-incoming/data1/pak1.pak"), "maps/e2m1.bsp");
        UHexen2LaunchPlan plan = UHexen2LaunchPlan.create(request("hexen2", root, pak0, null));
        assertEquals("hexen2", plan.gameId);
        assertTrue(plan.arguments.contains("-basedir"));
        assertTrue(plan.arguments.contains("-userdir"));
        assertTrue(plan.arguments.contains("-sndsdl"));
        assertTrue(plan.arguments.contains("-f"));
        assertFalse(plan.arguments.contains("-portals"));
        assertTrue(plan.dataDirectory.isDirectory());
        assertTrue(plan.userDirectory.isDirectory());
    }

    @Test public void portalsPlanRequiresBaseAndExpansionData() throws Exception {
        File root = session();
        File pak0 = makePak(new File(root, "game-incoming/data1/pak0.pak"), "maps/e1m1.bsp");
        makePak(new File(root, "game-incoming/data1/pak1.pak"), "maps/e2m1.bsp");
        File pak3 = makePak(new File(root, "game-incoming/portals/pak3.pak"), "maps/p1m1.bsp");
        UHexen2LaunchPlan plan = UHexen2LaunchPlan.create(request("hexen2-portals", root, pak3, pak0));
        assertEquals(pak3.getCanonicalFile(), plan.portalsPak3);
        assertTrue(plan.arguments.contains("-portals"));
    }

    @Test public void portalsCannotLaunchWithoutBasePak1() throws Exception {
        File root = session();
        File pak0 = makePak(new File(root, "game-incoming/data1/pak0.pak"), "maps/e1m1.bsp");
        File pak3 = makePak(new File(root, "game-incoming/portals/pak3.pak"), "maps/p1m1.bsp");
        try {
            UHexen2LaunchPlan.create(request("hexen2-portals", root, pak3, pak0));
            fail("Expected missing base pak1 to be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("pak1.pak"));
        }
    }

    @Test public void rejectsInvalidPackHeader() throws Exception {
        File root = session();
        File invalid = new File(root, "game-incoming/data1/pak0.pak");
        invalid.getParentFile().mkdirs();
        try (RandomAccessFile out = new RandomAccessFile(invalid, "rw")) { out.write(new byte[80]); }
        makePak(new File(root, "game-incoming/data1/pak1.pak"), "maps/e1m1.bsp");
        try {
            UHexen2LaunchPlan.create(request("hexen2", root, invalid, null));
            fail("Expected wrong PAK signature to be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("PACK header"));
        }
    }

    @Test public void rejectsPathTraversalInPackDirectory() throws Exception {
        File root = session();
        File pak0 = makePak(new File(root, "game-incoming/data1/pak0.pak"), "../outside.cfg");
        makePak(new File(root, "game-incoming/data1/pak1.pak"), "maps/e1m1.bsp");
        try {
            UHexen2LaunchPlan.create(request("hexen2", root, pak0, null));
            fail("Expected PAK path traversal to be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("Unsafe path"));
        }
    }

    @Test public void rejectsExternalPrimaryFile() throws Exception {
        File root = session();
        makePak(new File(root, "game-incoming/data1/pak0.pak"), "maps/e1m1.bsp");
        makePak(new File(root, "game-incoming/data1/pak1.pak"), "maps/e2m1.bsp");
        File outside = makePak(temporary.newFile("outside.pak"), "maps/outside.bsp");
        try {
            UHexen2LaunchPlan.create(request("hexen2", root, outside, null));
            fail("Expected external file to be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("escapes") || expected.getMessage().contains("staging"));
        }
    }

    @Test public void rejectsUnverifiedArchiveMods() throws Exception {
        File root = session();
        File pak0 = makePak(new File(root, "game-incoming/data1/pak0.pak"), "maps/e1m1.bsp");
        makePak(new File(root, "game-incoming/data1/pak1.pak"), "maps/e2m1.bsp");
        EngineLaunchRequest request = new EngineLaunchRequest("uhexen2", "hexen2", root, pak0,
                Collections.singletonList(new File(root, "mods/patch.pak")), "Test");
        try {
            UHexen2LaunchPlan.create(request);
            fail("Expected unsupported add-on list to be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("mods are not supported"));
        }
    }

    private File session() throws Exception {
        File root = temporary.newFolder("session");
        return root;
    }

    private static EngineLaunchRequest request(String gameId, File root, File primary, File base) {
        return new EngineLaunchRequest("uhexen2", gameId, root, primary, base, Collections.emptyList(), "Test profile");
    }

    private static File makePak(File path, String entryName) throws Exception {
        path.getParentFile().mkdirs();
        byte[] name = entryName.getBytes(StandardCharsets.ISO_8859_1);
        if (name.length > 55) throw new IllegalArgumentException("test filename too long");
        try (RandomAccessFile output = new RandomAccessFile(path, "rw")) {
            output.setLength(0);
            output.write(new byte[] {'P', 'A', 'C', 'K'});
            writeU32(output, 13); // one byte of data at offset 12, then the directory
            writeU32(output, 64);
            output.write(0x41);
            byte[] field = new byte[56];
            System.arraycopy(name, 0, field, 0, name.length);
            output.write(field);
            writeU32(output, 12);
            writeU32(output, 1);
        }
        return path;
    }

    private static void writeU32(RandomAccessFile output, long value) throws Exception {
        output.write((int) (value & 0xff));
        output.write((int) ((value >>> 8) & 0xff));
        output.write((int) ((value >>> 16) & 0xff));
        output.write((int) ((value >>> 24) & 0xff));
    }
}
