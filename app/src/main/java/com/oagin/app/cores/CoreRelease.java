package com.oagin.app.cores;

/** A single immutable ARM64 engine-core release discovered from a GitHub Release. */
public final class CoreRelease {
    public final String engineId;
    public final long buildNumber;
    public final String tagName;
    public final String title;
    public final String publishedAt;
    public final String archiveAssetUrl;
    public final String checksumAssetUrl;
    public final String browserDownloadUrl;
    public final long archiveSizeBytes;

    public CoreRelease(String engineId, long buildNumber, String tagName, String title,
                       String publishedAt, String archiveAssetUrl, String checksumAssetUrl,
                       String browserDownloadUrl, long archiveSizeBytes) {
        this.engineId = engineId;
        this.buildNumber = buildNumber;
        this.tagName = tagName;
        this.title = title;
        this.publishedAt = publishedAt;
        this.archiveAssetUrl = archiveAssetUrl;
        this.checksumAssetUrl = checksumAssetUrl;
        this.browserDownloadUrl = browserDownloadUrl;
        this.archiveSizeBytes = archiveSizeBytes;
    }

    public String version() { return Long.toString(buildNumber); }
    public String displayName() {
        if ("q2repro".equals(engineId)) return "Quake II Enhanced · Q2REPRO";
        return engineId.toUpperCase(java.util.Locale.ROOT);
    }
}
