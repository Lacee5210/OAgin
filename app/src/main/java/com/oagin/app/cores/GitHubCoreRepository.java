package com.oagin.app.cores;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Reads the independently published OAgin engine Release assets over HTTPS. */
public final class GitHubCoreRepository {
    public static final String DEFAULT_REPOSITORY = "Lacee5210/OAgin-Core-Store";
    private static final Pattern TAG = Pattern.compile("^oagin-engine-([a-z0-9-]+)-([0-9]+)$");
    private static final int CONNECT_TIMEOUT_MS = 15000;
    private static final int READ_TIMEOUT_MS = 30000;
    private static final long MAX_METADATA_BYTES = 8L * 1024L * 1024L;

    private GitHubCoreRepository() { }

    public static List<CoreRelease> fetchLatestCores(String repository, String token) throws IOException {
        String repo = validateRepository(repository);
        Map<String, CoreRelease> latest = new LinkedHashMap<>();
        for (int page = 1; page <= 5; page++) {
            URL url = new URL("https://api.github.com/repos/" + repo + "/releases?per_page=100&page=" + page);
            byte[] body = readResponse(url, token, "application/vnd.github+json", MAX_METADATA_BYTES);
            JSONArray releases;
            try {
                releases = new JSONArray(new String(body, java.nio.charset.StandardCharsets.UTF_8));
            } catch (JSONException e) {
                throw new IOException("GitHub returned invalid release metadata.", e);
            }
            if (releases.length() == 0) break;
            for (int i = 0; i < releases.length(); i++) {
                JSONObject release = releases.optJSONObject(i);
                if (release == null || release.optBoolean("draft", false)) continue;
                CoreRelease parsed = parseRelease(repo, release);
                if (parsed == null) continue;
                CoreRelease old = latest.get(parsed.engineId);
                if (old == null || parsed.buildNumber > old.buildNumber) latest.put(parsed.engineId, parsed);
            }
            if (releases.length() < 100) break;
        }
        List<CoreRelease> result = new ArrayList<>(latest.values());
        result.sort(Comparator.comparing(CoreRelease::displayName));
        return Collections.unmodifiableList(result);
    }

    static CoreRelease parseRelease(String repository, JSONObject release) {
        String tag = release.optString("tag_name", "");
        Matcher matcher = TAG.matcher(tag);
        if (!matcher.matches()) return null;
        String engineId = matcher.group(1).toLowerCase(Locale.ROOT);
        long buildNumber;
        try { buildNumber = Long.parseLong(matcher.group(2)); }
        catch (NumberFormatException e) { return null; }

        JSONArray assets = release.optJSONArray("assets");
        if (assets == null) return null;
        String archiveName = "OAgin-ARM64-" + engineId + "-" + buildNumber + ".tar.gz";
        String checksumName = archiveName + ".sha256";
        String archiveUrl = null;
        String checksumUrl = null;
        String browserUrl = null;
        long archiveSize = 0L;
        for (int i = 0; i < assets.length(); i++) {
            JSONObject asset = assets.optJSONObject(i);
            if (asset == null) continue;
            String name = asset.optString("name", "");
            if (archiveName.equals(name)) {
                archiveUrl = asset.optString("url", null);
                browserUrl = asset.optString("browser_download_url", null);
                archiveSize = asset.optLong("size", 0L);
            } else if (checksumName.equals(name)) {
                checksumUrl = asset.optString("url", null);
            }
        }
        if (archiveUrl == null || checksumUrl == null || archiveSize <= 0) return null;
        try {
            validateAssetApiUrl(repository, archiveUrl);
            validateAssetApiUrl(repository, checksumUrl);
        } catch (IOException invalidAssetUrl) {
            return null;
        }
        String title = release.optString("name", tag);
        String published = release.optString("published_at", release.optString("created_at", ""));
        return new CoreRelease(engineId, buildNumber, tag, title, published,
                archiveUrl, checksumUrl, browserUrl, archiveSize);
    }

    public static byte[] downloadSmallAsset(String repository, String assetApiUrl, String token, long maxBytes) throws IOException {
        validateAssetApiUrl(repository, assetApiUrl);
        return readResponse(new URL(assetApiUrl), token, "application/octet-stream", maxBytes);
    }

    public static void downloadAsset(String repository, String assetApiUrl, String token, java.io.File destination,
                                     long maxBytes, ProgressListener listener) throws IOException {
        validateAssetApiUrl(repository, assetApiUrl);
        HttpURLConnection connection = open(new URL(assetApiUrl), token, "application/octet-stream");
        try {
            int code = connection.getResponseCode();
            if (code == HttpURLConnection.HTTP_MOVED_TEMP || code == HttpURLConnection.HTTP_MOVED_PERM
                    || code == HttpURLConnection.HTTP_SEE_OTHER || code == 307 || code == 308) {
                String location = connection.getHeaderField("Location");
                connection.disconnect();
                if (location == null || location.trim().isEmpty()) throw new IOException("GitHub asset redirect has no destination.");
                URL redirect = new URL(location);
                if (!"https".equalsIgnoreCase(redirect.getProtocol())) throw new IOException("Refusing a non-HTTPS GitHub asset redirect.");
                // GitHub's signed object-storage redirect is already authorized by the short-lived URL.
                connection = open(redirect, null, "application/octet-stream");
                code = connection.getResponseCode();
            }
            if (code != HttpURLConnection.HTTP_OK) throw httpError(connection, code);
            long expected = connection.getContentLengthLong();
            if (expected > maxBytes) throw new IOException("Engine Core archive exceeds the download size limit.");
            try (InputStream input = connection.getInputStream();
                 java.io.FileOutputStream output = new java.io.FileOutputStream(destination, false)) {
                byte[] buffer = new byte[128 * 1024];
                long total = 0;
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count == 0) continue;
                    total += count;
                    if (total > maxBytes) throw new IOException("Engine Core archive exceeded the download size limit.");
                    output.write(buffer, 0, count);
                    if (listener != null) listener.onProgress(total, expected);
                }
                output.flush();
                if (expected >= 0 && total != expected) throw new IOException("Engine Core download was incomplete.");
            }
        } finally {
            connection.disconnect();
        }
    }

    private static byte[] readResponse(URL url, String token, String accept, long maxBytes) throws IOException {
        HttpURLConnection connection = open(url, token, accept);
        try {
            int code = connection.getResponseCode();
            if (code == HttpURLConnection.HTTP_MOVED_TEMP || code == HttpURLConnection.HTTP_MOVED_PERM
                    || code == HttpURLConnection.HTTP_SEE_OTHER || code == 307 || code == 308) {
                String location = connection.getHeaderField("Location");
                connection.disconnect();
                if (location == null || location.trim().isEmpty()) throw new IOException("GitHub asset redirect has no destination.");
                URL redirect = new URL(location);
                if (!"https".equalsIgnoreCase(redirect.getProtocol())) throw new IOException("Refusing a non-HTTPS GitHub asset redirect.");
                // The redirect is a short-lived signed asset URL; do not forward the user's token.
                connection = open(redirect, null, accept);
                code = connection.getResponseCode();
            }
            if (code != HttpURLConnection.HTTP_OK) throw httpError(connection, code);
            long expected = connection.getContentLengthLong();
            if (expected > maxBytes) throw new IOException("GitHub response exceeds the metadata size limit.");
            try (InputStream input = connection.getInputStream();
                 ByteArrayOutputStream output = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[32 * 1024];
                long total = 0;
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count == 0) continue;
                    total += count;
                    if (total > maxBytes) throw new IOException("GitHub response exceeded the metadata size limit.");
                    output.write(buffer, 0, count);
                }
                return output.toByteArray();
            }
        } finally {
            connection.disconnect();
        }
    }

    private static HttpURLConnection open(URL url, String token, String accept) throws IOException {
        if (!"https".equalsIgnoreCase(url.getProtocol())) throw new IOException("Only HTTPS Core repositories are supported.");
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        connection.setConnectTimeout(CONNECT_TIMEOUT_MS);
        connection.setReadTimeout(READ_TIMEOUT_MS);
        connection.setInstanceFollowRedirects(false);
        connection.setRequestProperty("User-Agent", "OAgin-Android-Engine-Core-Manager");
        connection.setRequestProperty("Accept", accept);
        connection.setRequestProperty("X-GitHub-Api-Version", "2022-11-28");
        if (token != null && !token.trim().isEmpty()) {
            connection.setRequestProperty("Authorization", "Bearer " + token.trim());
        }
        return connection;
    }

    private static IOException httpError(HttpURLConnection connection, int code) {
        String message;
        try (InputStream error = connection.getErrorStream()) {
            if (error == null) message = "";
            else {
                ByteArrayOutputStream output = new ByteArrayOutputStream();
                byte[] buffer = new byte[4096];
                int count;
                while ((count = error.read(buffer)) != -1 && output.size() < 16384) output.write(buffer, 0, count);
                message = output.toString("UTF-8");
            }
        } catch (Exception ignored) {
            message = "";
        }
        if (code == 401 || code == 403 || code == 404) {
            return new IOException("GitHub returned HTTP " + code
                    + ". For a private repository, add a read-only fine-grained token with Contents: Read-only.");
        }
        return new IOException("GitHub Core repository request failed (HTTP " + code + "). "
                + (message.isEmpty() ? "" : message.substring(0, Math.min(300, message.length()))));
    }

    private static void validateAssetApiUrl(String repository, String value) throws IOException {
        String repo = validateRepository(repository);
        URL url = new URL(value);
        String expectedPrefix = "/repos/" + repo + "/releases/assets/";
        if (!"https".equalsIgnoreCase(url.getProtocol())
                || !"api.github.com".equalsIgnoreCase(url.getHost())
                || (url.getPort() != -1 && url.getPort() != 443)
                || url.getUserInfo() != null
                || !url.getPath().startsWith(expectedPrefix)
                || !url.getPath().substring(expectedPrefix.length()).matches("[0-9]+")
                || url.getQuery() != null || url.getRef() != null) {
            throw new IOException("Core asset URL does not belong to the configured GitHub repository.");
        }
    }

    public static String validateRepository(String value) throws IOException {
        if (value == null) throw new IOException("Enter a GitHub repository as owner/repository.");
        String repository = value.trim();
        if (!repository.matches("[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")) {
            throw new IOException("Repository format must be owner/repository.");
        }
        String[] parts = repository.split("/", -1);
        if (".".equals(parts[0]) || "..".equals(parts[0])
                || ".".equals(parts[1]) || "..".equals(parts[1])) {
            throw new IOException("Repository owner and name must not be dot-path components.");
        }
        return repository;
    }

    public interface ProgressListener {
        void onProgress(long downloadedBytes, long totalBytes);
    }
}
