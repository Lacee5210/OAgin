package com.oagin.app.cores;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;

public class GitHubCoreRepositoryTest {
    private static final String REPOSITORY = "Lacee5210/OAgin";

    private JSONObject release(String engine, long build, String archiveUrl, String checksumUrl) throws Exception {
        String archive = "OAgin-ARM64-" + engine + "-" + build + ".tar.gz";
        JSONArray assets = new JSONArray()
                .put(new JSONObject()
                        .put("name", archive)
                        .put("url", archiveUrl)
                        .put("browser_download_url", "https://github.com/" + REPOSITORY + "/releases/download/tag/" + archive)
                        .put("size", 123456L))
                .put(new JSONObject()
                        .put("name", archive + ".sha256")
                        .put("url", checksumUrl)
                        .put("size", 96L));
        return new JSONObject()
                .put("tag_name", "oagin-engine-" + engine + "-" + build)
                .put("name", engine + " native Core")
                .put("published_at", "2026-12-16T12:00:00Z")
                .put("draft", false)
                .put("assets", assets);
    }

    @Test public void acceptsOnlyPinnedOaginCoreReleaseTagAndAssetPair() throws Exception {
        JSONObject fixture = release("gzdoom", 49753493713L,
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/123",
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/124");
        CoreRelease parsed = GitHubCoreRepository.parseRelease(REPOSITORY, fixture);
        assertNotNull(parsed);
        assertEquals("gzdoom", parsed.engineId);
        assertEquals(49753493713L, parsed.buildNumber);
        assertEquals("oagin-engine-gzdoom-49753493713", parsed.tagName);
        assertEquals(123456L, parsed.archiveSizeBytes);
    }

    @Test public void refusesAnAssetUrlOutsideTheConfiguredPrivateRepository() throws Exception {
        JSONObject fixture = release("gzdoom", 123L,
                "https://attacker.example/releases/assets/123",
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/124");
        assertNull(GitHubCoreRepository.parseRelease(REPOSITORY, fixture));
    }

    @Test public void refusesNonHttpsOrWrongRepositoryAssetUrls() throws Exception {
        JSONObject wrongRepository = release("gzdoom", 123L,
                "https://api.github.com/repos/other/project/releases/assets/123",
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/124");
        assertNull(GitHubCoreRepository.parseRelease(REPOSITORY, wrongRepository));

        JSONObject clearText = release("gzdoom", 123L,
                "http://api.github.com/repos/" + REPOSITORY + "/releases/assets/123",
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/124");
        assertNull(GitHubCoreRepository.parseRelease(REPOSITORY, clearText));
    }

    @Test public void ignoresNonCoreAndMalformedReleaseTags() throws Exception {
        JSONObject unrelated = release("gzdoom", 123L,
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/123",
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/124");
        unrelated.put("tag_name", "v0.5.66");
        assertNull(GitHubCoreRepository.parseRelease(REPOSITORY, unrelated));

        JSONObject invalidBuild = release("gzdoom", 123L,
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/123",
                "https://api.github.com/repos/" + REPOSITORY + "/releases/assets/124");
        invalidBuild.put("tag_name", "oagin-engine-gzdoom-not-a-number");
        assertNull(GitHubCoreRepository.parseRelease(REPOSITORY, invalidBuild));
    }

    @Test public void validatesRepositoryNameWithoutAcceptingUrlsOrPaths() throws Exception {
        assertEquals(REPOSITORY, GitHubCoreRepository.validateRepository(REPOSITORY));
        try {
            GitHubCoreRepository.validateRepository("https://github.com/" + REPOSITORY);
            throw new AssertionError("A URL must not be accepted as a repository identifier.");
        } catch (java.io.IOException expected) { }
        try {
            GitHubCoreRepository.validateRepository("../OAgin");
            throw new AssertionError("Traversal must not be accepted as a repository identifier.");
        } catch (java.io.IOException expected) { }
    }
}
