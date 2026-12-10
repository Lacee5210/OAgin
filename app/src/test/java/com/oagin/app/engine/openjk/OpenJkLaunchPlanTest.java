package com.oagin.app.engine.openjk;

import com.oagin.app.engine.EngineLaunchRequest;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.util.Collections;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class OpenJkLaunchPlanTest {
    @Rule public TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test public void mapsBothJediGamesToSeparateSinglePlayerVariants() throws Exception {
        assertEquals("jk2-sp", OpenJkLaunchPlan.forGame("jko").engineVariant);
        assertEquals("jka-sp", OpenJkLaunchPlan.forGame("jka").engineVariant);
        assertEquals("Jedi Knight II: Jedi Outcast", OpenJkLaunchPlan.forGame("jko").displayName);
        assertEquals("Jedi Knight: Jedi Academy", OpenJkLaunchPlan.forGame("jka").displayName);
    }

    @Test public void buildsLaunchPlanForValidJediAcademyInstall() throws Exception {
        File session = temporaryFolder.newFolder("profile");
        File root = new File(session, "game-incoming");
        File base = new File(root, "base");
        assertTrue(base.mkdirs());
        File primary = createPk3(new File(base, "assets0.pk3"), "menu/menus.txt");
        createPk3(new File(base, "assets1.pk3"), "models/players/test.md3");

        OpenJkLaunchPlan plan = OpenJkLaunchPlan.create(new EngineLaunchRequest(
                "openjk", "jka", root, primary, Collections.emptyList(), "Test"));
        assertEquals("jka-sp", plan.engineVariant);
        assertEquals(primary.getCanonicalFile(), plan.primaryPackage);
        assertTrue(plan.homeDirectory.isDirectory());
        assertTrue(plan.arguments.contains("fs_basepath"));
        assertTrue(plan.arguments.contains("fs_homepath"));
        assertTrue(plan.arguments.contains("fs_game"));
    }

    @Test public void mapsJediOutcastMultiplayerToJK2MV() throws Exception {
        OpenJkLaunchPlan plan = OpenJkLaunchPlan.forGame("jko-mp");
        assertEquals("jk2-mp", plan.engineVariant);
        assertEquals("Jedi Knight II: Jedi Outcast Multiplayer", plan.displayName);
    }

    @Test public void buildsLaunchPlanForJediOutcastMultiplayer() throws Exception {
        File session = temporaryFolder.newFolder("jko-mp-profile");
        File root = new File(session, "game-incoming");
        File base = new File(root, "base");
        assertTrue(base.mkdirs());
        File primary = createPk3(new File(base, "assets0.pk3"), "menu/menus.txt");
        OpenJkLaunchPlan plan = OpenJkLaunchPlan.create(new EngineLaunchRequest(
                "openjk", "jko-mp", root, primary, Collections.emptyList(), "Outcast Multiplayer"));
        assertEquals("jk2-mp", plan.engineVariant);
        assertEquals(primary.getCanonicalFile(), plan.primaryPackage);
        assertTrue(plan.homeDirectory.isDirectory());
    }

    @Test public void buildsLaunchPlanForJediOutcast() throws Exception {
        File session = temporaryFolder.newFolder("jko-profile");
        File root = new File(session, "game-incoming");
        File base = new File(root, "base");
        assertTrue(base.mkdirs());
        File primary = createPk3(new File(base, "assets0.pk3"), "menu/menus.txt");
        OpenJkLaunchPlan plan = OpenJkLaunchPlan.create(new EngineLaunchRequest(
                "openjk", "jko", root, primary, Collections.emptyList(), "Outcast"));
        assertEquals("jk2-sp", plan.engineVariant);
    }

    @Test public void rejectsWrongGameEngineAndMissingAssets() throws Exception {
        try {
            OpenJkLaunchPlan.forGame("quake3");
            fail("Unsupported game was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("does not support")); }

        File session = temporaryFolder.newFolder("missing-profile");
        File root = new File(session, "game-incoming");
        assertTrue(new File(root, "base").mkdirs());
        try {
            OpenJkLaunchPlan.create(new EngineLaunchRequest("openjk", "jka", root,
                    Collections.emptyList(), "Missing"));
            fail("Missing assets0.pk3 was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("assets0.pk3")); }
    }

    @Test public void rejectsPk3PathTraversalAndDuplicateCaseInsensitiveEntries() throws Exception {
        File traversal = new File(temporaryFolder.getRoot(), "traversal.pk3");
        try (ZipOutputStream out = new ZipOutputStream(new FileOutputStream(traversal))) {
            out.putNextEntry(new ZipEntry("../outside.cfg"));
            out.write(1);
            out.closeEntry();
        }
        try {
            OpenJkLaunchPlan.validatePk3(traversal);
            fail("PK3 path traversal was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("unsafe entry path")); }

        File duplicate = new File(temporaryFolder.getRoot(), "duplicate.pk3");
        try (ZipOutputStream out = new ZipOutputStream(new FileOutputStream(duplicate))) {
            out.putNextEntry(new ZipEntry("menu/a.txt"));
            out.write(1);
            out.closeEntry();
            out.putNextEntry(new ZipEntry("MENU/A.TXT"));
            out.write(2);
            out.closeEntry();
        }
        try {
            OpenJkLaunchPlan.validatePk3(duplicate);
            fail("Case-insensitive duplicate PK3 path was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("duplicate")); }
    }

    @Test public void rejectsArchiveModsUntilFilesystemBridgeIsImplemented() throws Exception {
        File session = temporaryFolder.newFolder("mod-profile");
        File root = new File(session, "game-incoming");
        File base = new File(root, "base");
        assertTrue(base.mkdirs());
        File primary = createPk3(new File(base, "assets0.pk3"), "menu/menus.txt");
        File mod = createPk3(new File(session, "mod.pk3"), "mod.cfg");
        try {
            OpenJkLaunchPlan.create(new EngineLaunchRequest("openjk", "jka", root, primary,
                    Collections.singletonList(mod), "Modded"));
            fail("Unimplemented OpenJK mod loading was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("mods are disabled")); }
    }

    @Test public void rejectsGameDataOutsideExpectedPrivateDirectory() throws Exception {
        File root = temporaryFolder.newFolder("not-game-incoming");
        File base = new File(root, "base");
        assertTrue(base.mkdirs());
        File primary = createPk3(new File(base, "assets0.pk3"), "menu/menus.txt");
        try {
            OpenJkLaunchPlan.create(new EngineLaunchRequest("openjk", "jka", root, primary,
                    Collections.emptyList(), "Unsafe"));
            fail("Arbitrary data root was accepted.");
        } catch (Exception expected) { assertTrue(expected.getMessage().contains("game-incoming")); }
    }

    private static File createPk3(File file, String path) throws Exception {
        File parent = file.getParentFile();
        if (!parent.isDirectory() && !parent.mkdirs()) throw new IllegalStateException("Could not create fixture directory.");
        try (ZipOutputStream out = new ZipOutputStream(new FileOutputStream(file))) {
            out.putNextEntry(new ZipEntry(path));
            out.write(new byte[]{1, 2, 3});
            out.closeEntry();
        }
        return file;
    }
}
