package com.oagin.app.cores;

import android.content.Context;
import android.net.Uri;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.zip.GZIPInputStream;

/** Transactional installer for OAgin's independently versioned ARM64 engine Release bundles. */
public final class EngineCoreInstaller {
    public interface ProgressListener {
        void onProgress(String stage, long completed, long total);
    }

    private static final long MAX_ARCHIVE_BYTES = 2L * 1024L * 1024L * 1024L;
    private static final long MAX_EXTRACTED_BYTES = 4L * 1024L * 1024L * 1024L;
    private static final int MAX_TAR_ENTRIES = 100000;
    private static final int MAX_PATH_LENGTH = 1024;
    private static final String ACTIVE_FILE = "active-core.json";

    private EngineCoreInstaller() { }

    public static InstalledCore install(Context context, String repository,
                                        CoreRelease release, ProgressListener listener) throws Exception {
        if (context == null || release == null) throw new IllegalArgumentException("Context and Core release are required.");
        if (!release.engineId.matches("[a-z0-9-]{1,80}") || release.buildNumber <= 0) {
            throw new IOException("Core release identity is invalid.");
        }
        String safeRepository = GitHubCoreRepository.validateRepository(repository);
        File root = new File(context.getFilesDir(), "oagin/engine-cores").getCanonicalFile();
        ensureDirectory(root);
        File engineRoot = new File(root, release.engineId);
        ensureDirectory(engineRoot);
        File finalDirectory = new File(engineRoot, release.version());
        InstalledCore already = readInstalled(context, release.engineId);
        if (already != null && already.buildNumber == release.buildNumber
                && already.archiveSha256.length() == 64) {
            return already.withGameDirectoryProvisioning(
                    CoreGameDirectoryProvisioner.provision(context, already));
        }

        File staging = new File(engineRoot, ".installing-" + release.buildNumber);
        deleteTree(staging);
        ensureDirectory(staging);
        File archive = new File(staging, "core.tar.gz");
        File payload = new File(staging, "payload");
        ensureDirectory(payload);

        try {
            if (listener != null) listener.onProgress("Downloading Core archive", 0, release.archiveSizeBytes);
            GitHubCoreRepository.downloadAsset(safeRepository, release.archiveAssetUrl, archive,
                    MAX_ARCHIVE_BYTES, (done, total) -> {
                        if (listener != null) listener.onProgress("Downloading Core archive", done, total);
                    });
            if (archive.length() != release.archiveSizeBytes) {
                throw new IOException("Downloaded Core archive size does not match GitHub Release metadata.");
            }
            String expectedHash = readExpectedChecksum(safeRepository, release);
            String actualHash = sha256(archive);
            if (!expectedHash.equalsIgnoreCase(actualHash)) {
                throw new IOException("Core archive SHA-256 does not match the GitHub checksum asset.");
            }
            if (listener != null) listener.onProgress("Checking Core archive", 1, 1);

            TarGzExtractor.extract(archive, payload, listener);
            return activateExtractedPayload(context, safeRepository, release, actualHash,
                    staging, archive, payload, listener);
        } catch (Exception failure) {
            deleteTree(staging);
            throw failure;
        }
    }

    /**
     * Imports a Core archive selected by the user. Local imports are intentionally separate
     * from the public GitHub Core Store: private builds derived from a user's commercial game
     * executable must never be published as public Release assets.
     */
    public static InstalledCore installLocalArchive(Context context, Uri archiveUri,
                                                    ProgressListener listener) throws Exception {
        if (context == null || archiveUri == null) {
            throw new IllegalArgumentException("Context and local Core archive URI are required.");
        }
        File temporaryArchive = new File(context.getCacheDir(),
                "oagin-local-core-" + UUID.randomUUID().toString() + ".tar.gz");
        File root = new File(context.getFilesDir(), "oagin/engine-cores").getCanonicalFile();
        ensureDirectory(root);
        File preflight = new File(root, ".local-preflight-" + UUID.randomUUID().toString());
        File preflightPayload = new File(preflight, "payload");
        File staging = null;
        try {
            copyLocalArchive(context, archiveUri, temporaryArchive, listener);
            String archiveHash = sha256(temporaryArchive);
            ensureDirectory(preflight);
            ensureDirectory(preflightPayload);
            TarGzExtractor.extract(temporaryArchive, preflightPayload, listener);

            File runtimeManifestFile = findRuntimeManifest(preflightPayload);
            if (runtimeManifestFile == null) {
                throw new IOException("Selected file is not an OAgin Core archive: runtime manifest is missing.");
            }
            JSONObject runtimeManifest = new JSONObject(readUtf8(runtimeManifestFile, 2L * 1024L * 1024L));
            String engineId = runtimeManifest.optString("engineId", "");
            long buildNumber = runtimeManifest.optLong("buildNumber", -1L);
            if (!engineId.matches("[a-z0-9][a-z0-9-]{0,79}") || buildNumber <= 0) {
                throw new IOException("Local Core manifest must declare a valid engineId and positive buildNumber.");
            }
            CoreRelease release = new CoreRelease(
                    engineId,
                    buildNumber,
                    "local-" + engineId + "-" + buildNumber,
                    runtimeManifest.optString("game", engineId),
                    runtimeManifest.optString("verifiedAtUtc", "local import"),
                    "",
                    "",
                    "",
                    temporaryArchive.length()
            );

            File engineRoot = new File(root, engineId);
            ensureDirectory(engineRoot);
            InstalledCore already = readInstalled(context, engineId);
            if (already != null && already.buildNumber == buildNumber
                    && archiveHash.equalsIgnoreCase(already.archiveSha256)) {
                deleteTree(preflight);
                return already.withGameDirectoryProvisioning(
                        CoreGameDirectoryProvisioner.provision(context, already));
            }
            if (already != null && already.buildNumber > buildNumber) {
                throw new IOException("Selected local Core is older than the installed build; refusing to roll back.");
            }

            staging = new File(engineRoot, ".installing-" + buildNumber);
            deleteTree(staging);
            ensureDirectory(staging);
            File payload = new File(staging, "payload");
            if (!preflightPayload.renameTo(payload)) {
                throw new IOException("Could not move the verified local Core payload into private staging.");
            }
            deleteTree(preflight);
            return activateExtractedPayload(context, "local-file", release, archiveHash,
                    staging, temporaryArchive, payload, listener);
        } catch (Exception failure) {
            deleteTree(preflight);
            if (staging != null) deleteTree(staging);
            throw failure;
        } finally {
            if (temporaryArchive.exists() && !temporaryArchive.delete()) {
                temporaryArchive.deleteOnExit();
            }
        }
    }

    private static void copyLocalArchive(Context context, Uri source, File destination,
                                         ProgressListener listener) throws IOException {
        InputStream raw = context.getContentResolver().openInputStream(source);
        if (raw == null) throw new IOException("Android could not open the selected Core archive.");
        long copied = 0;
        try (InputStream input = new BufferedInputStream(raw);
             FileOutputStream rawOutput = new FileOutputStream(destination, false);
             BufferedOutputStream output = new BufferedOutputStream(rawOutput)) {
            byte[] buffer = new byte[128 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                copied += count;
                if (copied > MAX_ARCHIVE_BYTES) {
                    throw new IOException("Selected local Core archive exceeds OAgin's 2 GiB limit.");
                }
                output.write(buffer, 0, count);
                if (listener != null) listener.onProgress("Copying local Core archive", copied, -1);
            }
            output.flush();
            rawOutput.getFD().sync();
        } catch (IOException | RuntimeException failure) {
            if (destination.exists()) destination.delete();
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not copy the selected Core archive.", failure);
        }
        if (copied <= 0) {
            destination.delete();
            throw new IOException("Selected local Core archive is empty.");
        }
    }

    private static InstalledCore activateExtractedPayload(Context context, String repository,
                                                           CoreRelease release, String actualHash,
                                                           File staging, File archive, File payload,
                                                           ProgressListener listener) throws Exception {
        File runtimeManifestFile = findRuntimeManifest(payload);
        if (runtimeManifestFile == null) throw new IOException("Core archive has no OAgin runtime manifest.");
        JSONObject runtimeManifest = new JSONObject(readUtf8(runtimeManifestFile, 2L * 1024L * 1024L));
        validateRuntimeManifest(release, runtimeManifest);

        JSONArray packaged = runtimeManifest.optJSONArray("nativeLibrariesPackaged");
        JSONObject libraryHashes = runtimeManifest.optJSONObject("nativeLibrarySha256");
        if (packaged == null || packaged.length() == 0 || libraryHashes == null) {
            throw new IOException("Core manifest has no verified native-library inventory.");
        }
        CorePluginDescriptor.fromRuntimeManifest(release.engineId, runtimeManifest, packaged);
        CoreCatalogDescriptor.fromRuntimeManifest(release.engineId, runtimeManifest);
        Map<String, File> libraryFiles = findLibraries(payload, packaged);
        Map<String, String> verifiedHashes = new LinkedHashMap<>();
        for (int i = 0; i < packaged.length(); i++) {
            String name = packaged.optString(i, "");
            File library = libraryFiles.get(name);
            String expected = libraryHashes.optString(name, "");
            if (library == null || !expected.matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Core library inventory or SHA-256 is incomplete: " + name);
            }
            verifyArm64Elf(library);
            String actual = sha256(library);
            if (!expected.equalsIgnoreCase(actual)) {
                throw new IOException("Core library hash mismatch: " + name);
            }
            verifiedHashes.put(name, actual);
        }

        List<String> loadOrder = computeDependencyOrder(libraryFiles);
        JSONObject installedJson = new JSONObject();
        installedJson.put("schemaVersion", 1);
        installedJson.put("engineId", release.engineId);
        installedJson.put("version", release.version());
        installedJson.put("buildNumber", release.buildNumber);
        installedJson.put("releaseTag", release.tagName);
        installedJson.put("repository", repository);
        installedJson.put("publishedAt", release.publishedAt);
        installedJson.put("archiveSha256", actualHash);
        installedJson.put("runtimeManifest", relativePath(payload, runtimeManifestFile));
        installedJson.put("abi", "arm64-v8a");
        installedJson.put("native16kAligned", true);
        JSONArray librariesJson = new JSONArray();
        for (String name : loadOrder) {
            JSONObject library = new JSONObject();
            library.put("name", name);
            library.put("path", relativePath(payload, libraryFiles.get(name)));
            library.put("sha256", verifiedHashes.get(name));
            librariesJson.put(library);
        }
        installedJson.put("libraries", librariesJson);
        writeUtf8(new File(staging, "installed-core.json"), installedJson.toString(2));

        if (archive != null && archive.exists()
                && archive.getParentFile() != null
                && archive.getParentFile().getCanonicalFile().equals(staging.getCanonicalFile())
                && !archive.delete()) {
            throw new IOException("Could not remove temporary Core archive.");
        }
        File engineRoot = staging.getParentFile();
        File finalDirectory = new File(engineRoot, release.version());
        if (finalDirectory.exists()) deleteTree(finalDirectory);
        if (!staging.renameTo(finalDirectory)) {
            throw new IOException("Could not atomically finalize the Engine Core version.");
        }
        JSONObject active = new JSONObject();
        active.put("engineId", release.engineId);
        active.put("version", release.version());
        active.put("buildNumber", release.buildNumber);
        writeAtomically(new File(engineRoot, ACTIVE_FILE), active.toString());

        cleanupOldVersions(engineRoot, release.version());
        InstalledCore installed = readInstalled(context, release.engineId);
        if (installed == null) throw new IOException("Installed Core could not be reopened after activation.");
        CoreGameDirectoryProvisioner.Result directories =
                CoreGameDirectoryProvisioner.provision(context, installed);
        installed = installed.withGameDirectoryProvisioning(directories);
        if (listener != null) listener.onProgress("Core installed and verified", 1, 1);
        return installed;
    }

    /** Lists all currently active, structurally readable Core installations. */
    public static List<InstalledCore> listInstalledCores(Context context) {
        if (context == null) return Collections.emptyList();
        List<InstalledCore> result = new ArrayList<>();
        try {
            File root = new File(context.getFilesDir(), "oagin/engine-cores").getCanonicalFile();
            File[] engines = root.listFiles();
            if (engines == null) return Collections.emptyList();
            for (File engineDirectory : engines) {
                if (Files.isSymbolicLink(engineDirectory.toPath())
                        || !engineDirectory.isDirectory()
                        || !engineDirectory.getName().matches("[a-z0-9][a-z0-9-]{0,79}")) continue;
                File canonical = engineDirectory.getCanonicalFile();
                if (!canonical.getPath().startsWith(root.getPath() + File.separator)) continue;
                InstalledCore installed = readInstalled(context, engineDirectory.getName());
                if (installed != null) result.add(installed);
            }
            result.sort(Comparator.comparing(core -> core.engineId));
        } catch (IOException ignored) {
            return Collections.emptyList();
        }
        return Collections.unmodifiableList(result);
    }

    public static InstalledCore readInstalled(Context context, String engineId) {
        try {
            if (engineId == null || !engineId.matches("[a-z0-9-]{1,80}")) return null;
            File engineRoot = new File(context.getFilesDir(), "oagin/engine-cores/" + engineId).getCanonicalFile();
            File active = new File(engineRoot, ACTIVE_FILE);
            if (!active.isFile()) return null;
            JSONObject pointer = new JSONObject(readUtf8(active, 64 * 1024));
            if (!engineId.equals(pointer.optString("engineId", ""))) return null;
            String version = pointer.optString("version", "");
            if (!version.matches("[0-9]{1,20}")) return null;
            File versionDir = new File(engineRoot, version).getCanonicalFile();
            if (!versionDir.getPath().startsWith(engineRoot.getPath() + File.separator)) return null;
            File info = new File(versionDir, "installed-core.json");
            if (!info.isFile()) return null;
            JSONObject json = new JSONObject(readUtf8(info, 1024 * 1024));
            if (!engineId.equals(json.optString("engineId", ""))
                    || !version.equals(json.optString("version", ""))) return null;
            JSONArray libs = json.optJSONArray("libraries");
            if (libs == null || libs.length() == 0) return null;
            return new InstalledCore(engineId, version, json.optLong("buildNumber", 0),
                    json.optString("releaseTag", ""), json.optString("archiveSha256", ""),
                    versionDir, json, null);
        } catch (Exception ignored) {
            return null;
        }
    }

    public static final class InstalledCore {
        public final String engineId;
        public final String version;
        public final long buildNumber;
        public final String releaseTag;
        public final String archiveSha256;
        public final File versionDirectory;
        public final JSONObject metadata;
        public final CoreGameDirectoryProvisioner.Result gameDirectoryProvisioning;

        InstalledCore(String engineId, String version, long buildNumber, String releaseTag,
                      String archiveSha256, File versionDirectory, JSONObject metadata,
                      CoreGameDirectoryProvisioner.Result gameDirectoryProvisioning) {
            this.engineId = engineId;
            this.version = version;
            this.buildNumber = buildNumber;
            this.releaseTag = releaseTag;
            this.archiveSha256 = archiveSha256;
            this.versionDirectory = versionDirectory;
            this.metadata = metadata;
            this.gameDirectoryProvisioning = gameDirectoryProvisioning;
        }

        InstalledCore withGameDirectoryProvisioning(CoreGameDirectoryProvisioner.Result result) {
            return new InstalledCore(engineId, version, buildNumber, releaseTag, archiveSha256,
                    versionDirectory, metadata, result);
        }
    }

    private static String readExpectedChecksum(String repository, CoreRelease release) throws IOException {
        byte[] bytes = GitHubCoreRepository.downloadSmallAsset(repository, release.checksumAssetUrl, 32 * 1024);
        String text = new String(bytes, StandardCharsets.UTF_8).trim();
        String expectedFile = "OAgin-ARM64-" + release.engineId + "-" + release.buildNumber + ".tar.gz";
        java.util.regex.Matcher matcher = java.util.regex.Pattern
                .compile("^([0-9a-fA-F]{64})(?:\\s+\\*?(?:.*/)?" + java.util.regex.Pattern.quote(expectedFile) + ")?$")
                .matcher(text);
        if (!matcher.matches()) throw new IOException("GitHub checksum asset is not a valid SHA-256 file.");
        return matcher.group(1).toLowerCase(Locale.ROOT);
    }

    private static void validateRuntimeManifest(CoreRelease release, JSONObject manifest) throws IOException {
        String abi = manifest.optString("nativeBuildAbi", manifest.optString("nativeAbi", ""));
        if (!"arm64-v8a".equals(abi)) throw new IOException("Core is not built for Android arm64-v8a.");
        if (!manifest.optBoolean("native16kAligned", false)) throw new IOException("Core has no 16 KB ELF alignment attestation.");
        if (!manifest.optBoolean("nativeBuildCompleted", false)) throw new IOException("Core manifest does not confirm a completed native build.");
        Object commercialDataFlag = manifest.opt("commercialGameDataBundled");
        if (!(commercialDataFlag instanceof Boolean) || ((Boolean) commercialDataFlag)) {
            throw new IOException("Core manifest must explicitly confirm that commercial game data is not bundled.");
        }
        String runtimeId = manifest.optString("engineId", "");
        if (!runtimeId.isEmpty() && !runtimeId.equals(release.engineId)) {
            throw new IOException("Core archive engine ID does not match its GitHub Release tag.");
        }
    }

    private static File findRuntimeManifest(File payload) throws IOException {
        List<File> matches = new ArrayList<>();
        collectRuntimeManifests(payload, matches, 0);
        if (matches.size() != 1) {
            throw new IOException(matches.isEmpty()
                    ? "Core package has no oagin-*-runtime.json manifest."
                    : "Core package contains more than one runtime manifest.");
        }
        return matches.get(0);
    }

    private static void collectRuntimeManifests(File directory, List<File> matches, int depth) throws IOException {
        if (depth > 40) throw new IOException("Core package directory nesting is excessive.");
        File[] children = directory.listFiles();
        if (children == null) throw new IOException("Could not inspect extracted Core package.");
        for (File child : children) {
            if (child.isDirectory()) collectRuntimeManifests(child, matches, depth + 1);
            else if (child.isFile() && child.getName().startsWith("oagin-")
                    && child.getName().endsWith("-runtime.json")) matches.add(child);
        }
    }

    private static Map<String, File> findLibraries(File payload, JSONArray names) throws IOException {
        Map<String, List<File>> found = new HashMap<>();
        collectLibraries(payload, found, 0);
        Map<String, File> result = new LinkedHashMap<>();
        Set<String> uniqueNames = new HashSet<>();
        for (int i = 0; i < names.length(); i++) {
            String name = names.optString(i, "");
            if (!name.matches("lib[A-Za-z0-9_.+-]+\\.so") || !uniqueNames.add(name)) {
                throw new IOException("Unsafe or duplicate native library name: " + name);
            }
            List<File> matches = found.get(name);
            if (matches == null || matches.isEmpty()) throw new IOException("Core package is missing " + name);
            if (matches.size() > 1) {
                File preferred = null;
                for (File file : matches) {
                    String path = file.getPath().replace('\\', '/');
                    if (path.contains("/jniLibs/arm64-v8a/")) {
                        if (preferred != null) throw new IOException("Core package has duplicate ARM64 libraries: " + name);
                        preferred = file;
                    }
                }
                if (preferred == null) throw new IOException("Core package has ambiguous duplicate libraries: " + name);
                result.put(name, preferred);
            } else {
                result.put(name, matches.get(0));
            }
        }
        return result;
    }

    private static void collectLibraries(File directory, Map<String, List<File>> found, int depth) throws IOException {
        if (depth > 40) throw new IOException("Core package directory nesting is excessive.");
        File[] children = directory.listFiles();
        if (children == null) throw new IOException("Could not inspect extracted Core package.");
        for (File child : children) {
            if (child.isDirectory()) collectLibraries(child, found, depth + 1);
            else if (child.isFile() && child.getName().endsWith(".so")) {
                found.computeIfAbsent(child.getName(), key -> new ArrayList<>()).add(child);
            }
        }
    }

    private static List<String> computeDependencyOrder(Map<String, File> libraries) throws IOException {
        Map<String, Set<String>> dependencies = new LinkedHashMap<>();
        for (Map.Entry<String, File> entry : libraries.entrySet()) {
            Set<String> needed = ElfDependencies.read(entry.getValue());
            needed.retainAll(libraries.keySet());
            dependencies.put(entry.getKey(), needed);
        }
        List<String> order = new ArrayList<>();
        Set<String> visiting = new HashSet<>();
        Set<String> visited = new HashSet<>();
        for (String name : libraries.keySet()) visit(name, dependencies, visiting, visited, order);
        return order;
    }

    private static void visit(String name, Map<String, Set<String>> dependencies,
                              Set<String> visiting, Set<String> visited, List<String> order) throws IOException {
        if (visited.contains(name)) return;
        if (!visiting.add(name)) throw new IOException("Core native-library dependency cycle detected.");
        for (String dependency : dependencies.getOrDefault(name, Collections.emptySet())) {
            visit(dependency, dependencies, visiting, visited, order);
        }
        visiting.remove(name);
        visited.add(name);
        order.add(name);
    }

    private static void verifyArm64Elf(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            if (input.length() < 64 || input.readUnsignedByte() != 0x7f
                    || input.readUnsignedByte() != 'E' || input.readUnsignedByte() != 'L'
                    || input.readUnsignedByte() != 'F') throw new IOException("Invalid ELF native library: " + file.getName());
            int elfClass = input.readUnsignedByte();
            int data = input.readUnsignedByte();
            input.seek(18);
            int machine = input.readUnsignedByte() | (input.readUnsignedByte() << 8);
            if (elfClass != 2 || data != 1 || machine != 183) {
                throw new IOException("Native library is not ELF64 little-endian AArch64: " + file.getName());
            }

            input.seek(32);
            long programHeaderOffset = readLongLE(input);
            input.seek(54);
            int programHeaderSize = readShortLE(input);
            int programHeaderCount = readShortLE(input);
            if (programHeaderSize < 56 || programHeaderCount <= 0 || programHeaderCount > 4096
                    || programHeaderOffset < 64
                    || programHeaderOffset > input.length()
                    || (long) programHeaderCount * programHeaderSize > input.length() - programHeaderOffset) {
                throw new IOException("Native library has an invalid ELF program-header table: " + file.getName());
            }

            int loadSegments = 0;
            for (int i = 0; i < programHeaderCount; i++) {
                input.seek(programHeaderOffset + (long) i * programHeaderSize);
                long type = readIntLE(input);
                if (type != 1) continue; // PT_LOAD
                input.skipBytes(4);
                long offset = readLongLE(input);
                long virtualAddress = readLongLE(input);
                input.skipBytes(8);
                long fileSize = readLongLE(input);
                input.skipBytes(8);
                long alignment = readLongLE(input);
                if (offset < 0 || virtualAddress < 0 || fileSize < 0 || offset > input.length()
                        || fileSize > input.length() - offset) {
                    throw new IOException("Native library PT_LOAD segment exceeds the file: " + file.getName());
                }
                if (alignment < 0x4000L || alignment % 0x4000L != 0
                        || (alignment & (alignment - 1L)) != 0
                        || offset % 0x4000L != virtualAddress % 0x4000L) {
                    throw new IOException("Native library does not meet 16 KB PT_LOAD alignment: " + file.getName());
                }
                loadSegments++;
            }
            if (loadSegments == 0) throw new IOException("Native library contains no PT_LOAD segment: " + file.getName());
        }
    }

    private static int readShortLE(RandomAccessFile input) throws IOException {
        return input.readUnsignedByte() | (input.readUnsignedByte() << 8);
    }

    private static long readIntLE(RandomAccessFile input) throws IOException {
        return input.readUnsignedByte() | ((long) input.readUnsignedByte() << 8)
                | ((long) input.readUnsignedByte() << 16) | ((long) input.readUnsignedByte() << 24);
    }

    private static long readLongLE(RandomAccessFile input) throws IOException {
        long value = 0;
        for (int i = 0; i < 8; i++) value |= (long) input.readUnsignedByte() << (8 * i);
        return value;
    }

    private static String readUtf8(File file, long maxBytes) throws IOException {
        if (file.length() < 0 || file.length() > maxBytes) throw new IOException("Core metadata file is too large.");
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static void writeUtf8(File file, String text) throws IOException {
        try (FileOutputStream output = new FileOutputStream(file, false)) {
            output.write(text.getBytes(StandardCharsets.UTF_8));
            output.flush();
            output.getFD().sync();
        }
    }

    private static void writeAtomically(File destination, String text) throws IOException {
        File temporary = new File(destination.getParentFile(), destination.getName() + ".tmp");
        writeUtf8(temporary, text);
        try {
            java.nio.file.Files.move(temporary.toPath(), destination.toPath(),
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE);
        } catch (java.nio.file.AtomicMoveNotSupportedException unsupported) {
            if (!temporary.renameTo(destination)) throw new IOException("Could not activate the installed Core.", unsupported);
        }
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = new BufferedInputStream(new FileInputStream(file))) {
            byte[] buffer = new byte[128 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        StringBuilder value = new StringBuilder(64);
        for (byte b : digest.digest()) value.append(String.format(Locale.ROOT, "%02x", b & 0xff));
        return value.toString();
    }

    private static String relativePath(File root, File child) throws IOException {
        String base = root.getCanonicalPath() + File.separator;
        String path = child.getCanonicalPath();
        if (!path.startsWith(base)) throw new IOException("Core manifest path escaped the package directory.");
        return path.substring(base.length()).replace(File.separatorChar, '/');
    }

    private static void ensureDirectory(File directory) throws IOException {
        if (directory.exists()) {
            if (!directory.isDirectory()) throw new IOException("Core storage path is not a directory.");
        } else if (!directory.mkdirs()) {
            throw new IOException("Could not create Core storage directory.");
        }
    }

    private static void cleanupOldVersions(File engineRoot, String activeVersion) {
        File[] children = engineRoot.listFiles();
        if (children == null) return;
        List<File> versions = new ArrayList<>();
        for (File child : children) {
            if (child.isDirectory() && child.getName().matches("[0-9]{1,20}") && !activeVersion.equals(child.getName())) {
                versions.add(child);
            }
        }
        versions.sort(Comparator.comparingLong(File::lastModified).reversed());
        for (int i = 1; i < versions.size(); i++) deleteTree(versions.get(i));
    }

    private static void deleteTree(File file) {
        if (file == null || !file.exists()) return;
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) for (File child : children) deleteTree(child);
        }
        // A failed cleanup is safe: a later install will retry it.
        //noinspection ResultOfMethodCallIgnored
        file.delete();
    }

    private static final class TarGzExtractor {
        private TarGzExtractor() { }

        static void extract(File archive, File destination, ProgressListener listener) throws IOException {
            String root = destination.getCanonicalPath() + File.separator;
            long extracted = 0;
            int entries = 0;
            try (InputStream input = new BufferedInputStream(new GZIPInputStream(new FileInputStream(archive), 128 * 1024))) {
                byte[] header = new byte[512];
                while (true) {
                    int read = readBlock(input, header);
                    if (read == 0 || allZero(header)) break;
                    if (read != 512) throw new IOException("Truncated TAR header in Core archive.");
                    verifyTarChecksum(header);
                    entries++;
                    if (entries > MAX_TAR_ENTRIES) throw new IOException("Core archive contains too many entries.");
                    String name = tarString(header, 0, 100);
                    String prefix = tarString(header, 345, 155);
                    if (!prefix.isEmpty()) name = prefix + "/" + name;
                    if (name.isEmpty() || name.length() > MAX_PATH_LENGTH) throw new IOException("Core archive contains an invalid path.");
                    File target = safeTarget(destination, root, name);
                    long size = tarOctal(header, 124, 12);
                    int type = header[156] & 0xff;
                    if (type == 0 || type == '0') {
                        if (size < 0 || extracted + size > MAX_EXTRACTED_BYTES) throw new IOException("Core archive exceeds the extraction size limit.");
                        File parent = target.getParentFile();
                        ensureDirectory(parent);
                        if (target.exists()) throw new IOException("Core archive contains duplicate paths.");
                        try (FileOutputStream output = new FileOutputStream(target, false)) {
                            copyExactly(input, output, size);
                        }
                        extracted += size;
                        skipExactly(input, (512 - (size % 512)) % 512);
                    } else if (type == '5') {
                        ensureDirectory(target);
                        if (size > 0) {
                            if (size > 1024 * 1024) throw new IOException("Invalid TAR directory entry.");
                            skipExactly(input, size);
                            skipExactly(input, (512 - (size % 512)) % 512);
                        }
                    } else {
                        // Symlinks, hardlinks, devices, PAX and GNU long-name records are not allowed.
                        throw new IOException("Core archive contains an unsupported TAR entry type.");
                    }
                    if (listener != null) listener.onProgress("Extracting Core archive", extracted, archive.length());
                }
            }
        }

        private static File safeTarget(File destination, String root, String name) throws IOException {
            if (name.startsWith("/") || name.startsWith("\\") || name.indexOf('\\') >= 0
                    || name.matches("^[A-Za-z]:.*")) throw new IOException("Core archive contains an absolute path.");
            while (name.endsWith("/")) name = name.substring(0, name.length() - 1);
            String[] parts = name.split("/");
            for (String part : parts) {
                if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                    throw new IOException("Core archive contains a path traversal entry.");
                }
            }
            File target = new File(destination, name).getCanonicalFile();
            if (!target.getPath().startsWith(root)) throw new IOException("Core archive path escaped the installation directory.");
            return target;
        }

        private static int readBlock(InputStream input, byte[] header) throws IOException {
            int offset = 0;
            while (offset < header.length) {
                int count = input.read(header, offset, header.length - offset);
                if (count < 0) return offset;
                if (count == 0) continue;
                offset += count;
            }
            return offset;
        }

        private static boolean allZero(byte[] data) {
            for (byte value : data) if (value != 0) return false;
            return true;
        }

        private static String tarString(byte[] header, int offset, int length) {
            int end = offset;
            while (end < offset + length && header[end] != 0) end++;
            return new String(header, offset, end - offset, StandardCharsets.UTF_8);
        }

        private static long tarOctal(byte[] header, int offset, int length) throws IOException {
            long value = 0;
            boolean found = false;
            for (int i = offset; i < offset + length; i++) {
                int current = header[i] & 0xff;
                if (current == 0 || current == ' ') {
                    if (found) break;
                    continue;
                }
                if (current < '0' || current > '7') throw new IOException("Unsupported TAR numeric field.");
                found = true;
                value = (value << 3) + (current - '0');
                if (value > MAX_EXTRACTED_BYTES) throw new IOException("TAR entry size is excessive.");
            }
            return found ? value : 0;
        }

        private static void verifyTarChecksum(byte[] header) throws IOException {
            long expected = tarOctal(header, 148, 8);
            long actual = 0;
            for (int i = 0; i < header.length; i++) {
                actual += (i >= 148 && i < 156) ? 32 : (header[i] & 0xff);
            }
            if (expected != actual) throw new IOException("Core archive TAR header checksum is invalid.");
        }

        private static void copyExactly(InputStream input, FileOutputStream output, long size) throws IOException {
            byte[] buffer = new byte[128 * 1024];
            long remaining = size;
            while (remaining > 0) {
                int count = input.read(buffer, 0, (int) Math.min(buffer.length, remaining));
                if (count < 0) throw new IOException("Truncated file in Core archive.");
                if (count == 0) continue;
                output.write(buffer, 0, count);
                remaining -= count;
            }
        }

        private static void skipExactly(InputStream input, long size) throws IOException {
            long remaining = size;
            byte[] buffer = new byte[8192];
            while (remaining > 0) {
                long skipped = input.skip(remaining);
                if (skipped > 0) {
                    remaining -= skipped;
                } else {
                    int count = input.read(buffer, 0, (int) Math.min(buffer.length, remaining));
                    if (count < 0) throw new IOException("Truncated padding in Core archive.");
                    remaining -= count;
                }
            }
        }
    }

    private static final class ElfDependencies {
        private static final long PT_LOAD = 1;
        private static final long PT_DYNAMIC = 2;
        private static final long DT_NULL = 0;
        private static final long DT_NEEDED = 1;
        private static final long DT_STRTAB = 5;

        static Set<String> read(File file) throws IOException {
            try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
                byte[] ident = new byte[16];
                input.readFully(ident);
                if (ident[0] != 0x7f || ident[1] != 'E' || ident[2] != 'L' || ident[3] != 'F'
                        || ident[4] != 2 || ident[5] != 1) throw new IOException("Invalid ELF64 header in " + file.getName());
                input.seek(32);
                long phoff = readLongLE(input);
                input.seek(54);
                int phentsize = readShortLE(input);
                int phnum = readShortLE(input);
                if (phentsize < 56 || phnum > 4096) throw new IOException("Invalid ELF program-header table.");
                List<long[]> loadSegments = new ArrayList<>();
                long dynamicOffset = -1, dynamicSize = -1;
                for (int i = 0; i < phnum; i++) {
                    input.seek(phoff + (long) i * phentsize);
                    long type = readIntLE(input);
                    input.skipBytes(4);
                    long offset = readLongLE(input);
                    long vaddr = readLongLE(input);
                    input.skipBytes(8);
                    long filesz = readLongLE(input);
                    input.skipBytes(8);
                    if (type == PT_LOAD) {
                        if (offset < 0 || vaddr < 0 || filesz < 0
                                || offset > input.length() || filesz > input.length() - offset) {
                            throw new IOException("ELF PT_LOAD segment exceeds the native file.");
                        }
                        loadSegments.add(new long[]{offset, vaddr, filesz});
                    } else if (type == PT_DYNAMIC) {
                        dynamicOffset = offset; dynamicSize = filesz;
                    }
                }
                if (dynamicOffset < 0 || dynamicSize <= 0 || dynamicSize > 4 * 1024 * 1024) return Collections.emptySet();
                long strtabVaddr = -1;
                List<Long> neededOffsets = new ArrayList<>();
                input.seek(dynamicOffset);
                long entries = dynamicSize / 16;
                for (long i = 0; i < entries; i++) {
                    long tag = readLongLE(input);
                    long value = readLongLE(input);
                    if (tag == DT_NULL) break;
                    if (tag == DT_STRTAB) strtabVaddr = value;
                    else if (tag == DT_NEEDED) neededOffsets.add(value);
                }
                if (neededOffsets.isEmpty()) return Collections.emptySet();
                long strtabOffset = -1;
                for (long[] segment : loadSegments) {
                    long fileOffset = segment[0];
                    long virtualAddress = segment[1];
                    long fileSize = segment[2];
                    if (strtabVaddr >= virtualAddress && strtabVaddr - virtualAddress < fileSize) {
                        strtabOffset = fileOffset + (strtabVaddr - virtualAddress);
                        break;
                    }
                }
                if (strtabOffset < 0 || strtabOffset >= input.length()) {
                    throw new IOException("ELF string table is outside all file-backed PT_LOAD segments.");
                }
                Set<String> result = new HashSet<>();
                for (Long offset : neededOffsets) {
                    if (offset < 0 || offset > 1024 * 1024) throw new IOException("Invalid DT_NEEDED string offset.");
                    input.seek(strtabOffset + offset);
                    StringBuilder name = new StringBuilder();
                    for (int i = 0; i < 256; i++) {
                        int c = input.read();
                        if (c < 0) throw new IOException("Truncated ELF string table.");
                        if (c == 0) break;
                        name.append((char) c);
                    }
                    if (name.length() == 0 || name.indexOf("/") >= 0) throw new IOException("Invalid ELF DT_NEEDED entry.");
                    result.add(name.toString());
                }
                return result;
            }
        }

        private static int readShortLE(RandomAccessFile input) throws IOException {
            return input.readUnsignedByte() | (input.readUnsignedByte() << 8);
        }
        private static long readIntLE(RandomAccessFile input) throws IOException {
            return (input.readUnsignedByte()) | ((long) input.readUnsignedByte() << 8)
                    | ((long) input.readUnsignedByte() << 16) | ((long) input.readUnsignedByte() << 24);
        }
        private static long readLongLE(RandomAccessFile input) throws IOException {
            long value = 0;
            for (int i = 0; i < 8; i++) value |= (long) input.readUnsignedByte() << (8 * i);
            return value;
        }
    }
}
