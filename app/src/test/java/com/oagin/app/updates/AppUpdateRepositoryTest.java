package com.oagin.app.updates;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

public final class AppUpdateRepositoryTest {
    private JSONObject release(String tag, boolean draft, boolean prerelease) throws Exception {
        String version = tag.startsWith("v") ? tag.substring(1) : tag;
        String apk = "OAgin-v" + version + "-Android-ARM64-debug.apk";
        JSONArray assets = new JSONArray()
                .put(new JSONObject()
                        .put("name", apk)
                        .put("url", "https://api.github.com/repos/Lacee5210/OAgin/releases/assets/901")
                        .put("size", 216297001L))
                .put(new JSONObject()
                        .put("name", apk + ".sha256")
                        .put("url", "https://api.github.com/repos/Lacee5210/OAgin/releases/assets/902")
                        .put("size", 104));
        return new JSONObject()
                .put("tag_name", tag)
                .put("name", "OAgin " + version)
                .put("draft", draft)
                .put("prerelease", prerelease)
                .put("published_at", "2026-12-18T07:25:57Z")
                .put("assets", assets);
    }


    @Test
    public void cleanupRemovesOnlyOaginVersionedApkAndPartialFiles() throws Exception {
        java.io.File files = java.nio.file.Files.createTempDirectory("oagin-updates-").toFile();
        java.io.File updateDir = new java.io.File(files, "app-updates");
        assertTrue(updateDir.mkdirs());
        java.io.File staleApk = new java.io.File(updateDir, "OAgin-v0.5.80-Android-ARM64-debug.apk");
        java.io.File partial = new java.io.File(updateDir, "OAgin-v0.5.81-Android-ARM64-debug.apk.part");
        java.io.File unrelated = new java.io.File(updateDir, "notes.txt");
        assertTrue(staleApk.createNewFile());
        assertTrue(partial.createNewFile());
        assertTrue(unrelated.createNewFile());
        try {
            assertEquals(2, AppUpdateRepository.cleanupDownloadedApks(files));
            assertFalse(staleApk.exists());
            assertFalse(partial.exists());
            assertTrue(unrelated.exists());
        } finally {
            unrelated.delete();
            updateDir.delete();
            files.delete();
        }
    }

    @Test
    public void parsesLatestStableArm64ApkAndChecksumAssets() throws Exception {
        AppUpdateRelease parsed = AppUpdateRepository.parseLatestRelease(
                "Lacee5210/OAgin", release("v0.5.74", false, false));

        assertNotNull(parsed);
        assertEquals("0.5.74", parsed.versionName);
        assertEquals("v0.5.74", parsed.tagName);
        assertEquals("OAgin-v0.5.74-Android-ARM64-debug.apk", parsed.apkAssetName);
        assertTrue(parsed.apkAssetUrl.endsWith("/releases/assets/901"));
        assertTrue(parsed.checksumAssetUrl.endsWith("/releases/assets/902"));
        assertEquals(216297001L, parsed.apkSizeBytes);
    }

    @Test
    public void ignoresDraftAndPrereleaseReleases() throws Exception {
        assertNull(AppUpdateRepository.parseLatestRelease(
                "Lacee5210/OAgin", release("v0.5.74", true, false)));
        assertNull(AppUpdateRepository.parseLatestRelease(
                "Lacee5210/OAgin", release("v0.5.74", false, true)));
    }

    @Test
    public void ignoresTagsThatAreNotStableSemanticVersions() throws Exception {
        assertNull(AppUpdateRepository.parseLatestRelease(
                "Lacee5210/OAgin", release("oagin-apk-rc-test", false, false)));
        assertNull(AppUpdateRepository.parseLatestRelease(
                "Lacee5210/OAgin", release("v0.5.74-rc1", false, false)));
    }

    @Test
    public void selectsNewestStableAppReleaseAndIgnoresNewerEngineCoreReleases() throws Exception {
        JSONArray releases = new JSONArray()
                .put(release("v0.5.73", false, false))
                .put(release("oagin-engine-gzdoom-99", false, false))
                .put(release("v0.5.74", false, false))
                .put(release("v0.5.72", false, false));

        AppUpdateRelease selected = AppUpdateRepository.selectLatestAppRelease(
                "Lacee5210/OAgin", releases);

        assertNotNull(selected);
        assertEquals("0.5.74", selected.versionName);
    }
    @Test
    public void onlyOffersVersionsNewerThanInstalledBuild() throws Exception {
        AppUpdateRelease update = AppUpdateRepository.parseLatestRelease(
                "Lacee5210/OAgin", release("v0.5.74", false, false));

        assertTrue(AppUpdateRepository.isNewerThanInstalled("0.5.73-debug", update));
        assertTrue(AppUpdateRepository.isNewerThanInstalled("0.5.9-debug", update));
        assertFalse(AppUpdateRepository.isNewerThanInstalled("0.5.74-debug", update));
        assertFalse(AppUpdateRepository.isNewerThanInstalled("0.5.75-debug", update));
        assertFalse(AppUpdateRepository.isNewerThanInstalled("invalid", update));
    }

    @Test(expected = java.io.IOException.class)
    public void rejectsAssetUrlsOutsideTheOfficialRepository() throws Exception {
        JSONObject invalid = release("v0.5.74", false, false);
        invalid.getJSONArray("assets").getJSONObject(0)
                .put("url", "https://attacker.example/releases/assets/901");
        AppUpdateRepository.parseLatestRelease("Lacee5210/OAgin", invalid);
    }
}
