package com.oagin.app.engine.rtcw;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineRegistry;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Collections;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public final class RtcwLaunchPlanTest {
    @Rule public final TemporaryFolder temporary = new TemporaryFolder();

    @Test public void detectsRtcwAndRegistersItsDedicatedAdapter() {
        GameDefinition game = GameCatalog.byId("rtcw");
        assertNotNull(game);
        assertEquals("rtcw", game.engineId);
        assertTrue(game.matches("main/pak0.pk3", "pak0.pk3"));
        assertNotNull(EngineRegistry.getBuiltin("rtcw"));
    }

    @Test public void createsPrivateLaunchPlanForCompleteSinglePlayerInstall() throws Exception {
        File incoming = new File(temporary.getRoot(), "profile/game-incoming");
        File main = new File(incoming, "main");
        assertTrue(main.mkdirs());
        for (String name : new String[] {"pak0.pk3", "sp_pak1.pk3", "sp_pak2.pk3", "sp_pak3.pk3", "sp_pak4.pk3"}) {
            writePk3(new File(main, name), "maps/rtcwtst.bsp");
        }
        EngineLaunchRequest request = new EngineLaunchRequest("rtcw", "rtcw", incoming,
                new File(main, "pak0.pk3"), Collections.emptyList(), "Default");
        RtcwLaunchPlan plan = RtcwLaunchPlan.create(request);
        assertEquals(incoming.getCanonicalFile(), plan.gameRoot);
        assertEquals("main", plan.mainDirectory.getName());
        assertTrue(plan.homeDirectory.isDirectory());
        assertTrue(new File(plan.homeDirectory, "main").isDirectory());
        assertTrue(plan.arguments.contains("fs_basepath"));
        assertTrue(plan.arguments.contains(incoming.getCanonicalPath()));
        assertTrue(plan.arguments.contains("fs_homepath"));
    }

    @Test(expected = IOException.class)
    public void rejectsInstallMissingRequiredSinglePlayerPackages() throws Exception {
        File incoming = new File(temporary.getRoot(), "profile/game-incoming");
        File main = new File(incoming, "main");
        assertTrue(main.mkdirs());
        writePk3(new File(main, "pak0.pk3"), "maps/rtcwtst.bsp");
        RtcwLaunchPlan.create(new EngineLaunchRequest("rtcw", "rtcw", incoming, Collections.emptyList(), "Default"));
    }

    @Test(expected = IOException.class)
    public void rejectsUnsafeArchivePaths() throws Exception {
        File archive = new File(temporary.getRoot(), "bad.pk3");
        writePk3(archive, "../escape.cfg");
        RtcwLaunchPlan.validatePk3(archive);
    }

    @Test(expected = IOException.class)
    public void rejectsModsUntilSeparateProfileSupportExists() throws Exception {
        File incoming = new File(temporary.getRoot(), "profile/game-incoming");
        File main = new File(incoming, "main");
        assertTrue(main.mkdirs());
        for (String name : new String[] {"pak0.pk3", "sp_pak1.pk3", "sp_pak2.pk3", "sp_pak3.pk3", "sp_pak4.pk3"}) {
            writePk3(new File(main, name), "maps/rtcwtst.bsp");
        }
        RtcwLaunchPlan.create(new EngineLaunchRequest("rtcw", "rtcw", incoming, Collections.singletonList(new File("mod.pk3")), "Default"));
    }

    private static void writePk3(File archive, String entryName) throws IOException {
        try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(archive))) {
            zip.putNextEntry(new ZipEntry(entryName));
            zip.write(new byte[] {1, 2, 3, 4});
            zip.closeEntry();
        }
    }
}
