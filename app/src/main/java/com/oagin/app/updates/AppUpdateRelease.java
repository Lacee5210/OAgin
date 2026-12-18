package com.oagin.app.updates;

/** Immutable metadata for the latest stable OAgin Android APK release. */
public final class AppUpdateRelease {
    public final String versionName;
    public final String tagName;
    public final String title;
    public final String publishedAt;
    public final String apkAssetName;
    public final String apkAssetUrl;
    public final String checksumAssetUrl;
    public final long apkSizeBytes;

    public AppUpdateRelease(String versionName, String tagName, String title, String publishedAt,
                            String apkAssetName, String apkAssetUrl, String checksumAssetUrl,
                            long apkSizeBytes) {
        this.versionName = versionName;
        this.tagName = tagName;
        this.title = title;
        this.publishedAt = publishedAt;
        this.apkAssetName = apkAssetName;
        this.apkAssetUrl = apkAssetUrl;
        this.checksumAssetUrl = checksumAssetUrl;
        this.apkSizeBytes = apkSizeBytes;
    }

    public String displayName() {
        return title == null || title.trim().isEmpty() ? "OAgin " + versionName : title;
    }
}
