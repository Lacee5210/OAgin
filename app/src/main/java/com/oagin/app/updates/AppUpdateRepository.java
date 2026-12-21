package com.oagin.app.updates;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;

import com.oagin.app.cores.GitHubCoreRepository;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Public-release discovery and SHA-256/signature verification for self-updating the OAgin APK. */
public final class AppUpdateRepository {
    public static final String DEFAULT_REPOSITORY = GitHubCoreRepository.DEFAULT_REPOSITORY;
    private static final Pattern TAG = Pattern.compile("^v(\\d+)\\.(\\d+)\\.(\\d+)$");
    private static final Pattern VERSION = Pattern.compile("^(\\d+)\\.(\\d+)\\.(\\d+)(?:[-+][A-Za-z0-9.-]+)?$");
    private static final Pattern SHA256 = Pattern.compile("(?i)([0-9a-f]{64})");
    private static final long MAX_METADATA_BYTES = 8L * 1024L * 1024L;
    private static final long MAX_APK_BYTES = 1024L * 1024L * 1024L;
    private static final int CONNECT_TIMEOUT_MS = 15000;
    private static final int READ_TIMEOUT_MS = 60000;

    private AppUpdateRepository() { }

    public interface ProgressListener {
        void onProgress(long downloadedBytes, long totalBytes);
    }


    /**
     * Clears obsolete APK downloads from OAgin's private update directory.
     * Only files matching OAgin's own versioned APK naming contract are removed.
     */
    public static int cleanupDownloadedApks(Context context) throws IOException {
        if (context == null) return 0;
        return cleanupDownloadedApks(context.getFilesDir());
    }

    static int cleanupDownloadedApks(File filesDirectory) throws IOException {
        if (filesDirectory == null) return 0;
        File privateFiles = filesDirectory.getCanonicalFile();
        if (Files.isSymbolicLink(privateFiles.toPath()) || !privateFiles.isDirectory()) {
            throw new IOException("OAgin private files directory is not safe for update cleanup.");
        }
        File updateRoot = new File(privateFiles, "app-updates");
        if (Files.isSymbolicLink(updateRoot.toPath())) {
            throw new IOException("Refusing a symbolic link in the OAgin app-update directory.");
        }
        if (!updateRoot.exists()) return 0;
        File canonicalUpdateRoot = updateRoot.getCanonicalFile();
        if (!canonicalUpdateRoot.getPath().startsWith(privateFiles.getPath() + File.separator)
                || !canonicalUpdateRoot.isDirectory()) {
            throw new IOException("OAgin app-update directory escaped private storage.");
        }
        File[] entries = canonicalUpdateRoot.listFiles();
        if (entries == null) throw new IOException("Could not list OAgin's app-update directory.");
        Pattern ownedDownload = Pattern.compile(
                "^OAgin-v[0-9]+\\.[0-9]+\\.[0-9]+-Android-ARM64-debug\\.apk(?:\\.part)?$");
        int removed = 0;
        for (File entry : entries) {
            if (!ownedDownload.matcher(entry.getName()).matches()) continue;
            if (entry.isDirectory() && !Files.isSymbolicLink(entry.toPath())) continue;
            if (!entry.delete()) throw new IOException("Could not remove an obsolete OAgin APK download.");
            removed++;
        }
        return removed;
    }

    public static AppUpdateRelease fetchLatestRelease(String repository) throws IOException {
        String repo = GitHubCoreRepository.validateRepository(repository);
        AppUpdateRelease latest = null;
        // The repository publishes Engine Core Releases and APK Releases together.
        // GitHub's /releases/latest may therefore point at a motor package; scan release
        // pages and select the greatest stable vMAJOR.MINOR.PATCH application release.
        for (int page = 1; page <= 5; page++) {
            URL url = new URL("https://api.github.com/repos/" + repo
                    + "/releases?per_page=100&page=" + page);
            byte[] response = readResponse(url, "application/vnd.github+json", MAX_METADATA_BYTES);
            JSONArray releases;
            try {
                releases = new JSONArray(new String(response, StandardCharsets.UTF_8));
            } catch (JSONException failure) {
                throw new IOException("GitHub returned invalid OAgin release metadata.", failure);
            }
            if (releases.length() == 0) break;
            AppUpdateRelease pageLatest = selectLatestAppRelease(repo, releases);
            if (pageLatest != null && (latest == null
                    || compareVersions(pageLatest.versionName, latest.versionName) > 0)) {
                latest = pageLatest;
            }
            if (releases.length() < 100) break;
        }
        return latest;
    }

    static AppUpdateRelease selectLatestAppRelease(String repository, JSONArray releases) throws IOException {
        String repo = GitHubCoreRepository.validateRepository(repository);
        if (releases == null) return null;
        AppUpdateRelease latest = null;
        for (int i = 0; i < releases.length(); i++) {
            JSONObject item = releases.optJSONObject(i);
            if (item == null) continue;
            AppUpdateRelease parsed = parseLatestRelease(repo, item);
            if (parsed != null && (latest == null
                    || compareVersions(parsed.versionName, latest.versionName) > 0)) {
                latest = parsed;
            }
        }
        return latest;
    }

    static AppUpdateRelease parseLatestRelease(String repository, JSONObject release) throws IOException {
        String repo = GitHubCoreRepository.validateRepository(repository);
        if (release == null || release.optBoolean("draft", false)
                || release.optBoolean("prerelease", false)) return null;

        String tagName = release.optString("tag_name", "");
        Matcher versionMatcher = TAG.matcher(tagName);
        if (!versionMatcher.matches()) return null;
        String versionName = versionMatcher.group(1) + "." + versionMatcher.group(2)
                + "." + versionMatcher.group(3);

        String apkName = "OAgin-v" + versionName + "-Android-ARM64-debug.apk";
        String checksumName = apkName + ".sha256";
        JSONArray assets = release.optJSONArray("assets");
        if (assets == null) throw new IOException("The latest OAgin release has no APK assets.");

        String apkUrl = null;
        String checksumUrl = null;
        long apkSize = 0L;
        for (int i = 0; i < assets.length(); i++) {
            JSONObject asset = assets.optJSONObject(i);
            if (asset == null) continue;
            String name = asset.optString("name", "");
            if (apkName.equals(name)) {
                apkUrl = asset.optString("url", null);
                apkSize = asset.optLong("size", 0L);
            } else if (checksumName.equals(name)) {
                checksumUrl = asset.optString("url", null);
            }
        }
        if (apkUrl == null || checksumUrl == null || apkSize <= 0 || apkSize > MAX_APK_BYTES) {
            throw new IOException("The latest OAgin release is missing its ARM64 APK or SHA-256 asset.");
        }
        validateAssetApiUrl(repo, apkUrl);
        validateAssetApiUrl(repo, checksumUrl);

        return new AppUpdateRelease(versionName, tagName,
                release.optString("name", "OAgin " + versionName),
                release.optString("published_at", release.optString("created_at", "")),
                apkName, apkUrl, checksumUrl, apkSize);
    }

    public static boolean isNewerThanInstalled(String installedVersionName,
                                               AppUpdateRelease release) {
        if (release == null || installedVersionName == null) return false;
        return compareVersions(release.versionName, installedVersionName) > 0;
    }

    private static int compareVersions(String left, String right) {
        int[] a = parseVersion(left);
        int[] b = parseVersion(right);
        if (a == null || b == null) return 0;
        for (int i = 0; i < 3; i++) {
            if (a[i] != b[i]) return Integer.compare(a[i], b[i]);
        }
        return 0;
    }

    public static String installedVersionName(Context context) throws IOException {
        try {
            PackageInfo info = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
            return info.versionName == null ? "" : info.versionName;
        } catch (PackageManager.NameNotFoundException failure) {
            throw new IOException("Could not read the installed OAgin version.", failure);
        }
    }

    public static File downloadAndVerify(Context context, AppUpdateRelease release,
                                         ProgressListener listener) throws IOException {
        if (context == null || release == null) throw new IllegalArgumentException("Context and release are required.");
        if (release.apkSizeBytes <= 0 || release.apkSizeBytes > MAX_APK_BYTES) {
            throw new IOException("The OAgin APK exceeds the download size limit.");
        }
        String expectedAssetName = "OAgin-v" + release.versionName + "-Android-ARM64-debug.apk";
        if (!expectedAssetName.equals(release.apkAssetName)) {
            throw new IOException("The OAgin APK asset name does not match its release version.");
        }

        File root = new File(context.getFilesDir(), "app-updates").getCanonicalFile();
        if (Files.isSymbolicLink(root.toPath())) throw new IOException("The app update directory must not be a symbolic link.");
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("Could not create the private app-update directory.");
        File canonicalFiles = context.getFilesDir().getCanonicalFile();
        if (!root.getPath().startsWith(canonicalFiles.getPath() + File.separator)) {
            throw new IOException("The app-update directory escaped OAgin's private storage.");
        }

        File partial = new File(root, release.apkAssetName + ".part");
        File apk = new File(root, release.apkAssetName);
        if (Files.isSymbolicLink(partial.toPath()) || Files.isSymbolicLink(apk.toPath())) {
            throw new IOException("Refusing symbolic links in the private OAgin APK update directory.");
        }
        if (partial.exists() && (!partial.isFile() || !partial.delete())) {
            throw new IOException("Could not safely clear the previous partial APK download.");
        }

        try {
            GitHubCoreRepository.downloadAsset(DEFAULT_REPOSITORY, release.apkAssetUrl,
                    partial, MAX_APK_BYTES, listener == null ? null : listener::onProgress);
            if (partial.length() != release.apkSizeBytes) {
                throw new IOException("Downloaded OAgin APK size does not match GitHub Release metadata.");
            }

            byte[] checksumBytes = GitHubCoreRepository.downloadSmallAsset(
                    DEFAULT_REPOSITORY, release.checksumAssetUrl, 4096L);
            String checksumText = new String(checksumBytes, StandardCharsets.UTF_8);
            Matcher hashMatcher = SHA256.matcher(checksumText);
            if (!hashMatcher.find()) throw new IOException("The OAgin APK checksum asset is malformed.");
            String expectedHash = hashMatcher.group(1).toLowerCase(Locale.ROOT);
            String actualHash = sha256(partial);
            if (!expectedHash.equals(actualHash)) {
                throw new IOException("The downloaded OAgin APK failed SHA-256 verification.");
            }

            verifyApkMatchesInstalledApplication(context, partial, release);
            if (apk.exists() && !apk.delete()) throw new IOException("Could not replace the previous verified APK download.");
            if (!partial.renameTo(apk)) throw new IOException("Could not finalize the verified OAgin APK download.");
            return apk;
        } catch (IOException failure) {
            if (partial.exists()) partial.delete();
            throw failure;
        }
    }

    private static void verifyApkMatchesInstalledApplication(Context context, File apk,
                                                             AppUpdateRelease release) throws IOException {
        PackageManager manager = context.getPackageManager();
        try {
            PackageInfo installed = manager.getPackageInfo(
                    context.getPackageName(), PackageManager.GET_SIGNING_CERTIFICATES);
            PackageInfo candidate = manager.getPackageArchiveInfo(
                    apk.getAbsolutePath(), PackageManager.GET_SIGNING_CERTIFICATES);
            if (candidate == null || candidate.applicationInfo == null) {
                throw new IOException("The downloaded file is not a readable Android APK.");
            }
            if (!context.getPackageName().equals(candidate.packageName)) {
                throw new IOException("The downloaded APK belongs to a different Android application.");
            }
            if (candidate.getLongVersionCode() <= installed.getLongVersionCode()) {
                throw new IOException("The downloaded APK does not have a higher versionCode than the installed app.");
            }
            String candidateVersion = stripBuildSuffix(candidate.versionName);
            if (!release.versionName.equals(candidateVersion)) {
                throw new IOException("The APK's internal versionName does not match its GitHub Release tag.");
            }
            if (!signingCertificates(installed).equals(signingCertificates(candidate))) {
                throw new IOException("The APK signing certificate does not match the installed OAgin application.");
            }
        } catch (PackageManager.NameNotFoundException failure) {
            throw new IOException("Could not verify the installed OAgin package identity.", failure);
        }
    }

    private static Set<String> signingCertificates(PackageInfo info) throws IOException {
        SigningInfo signingInfo = info.signingInfo;
        if (signingInfo == null) throw new IOException("The installed or downloaded APK has no signing certificate metadata.");
        Signature[] signatures = signingInfo.getApkContentsSigners();
        if (signatures == null || signatures.length == 0) {
            throw new IOException("The installed or downloaded APK has no APK content signer.");
        }
        Set<String> result = new TreeSet<>();
        for (Signature signature : signatures) result.add(signature.toCharsString());
        return result;
    }

    private static String stripBuildSuffix(String value) {
        if (value == null) return "";
        String normalized = value.trim();
        if (normalized.endsWith("-debug")) normalized = normalized.substring(0, normalized.length() - 6);
        return normalized;
    }

    private static int[] parseVersion(String value) {
        String normalized = stripLeadingV(stripBuildSuffix(value.trim()));
        Matcher matcher = VERSION.matcher(normalized);
        if (!matcher.matches()) return null;
        try {
            return new int[]{Integer.parseInt(matcher.group(1)),
                    Integer.parseInt(matcher.group(2)), Integer.parseInt(matcher.group(3))};
        } catch (NumberFormatException failure) {
            return null;
        }
    }

    private static String stripLeadingV(String value) {
        return value.startsWith("v") || value.startsWith("V") ? value.substring(1) : value;
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
            }
            StringBuilder result = new StringBuilder(64);
            for (byte value : digest.digest()) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (java.security.NoSuchAlgorithmException impossible) {
            throw new IOException("SHA-256 is unavailable on this Android device.", impossible);
        }
    }

    private static byte[] readResponse(URL url, String accept, long maxBytes) throws IOException {
        if (!"https".equalsIgnoreCase(url.getProtocol())
                || !"api.github.com".equalsIgnoreCase(url.getHost())) {
            throw new IOException("Only the public GitHub HTTPS API is accepted for OAgin updates.");
        }
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        connection.setConnectTimeout(CONNECT_TIMEOUT_MS);
        connection.setReadTimeout(READ_TIMEOUT_MS);
        connection.setInstanceFollowRedirects(false);
        connection.setRequestProperty("User-Agent", "OAgin-Android-App-Updater");
        connection.setRequestProperty("Accept", accept);
        connection.setRequestProperty("X-GitHub-Api-Version", "2022-11-28");
        try {
            int code = connection.getResponseCode();
            if (code != HttpURLConnection.HTTP_OK) {
                throw new IOException("GitHub app-update check failed with HTTP " + code + ".");
            }
            long expected = connection.getContentLengthLong();
            if (expected > maxBytes) throw new IOException("GitHub app-update metadata exceeded its size limit.");
            try (InputStream input = connection.getInputStream();
                 ByteArrayOutputStream output = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[16 * 1024];
                long total = 0;
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count == 0) continue;
                    total += count;
                    if (total > maxBytes) throw new IOException("GitHub app-update metadata exceeded its size limit.");
                    output.write(buffer, 0, count);
                }
                return output.toByteArray();
            }
        } finally {
            connection.disconnect();
        }
    }

    private static void validateAssetApiUrl(String repository, String value) throws IOException {
        String repo = GitHubCoreRepository.validateRepository(repository);
        URL url = new URL(value);
        String expectedPath = "/repos/" + repo + "/releases/assets/";
        if (!"https".equalsIgnoreCase(url.getProtocol())
                || !"api.github.com".equalsIgnoreCase(url.getHost())
                || (url.getPort() != -1 && url.getPort() != 443)
                || url.getUserInfo() != null
                || !url.getPath().startsWith(expectedPath)
                || !url.getPath().substring(expectedPath.length()).matches("[0-9]+")
                || url.getQuery() != null || url.getRef() != null) {
            throw new IOException("The OAgin APK asset URL does not belong to the configured public repository.");
        }
    }
}
