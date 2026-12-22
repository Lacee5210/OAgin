package com.oagin.app.engine.rtcw;

import org.junit.Test;
import java.io.IOException;
import java.util.Arrays;
import java.util.List;
import static org.junit.Assert.*;

public class RtcwGameDataStagerTest {
    @Test public void selectsExactlyFiveSinglePlayerPackages() throws Exception {
        List<RtcwGameDataStager.SourceFile<String>> files = Arrays.asList(
                src("GOG/Return to Castle Wolfenstein/main/pak0.pk3", "pak0"),
                src("GOG/Return to Castle Wolfenstein/main/sp_pak1.pk3", "sp1"),
                src("GOG/Return to Castle Wolfenstein/main/sp_pak2.pk3", "sp2"),
                src("GOG/Return to Castle Wolfenstein/main/sp_pak3.pk3", "sp3"),
                src("GOG/Return to Castle Wolfenstein/main/sp_pak4.pk3", "sp4"),
                src("GOG/Return to Castle Wolfenstein/main/mp_pak0.pk3", "mp"),
                src("GOG/Return to Castle Wolfenstein/main/readme.txt", "readme"),
                src("GOG/Return to Castle Wolfenstein/docs/readme.txt", "outside"));
        List<RtcwGameDataStager.StagedFile<String>> staged = RtcwGameDataStager.selectFiles(
                "GOG/Return to Castle Wolfenstein/main/pak0.pk3", files);
        assertEquals(5, staged.size());
        assertEquals("game-incoming/main/pak0.pk3", staged.get(0).stagedRelativePath);
        assertEquals("game-incoming/main/sp_pak4.pk3", staged.get(4).stagedRelativePath);
        assertEquals("sp4", staged.get(4).source);
    }

    @Test public void matchesMainAndPackageNamesCaseInsensitively() throws Exception {
        List<RtcwGameDataStager.SourceFile<String>> files = Arrays.asList(
                src("RTCW/MAIN/PAK0.PK3", "0"), src("RTCW/main/SP_PAK1.PK3", "1"),
                src("RTCW/main/sp_pak2.pk3", "2"), src("RTCW/main/sp_pak3.pk3", "3"),
                src("RTCW/main/sp_pak4.pk3", "4"));
        assertEquals(5, RtcwGameDataStager.selectFiles("RTCW/MAIN/PAK0.PK3", files).size());
    }

    @Test public void rejectsMissingCampaignArchives() throws Exception {
        List<RtcwGameDataStager.SourceFile<String>> files = Arrays.asList(
                src("RTCW/main/pak0.pk3", "0"), src("RTCW/main/sp_pak1.pk3", "1"));
        try {
            RtcwGameDataStager.selectFiles("RTCW/main/pak0.pk3", files);
            fail("Missing SP PK3 files must block launch staging.");
        } catch (IOException expected) { assertTrue(expected.getMessage().contains("sp_pak2.pk3")); }
    }

    @Test public void rejectsCaseCollidingPackageNames() throws Exception {
        List<RtcwGameDataStager.SourceFile<String>> files = Arrays.asList(
                src("RTCW/main/pak0.pk3", "0"), src("RTCW/main/sp_pak1.pk3", "1"),
                src("RTCW/main/SP_PAK1.PK3", "duplicate"), src("RTCW/main/sp_pak2.pk3", "2"),
                src("RTCW/main/sp_pak3.pk3", "3"), src("RTCW/main/sp_pak4.pk3", "4"));
        try { RtcwGameDataStager.selectFiles("RTCW/main/pak0.pk3", files); fail("Duplicate path must fail."); }
        catch (IOException expected) { assertTrue(expected.getMessage().contains("Duplicate")); }
    }

    @Test public void rejectsMarkerOutsideMainDirectory() throws Exception {
        try { RtcwGameDataStager.selectFiles("RTCW/pak0.pk3", java.util.Collections.emptyList());
            fail("pak0.pk3 must live under main/."); }
        catch (IOException expected) { assertTrue(expected.getMessage().contains("main/pak0.pk3")); }
    }

    private static RtcwGameDataStager.SourceFile<String> src(String path, String token) {
        int slash = path.lastIndexOf('/');
        return new RtcwGameDataStager.SourceFile<>(path.substring(slash + 1), path, token);
    }
}