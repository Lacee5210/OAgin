package com.oagin.q2repro;

import android.content.Context;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** Fail-closed loader for the standalone Q2REPRO Enhanced Engine Core. */
public final class Q2ReproCoreLoader {
    public static final String ENGINE_ID = "q2repro";
    private static final String SOURCE_COMMIT = "d9b759715e798cdba37200998607152480231850";
    private static final String RERELEASE_GAME_COMMIT = "e4e233a5f38bd0a7c2c143916723386051241091";
    private static final String Q2PROTO_COMMIT = "17cdce41baa1032dee9e79cfe2f110a90f7b13e8";
    private static final String SDL_VERSION = "3.4.14";
    private static final String SDL_SHA256 = "30d4aa2b3037718142b32dffd4e72f917ebb6cc5227150e7bb9c45efb2153aeb";
    private static final String NDK_VERSION = "28.2.13676358";

    private static final Set<String> REQUIRED_LIBRARIES = new LinkedHashSet<>(Arrays.asList(
            "libOQ2SDL3.so", "libOQ2Cxx.so", "libq2repro.so", "libOQ2Game.so"));
    private static final String[] LOAD_ORDER = {
            "libOQ2Cxx.so", "libOQ2SDL3.so", "libOQ2Game.so", "libq2repro.so"
    };
    private static LoadedCore loadedCore;

    private Q2ReproCoreLoader() { }

    public static synchronized LoadedCore load(Context context) throws IOException {
        if (context == null) throw new IOException("Q2REPRO application context is missing.");
        if (Build.VERSION.SDK_INT < 29) throw new IOException("Q2REPRO requires Android API 29 or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) throw new IOException("Q2REPRO requires an arm64-v8a device.");

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File coreRoot = resolveInside(filesRoot, "oagin/engine-cores/" + ENGINE_ID);
        JSONObject active = readJson(resolveInside(coreRoot, "active-core.json"), 64 * 1024);
        String version = active.optString("version", "");
        long buildNumber = active.optLong("buildNumber", -1L);
        if (!ENGINE_ID.equals(active.optString("engineId", ""))
                || !version.matches("[0-9]{1,20}")
                || buildNumber <= 0L
                || !version.equals(Long.toString(buildNumber))) {
            throw new IOException("Q2REPRO active Core pointer is invalid.");
        }
        if (loadedCore != null) {
            if (!loadedCore.version.equals(version)) {
                throw new IOException("A newer Q2REPRO Core is installed. Restart OAgin to activate it.");
            }
            return loadedCore;
        }

        File versionRoot = resolveInside(coreRoot, version);
        JSONObject installed = readJson(resolveInside(versionRoot, "installed-core.json"), 1024 * 1024);
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || buildNumber != installed.optLong("buildNumber", -1L)
                || !"arm64-v8a".equals(installed.optString("abi", ""))
                || !installed.optBoolean("native16kAligned", false)
                || !installed.optString("archiveSha256", "").matches("(?i)[0-9a-f]{64}")
                || !("oagin-engine-q2repro-" + buildNumber).equals(installed.optString("releaseTag", ""))) {
            throw new IOException("Installed Q2REPRO Core metadata does not match the active build.");
        }

        File payload = resolveInside(versionRoot, "payload");
        if (!payload.isDirectory()) throw new IOException("Q2REPRO Core payload directory is missing.");
        File manifestFile = resolveInside(payload, installed.optString("runtimeManifest", ""));
        JSONObject manifest = readJson(manifestFile, 2 * 1024 * 1024);
        validateManifest(manifest);

        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        JSONArray libraryEntries = installed.optJSONArray("libraries");
        if (manifestHashes == null || libraryEntries == null || libraryEntries.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("Q2REPRO Core native-library inventory is incomplete.");
        }

        Map<String, File> libraries = new LinkedHashMap<>();
        String nativeDirectory = null;
        for (int i = 0; i < libraryEntries.length(); i++) {
            JSONObject item = libraryEntries.optJSONObject(i);
            if (item == null) throw new IOException("Q2REPRO installed library metadata is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            if (!REQUIRED_LIBRARIES.contains(name) || libraries.containsKey(name)
                    || !expectedHash.matches("[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("Q2REPRO Core library entry is invalid: " + name);
            }
            File library = resolveInside(payload, relative);
            if (!library.isFile() || Files.isSymbolicLink(library.toPath()) || library.length() <= 0L) {
                throw new IOException("Q2REPRO Core library is missing or unsafe: " + name);
            }
            verifyArm64And16k(library);
            if (!expectedHash.equals(sha256(library))) {
                throw new IOException("Q2REPRO Core SHA-256 mismatch: " + name);
            }
            String parent = library.getParentFile().getCanonicalPath();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("Q2REPRO Core libraries must share one native directory.");
            }
            libraries.put(name, library);
        }

        if (!libraries.keySet().equals(REQUIRED_LIBRARIES)) {
            throw new IOException("Q2REPRO Core does not contain the exact required native-library set.");
        }
        if (!"libOQ2Cxx.so".equals(libraryEntries.optJSONObject(0).optString("name", ""))) {
            throw new IOException("Q2REPRO private C++ runtime must be first in the Core load inventory.");
        }

        try {
            for (String name : LOAD_ORDER) {
                System.load(libraries.get(name).getAbsolutePath());
            }
        } catch (UnsatisfiedLinkError error) {
            throw new IOException("Android could not load Q2REPRO Core native library: "
                    + safeMessage(error.getMessage()), error);
        }

        loadedCore = new LoadedCore(version, libraries.get("libq2repro.so"),
                libraries.get("libOQ2Game.so"), new File(nativeDirectory));
        return loadedCore;
    }

    private static void validateManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !ENGINE_ID.equals(manifest.optString("engineId", ""))
                || !SOURCE_COMMIT.equals(manifest.optString("sourceCommit", ""))
                || !RERELEASE_GAME_COMMIT.equals(manifest.optString("rereleaseGameCommit", ""))
                || !Q2PROTO_COMMIT.equals(manifest.optString("q2protoCommit", ""))
                || !SDL_VERSION.equals(manifest.optString("sdlVersion", ""))
                || !SDL_SHA256.equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
            throw new IOException("Q2REPRO Core pinned source provenance is unsupported.");
        }
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !NDK_VERSION.equals(manifest.optString("nativeBuildNdkVersion", ""))
                || manifest.optInt("androidApi", -1) != 29
                || !"GLES3".equals(manifest.optString("renderer", ""))
                || !manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !manifest.optBoolean("nativeSonameInventoryVerified", false)
                || !manifest.optBoolean("nativeLibrariesPackagedVerified", false)
                || manifest.optBoolean("commercialGameDataBundled", true)
                || manifest.optBoolean("externalModsEnabled", true)) {
            throw new IOException("Q2REPRO Core build provenance is incomplete or unsafe.");
        }
        if (!"libOQ2SDL3.so".equals(manifest.optString("sdlSoname", ""))
                || !"com.oagin.q2repro.sdl".equals(manifest.optString("sdlJavaPackage", ""))
                || !"com_oagin_q2repro_sdl".equals(manifest.optString("sdlNativeJniPrefix", ""))
                || !manifest.optBoolean("sdlJniNamespaceRelocated", false)
                || !manifest.optBoolean("androidGles3RendererConfigured", false)) {
            throw new IOException("Q2REPRO SDL/JNI or GLES3 runtime integration is not attested.");
        }
        JSONArray expected = manifest.optJSONArray("nativeLibrariesExpected");
        JSONArray packaged = manifest.optJSONArray("nativeLibrariesPackaged");
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (!sameInventory(expected) || !sameInventory(packaged)
                || hashes == null || hashes.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("Q2REPRO manifest has an unexpected native-library inventory.");
        }
        for (String name : REQUIRED_LIBRARIES) {
            if (!hashes.optString(name, "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Q2REPRO manifest has an invalid SHA-256 for " + name);
            }
        }
        JSONArray requiredData = manifest.optJSONArray("requiredGameFiles");
        if (requiredData == null || requiredData.length() != 1
                || !"rerelease/baseq2/pak0.pak".equals(requiredData.optString(0, ""))) {
            throw new IOException("Q2REPRO Core must declare only the Enhanced baseq2/pak0.pak game-data file.");
        }
    }

    private static boolean sameInventory(JSONArray values) {
        if (values == null || values.length() != REQUIRED_LIBRARIES.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < values.length(); i++) if (!actual.add(values.optString(i, ""))) return false;
        return actual.equals(REQUIRED_LIBRARIES);
    }

    private static JSONObject readJson(File file, int maximumBytes) throws IOException {
        if (!file.isFile() || Files.isSymbolicLink(file.toPath()) || file.length() <= 0L
                || file.length() > maximumBytes) {
            throw new IOException("Q2REPRO Core metadata is missing, unsafe or too large.");
        }
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count <= 0) continue;
                if (output.size() > maximumBytes - count) {
                    throw new IOException("Q2REPRO Core metadata exceeds its size limit.");
                }
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        } catch (JSONException error) {
            throw new IOException("Q2REPRO Core metadata is not valid JSON.", error);
        }
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("Q2REPRO Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Q2REPRO Core contains a path traversal component.");
            }
        }
        File base = root.getCanonicalFile();
        File resolved = new File(base, relative).getCanonicalFile();
        if (!resolved.getPath().startsWith(base.getPath() + File.separator)) {
            throw new IOException("Q2REPRO Core path escapes its app-private installation directory.");
        }
        return resolved;
    }

    private static void verifyArm64And16k(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] ident = new byte[16];
            if (input.length() < 64L) throw new IOException("Truncated ELF header: " + file.getName());
            input.readFully(ident);
            if (ident[0] != 0x7f || ident[1] != 'E' || ident[2] != 'L' || ident[3] != 'F'
                    || ident[4] != 2 || ident[5] != 1) {
                throw new IOException("Core library is not ELF64 little-endian: " + file.getName());
            }
            input.seek(18L);
            int machine = readShortLE(input);
            if (machine != 183) throw new IOException("Core library is not AArch64: " + file.getName());
            input.seek(32L);
            long phoff = readLongLE(input);
            input.seek(54L);
            int phentsize = readShortLE(input);
            int phnum = readShortLE(input);
            if (phentsize < 56 || phnum <= 0 || phnum > 4096 || phoff < 64L
                    || phoff > input.length() || (long) phnum * phentsize > input.length() - phoff) {
                throw new IOException("Core library has an invalid ELF program-header table.");
            }
            int loads = 0;
            for (int i = 0; i < phnum; i++) {
                input.seek(phoff + (long) i * phentsize);
                if (readIntLE(input) != 1L) continue;
                input.skipBytes(4);
                long offset = readLongLE(input);
                long virtualAddress = readLongLE(input);
                input.skipBytes(8);
                long fileSize = readLongLE(input);
                input.skipBytes(8);
                long alignment = readLongLE(input);
                if (offset < 0L || virtualAddress < 0L || fileSize < 0L
                        || offset > input.length() || fileSize > input.length() - offset) {
                    throw new IOException("Core PT_LOAD segment exceeds the file.");
                }
                if (alignment < 0x4000L || alignment % 0x4000L != 0L
                        || (alignment & (alignment - 1L)) != 0L
                        || offset % 0x4000L != virtualAddress % 0x4000L) {
                    throw new IOException("Core library does not meet 16 KB alignment: " + file.getName());
                }
                loads++;
            }
            if (loads == 0) throw new IOException("Core library has no PT_LOAD segment: " + file.getName());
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
        long value = 0L;
        for (int i = 0; i < 8; i++) value |= (long) input.readUnsignedByte() << (8 * i);
        return value;
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (FileInputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (Exception error) {
            throw new IOException("Could not verify a Q2REPRO Core library.", error);
        }
    }

    private static String safeMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown linker error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    public static final class LoadedCore {
        public final String version;
        public final File clientLibrary;
        public final File gameLibrary;
        public final File nativeLibraryDirectory;

        private LoadedCore(String version, File clientLibrary, File gameLibrary, File nativeLibraryDirectory) {
            this.version = version;
            this.clientLibrary = clientLibrary;
            this.gameLibrary = gameLibrary;
            this.nativeLibraryDirectory = nativeLibraryDirectory;
        }
    }
}
