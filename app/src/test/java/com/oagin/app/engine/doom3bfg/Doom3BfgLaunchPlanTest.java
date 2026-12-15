package com.oagin.app.engine.doom3bfg;

import com.oagin.app.engine.EngineLaunchRequest;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Collections;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

/** JVM regression coverage for the BFG resource parser and private launch plan. */
public class Doom3BfgLaunchPlanTest {
    @Rule public final TemporaryFolder temporary = new TemporaryFolder();

    @Test public void allowsUserSuppliedBfgGameDataWhenTheApkDoesNotBundleIt() throws Exception {
        org.json.JSONObject manifest = new org.json.JSONObject(
                "{\"commercialGameDataBundled\":false}");
        assertFalse(Doom3BfgRuntimeStatus.isCommercialGameDataBundled(manifest));
    }

    @Test public void blocksBfgRuntimeWhenCommercialGameDataIsBundledOrFlagIsMissing() throws Exception {
        org.json.JSONObject bundled = new org.json.JSONObject(
                "{\"commercialGameDataBundled\":true}");
        org.json.JSONObject missing = new org.json.JSONObject("{}");
        assertTrue(Doom3BfgRuntimeStatus.isCommercialGameDataBundled(bundled));
        assertTrue(Doom3BfgRuntimeStatus.isCommercialGameDataBundled(missing));
    }

    @Test public void acceptsCompleteBaseAndCreatesSeparateWritableUserFolders() throws Exception {
        Fixture fixture = new Fixture(temporary.newFolder("valid-bfg"));
        writeResource(fixture.common, "materials/test.mtr");
        File maps = new File(fixture.base, "maps");
        assertTrue(maps.mkdirs());
        writeResource(new File(maps, "test.resources"), "maps/test.proc");

        Doom3BfgLaunchPlan plan = Doom3BfgLaunchPlan.create(fixture.request());

        assertEquals(fixture.incoming.getCanonicalFile(), plan.gameRoot);
        assertEquals(fixture.base.getCanonicalFile(), plan.baseDirectory);
        assertEquals(fixture.common.getCanonicalFile(), plan.primaryResource);
        assertTrue(plan.userDirectory.isDirectory());
        assertTrue(new File(plan.userDirectory, "base").isDirectory());
        assertTrue(new File(plan.userDirectory, "savegames").isDirectory());
        assertTrue(new File(plan.userDirectory, "screenshots").isDirectory());
        assertTrue(new File(plan.userDirectory, "logs").isDirectory());
        assertTrue(plan.arguments.contains("fs_game"));
        assertTrue(plan.arguments.contains("base"));
        assertTrue(plan.arguments.contains(plan.userDirectory.getAbsolutePath()));
    }

    @Test public void rejectsPrimaryFileThatDoesNotMatchTheValidatedCommonContainer() throws Exception {
        Fixture fixture = new Fixture(temporary.newFolder("wrong-primary"));
        writeResource(fixture.common, "materials/test.mtr");
        File unrelated = new File(fixture.base, "not-common.resources");
        writeResource(unrelated, "materials/other.mtr");

        EngineLaunchRequest request = new EngineLaunchRequest(
                "doom3bfg", "doom3bfg", fixture.incoming, unrelated,
                Collections.emptyList(), "test");

        expectIOException(() -> Doom3BfgLaunchPlan.create(request),
                "primary data file does not match");
    }

    @Test public void rejectsMalformedNestedResourceContainerBeforeLaunch() throws Exception {
        Fixture fixture = new Fixture(temporary.newFolder("bad-nested"));
        writeResource(fixture.common, "materials/test.mtr");
        File maps = new File(fixture.base, "maps");
        assertTrue(maps.mkdirs());
        File corrupt = new File(maps, "bad.resources");
        try (FileOutputStream output = new FileOutputStream(corrupt)) {
            output.write(new byte[]{0x01, 0x02, 0x03, 0x04});
        }

        expectIOException(() -> Doom3BfgLaunchPlan.create(fixture.request()),
                "shorter than its 12-byte header");
    }

    @Test public void acceptsDuplicateResourcePathsKeptByThePinnedEngineIndex() throws Exception {
        File resource = new File(temporary.newFolder("duplicate-resource-paths"), "duplicates.resources");
        writeResource(resource,
                "newfonts/microgrammadbolext/48.dat",
                "newfonts/microgrammadbolext/48.dat");

        // RBDoom3BFG indexes every table record; duplicate keys are not a parse error.
        Doom3BfgResourceInspector.validateResourceFile(resource);
    }

    @Test public void acceptsCaseOnlyResourcePathCollisionsKeptByThePinnedEngineIndex() throws Exception {
        File resource = new File(temporary.newFolder("case-colliding-resource-paths"), "case.resources");
        writeResource(resource,
                "NewFonts/MicrogrammaDBolext/48.dat",
                "newfonts/microgrammadbolext/48.dat");

        Doom3BfgResourceInspector.validateResourceFile(resource);
    }

    @Test public void acceptsDotAndRepeatedSeparatorComponentsUsedAsEngineHashKeys() throws Exception {
        File resource = new File(temporary.newFolder("engine-resource-key-components"), "keys.resources");
        writeResource(resource, "./maps/test.proc", "maps//textures/test.tga");

        // The pinned BFG loader preserves these key strings; they are not extracted
        // to the filesystem by the OAgin importer.
        Doom3BfgResourceInspector.validateResourceFile(resource);
    }

    @Test public void stillRejectsUnsafeResourcePathComponents() throws Exception {
        File resource = new File(temporary.newFolder("unsafe-resource-path"), "unsafe.resources");
        writeResource(resource, "../outside.dat");

        try {
            Doom3BfgResourceInspector.validateResourceFile(resource);
            fail("Expected the BFG resource traversal path to be rejected.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("unsafe.resources"));
            assertTrue(expected.getMessage().contains("resource record #0"));
            assertTrue(expected.getMessage().contains("../outside.dat"));
            assertTrue(expected.getMessage().contains("component #0"));
        }
    }

    @Test public void rejectsResourcePathsWithTheEngineForbiddenColonPair() throws Exception {
        File resource = new File(temporary.newFolder("unsafe-colon-pair"), "colon.resources");
        writeResource(resource, "materials/test::mtr");

        expectIOException(() -> Doom3BfgResourceInspector.validateResourceFile(resource),
                "forbidden '::' marker");
    }

    @Test public void rejectsExternalModsUntilBfgModSearchPathsAreImplemented() throws Exception {
        Fixture fixture = new Fixture(temporary.newFolder("mods-disabled"));
        writeResource(fixture.common, "materials/test.mtr");
        EngineLaunchRequest request = new EngineLaunchRequest(
                "doom3bfg", "doom3bfg", fixture.incoming, fixture.common,
                Collections.singletonList(new File(fixture.session, "user-mod.pk4")), "test");

        expectIOException(() -> Doom3BfgLaunchPlan.create(request),
                "External DOOM 3 BFG mods are disabled");
    }

    @Test public void rejectsNonBfgEngineOrGameIdentifiers() throws Exception {
        Fixture fixture = new Fixture(temporary.newFolder("wrong-id"));
        writeResource(fixture.common, "materials/test.mtr");
        EngineLaunchRequest request = new EngineLaunchRequest(
                "dhewm3", "doom3bfg", fixture.incoming, fixture.common,
                Collections.emptyList(), "test");

        expectIOException(() -> Doom3BfgLaunchPlan.create(request),
                "not assigned to DOOM 3 BFG");
    }

    private static void writeResource(File destination, String resourcePath) throws IOException {
        writeResource(destination, new String[]{resourcePath});
    }

    private static void writeResource(File destination, String... resourcePaths) throws IOException {
        File parent = destination.getParentFile();
        if (!parent.isDirectory() && !parent.mkdirs()) throw new IOException("Could not create fixture directory");

        ByteArrayOutputStream tableBytes = new ByteArrayOutputStream();
        try (DataOutputStream table = new DataOutputStream(tableBytes)) {
            writeBigEndianInt(table, resourcePaths.length);
            for (int index = 0; index < resourcePaths.length; index++) {
                byte[] path = resourcePaths[index].getBytes(StandardCharsets.UTF_8);
                writeLittleEndianInt(table, path.length);
                table.write(path);
                writeBigEndianInt(table, 12 + index);
                writeBigEndianInt(table, 1);
            }
        }
        byte[] table = tableBytes.toByteArray();
        int tableOffset = 12 + resourcePaths.length;
        try (DataOutputStream output = new DataOutputStream(new FileOutputStream(destination))) {
            writeBigEndianInt(output, Doom3BfgResourceInspector.RESOURCE_FILE_MAGIC);
            writeBigEndianInt(output, tableOffset);
            writeBigEndianInt(output, table.length);
            for (int index = 0; index < resourcePaths.length; index++) output.writeByte(0x5a);
            output.write(table);
        }
    }

    private static void writeBigEndianInt(DataOutputStream output, int value) throws IOException {
        output.writeInt(value);
    }

    private static void writeLittleEndianInt(DataOutputStream output, int value) throws IOException {
        output.writeByte(value & 0xff);
        output.writeByte((value >>> 8) & 0xff);
        output.writeByte((value >>> 16) & 0xff);
        output.writeByte((value >>> 24) & 0xff);
    }

    private static void expectIOException(IoAction action, String expectedMessage) throws Exception {
        try {
            action.run();
            fail("Expected IOException containing: " + expectedMessage);
        } catch (IOException expected) {
            assertTrue("Unexpected error: " + expected.getMessage(),
                    expected.getMessage().contains(expectedMessage));
        }
    }

    private interface IoAction {
        void run() throws Exception;
    }

    private static final class Fixture {
        final File session;
        final File incoming;
        final File base;
        final File common;

        Fixture(File root) throws IOException {
            session = new File(root, "profile");
            incoming = new File(session, "game-incoming");
            base = new File(incoming, "base");
            common = new File(base, "_common.resources");
            if (!base.mkdirs()) throw new IOException("Could not create BFG base fixture");
        }

        EngineLaunchRequest request() {
            return new EngineLaunchRequest("doom3bfg", "doom3bfg", incoming, common,
                    Collections.emptyList(), "test");
        }
    }
}
