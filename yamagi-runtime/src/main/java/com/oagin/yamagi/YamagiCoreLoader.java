package com.oagin.yamagi;

import android.content.Context;
import android.os.Build;

import org.json.JSONArray;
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

/**
 * Loads the separately installed Yamagi Engine Core in the isolated :yamagi process.
 *
 * The application Core Store installs and verifies the archive in app-private storage.
 * This module-side loader repeats the critical identity, path, ELF and checksum checks
 * before mapping the native libraries into the SDL process.
 */
public final class YamagiCoreLoader {
    public static final String ENGINE_ID = "yamagi";

    private static final String UPSTREAM_VERSION = "8.70";
    private static final String SOURCE_SHA256 =
            "f1d7168b82f95f2f33c6ae935dad0b476bf9b9f54eb63947a5dbdd5e1b1732a5";
    private static final String SDL_VERSION = "2.32.10";
    private static final String SDL_SHA256 =
            "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165";
    private static final String NDK_VERSION = "28.2.13676358";

    private static final Set<String> REQUIRED_LIBRARIES = new LinkedHashSet<>(Arrays.asList(
            "libYQ2S.so",
            "libyquake2.so",
            "libref_gles3.so",
            "libgame.so"
    ));

    private static LoadedCore loadedCore;

    private YamagiCoreLoader() { }

    public static synchronized LoadedCore load(Context context) throws IOException {
        if (context == null) throw new IOException("Yamagi application context is missing.");
        if (Build.VERSION.SDK_INT < 29) throw new IOException("Yamagi requires Android API 29 or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) {
            if ("arm64-v8a".equals(abi)) arm64 = true;
        }
        if (!arm64) throw new IOException("Yamagi requires an arm64-v8a device.");

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File coreRoot = child(filesRoot, "oagin/engine-cores/" + ENGINE_ID);
        JSONObject active = readJson(child(coreRoot, "active-core.json"), 64 * 1024);
        String version = active.optString("version", "");
        long activeBuild = active.optLong("buildNumber", -1L);
        if (!ENGINE_ID.equals(active.optString("engineId", ""))
                || !version.matches("[0-9]{1,20}")
                || activeBuild <= 0L
                || !version.equals(Long.toString(activeBuild))) {
            throw new IOException("Yamagi active Core pointer is invalid.");
        }

        if (loadedCore != null) {
            if (!loadedCore.version.equals(version)) {
                throw new IOException("A newer Yamagi Core is installed. Restart OAgin to activate it.");
            }
            return loadedCore;
        }

        File versionRoot = child(coreRoot, version);
        JSONObject installed = readJson(child(versionRoot, "installed-core.json"), 1024 * 1024);
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || activeBuild != installed.optLong("buildNumber", -1L)
                || !"arm64-v8a".equals(installed.optString("abi", ""))
                || !installed.optBoolean("native16kAligned", false)
                || !installed.optString("archiveSha256", "").matches("(?i)[0-9a-f]{64}")
                || !("oagin-engine-yamagi-" + activeBuild).equals(installed.optString("releaseTag", ""))) {
            throw new IOException("Installed Yamagi Core metadata does not match the active build.");
        }

        File payload = child(versionRoot, "payload");
        if (!payload.isDirectory()) throw new IOException("Yamagi Core payload directory is missing.");
        File manifestFile = resolveInside(payload, installed.optString("runtimeManifest", ""));
        JSONObject manifest = readJson(manifestFile, 2 * 1024 * 1024);
        validateManifest(manifest);

        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        JSONArray libraryEntries = installed.optJSONArray("libraries");
        if (manifestHashes == null || libraryEntries == null
                || libraryEntries.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("Yamagi Core native-library inventory is incomplete.");
        }

        Map<String, File> libraries = new LinkedHashMap<>();
        String nativeDirectory = null;
        for (int i = 0; i < libraryEntries.length(); i++) {
            JSONObject item = libraryEntries.optJSONObject(i);
            if (item == null) throw new IOException("Yamagi installed library metadata is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            if (!REQUIRED_LIBRARIES.contains(name) || libraries.containsKey(name)
                    || !expectedHash.matches("[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("Yamagi Core library entry is invalid: " + name);
            }

            File library = resolveInside(payload, relative);
            if (!library.isFile() || Files.isSymbolicLink(library.toPath()) || library.length() <= 0L) {
                throw new IOException("Yamagi Core library is missing or unsafe: " + name);
            }
            verifyArm64And16k(library);
            String actualHash = sha256(library);
            if (!expectedHash.equals(actualHash)) {
                throw new IOException("Yamagi Core SHA-256 mismatch: " + name);
            }
            String parent = library.getParentFile().getCanonicalPath();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("Yamagi Core libraries must share one native directory.");
            }
            libraries.put(name, library);
        }

        if (!libraries.keySet().equals(REQUIRED_LIBRARIES)) {
            throw new IOException("Yamagi Core does not contain the exact required native-library set.");
        }
        if (!"libYQ2S.so".equals(libraryEntries.optJSONObject(0).optString("name", ""))) {
            throw new IOException("Yamagi SDL2 library must be loaded before the engine modules.");
        }

        // EngineCoreInstaller stores a dependency-sorted order. Keep it: SDL2 must
        // be mapped before the engine and renderer that depend on its JNI symbols.
        try {
            for (int i = 0; i < libraryEntries.length(); i++) {
                String name = libraryEntries.getJSONObject(i).getString("name");
                System.load(libraries.get(name).getAbsolutePath());
            }
        } catch (UnsatisfiedLinkError error) {
            throw new IOException("Android could not load Yamagi Core native library: "
                    + safeMessage(error.getMessage()), error);
        } catch (org.json.JSONException error) {
            throw new IOException("Yamagi Core load order metadata is malformed.", error);
        }

        File engine = libraries.get("libyquake2.so");
        if (engine == null || nativeDirectory == null) {
            throw new IOException("Yamagi Core engine entry point is missing.");
        }
        loadedCore = new LoadedCore(version, engine, new File(nativeDirectory));
        return loadedCore;
    }

    private static void validateManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !ENGINE_ID.equals(manifest.optString("engineId", ""))
                || !UPSTREAM_VERSION.equals(manifest.optString("upstreamVersion", ""))
                || !SOURCE_SHA256.equalsIgnoreCase(manifest.optString("sourceArchiveSha256", ""))
                || !SDL_VERSION.equals(manifest.optString("sdlVersion", ""))
                || !SDL_SHA256.equalsIgnoreCase(manifest.optString("sdlSourceArchiveSha256", ""))) {
            throw new IOException("Yamagi Core pinned source provenance is unsupported.");
        }
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !NDK_VERSION.equals(manifest.optString("nativeBuildNdkVersion", ""))
                || !"GLES3".equals(manifest.optString("renderer", ""))
                || !manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !manifest.optBoolean("nativeSonameInventoryVerified", false)
                || !manifest.optBoolean("nativeLibrariesPackagedVerified", false)
                || !manifest.optBoolean("androidApi29BuildVerified", false)
                || manifest.optBoolean("commercialGameDataBundled", true)
                || manifest.optBoolean("externalModsEnabled", true)) {
            throw new IOException("Yamagi Core native build provenance is incomplete or unsafe.");
        }
        if (!"libYQ2S.so".equals(manifest.optString("sdlSoname", ""))
                || !"YQ2S".equals(manifest.optString("sdlLoadLibraryName", ""))
                || !"com.oagin.yamagi.sdl".equals(manifest.optString("sdlJavaPackage", ""))
                || !manifest.optBoolean("sdlJavaJniNamespaceRelocated", false)
                || !manifest.optBoolean("sourceCmakePatched", false)
                || !manifest.optBoolean("androidGles3RendererConfigured", false)) {
            throw new IOException("Yamagi Core SDL/JNI or renderer integration is not attested.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                || !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"))) {
            throw new IOException("Yamagi Core manifest has an unexpected native-library inventory.");
        }
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("Yamagi Core manifest has an incomplete SHA-256 inventory.");
        }
        for (String name : REQUIRED_LIBRARIES) {
            if (!hashes.optString(name, "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Yamagi Core manifest has an invalid SHA-256 for " + name);
            }
        }
    }

    private static boolean sameInventory(JSONArray values) {
        if (values == null || values.length() != REQUIRED_LIBRARIES.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < values.length(); i++) {
            if (!actual.add(values.optString(i, ""))) return false;
        }
        return actual.equals(REQUIRED_LIBRARIES);
    }

    private static File child(File root, String relative) throws IOException {
        return resolveInside(root, relative);
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("Yamagi Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("Yamagi Core contains a path traversal component.");
            }
        }
        File canonicalRoot = root.getCanonicalFile();
        File resolved = new File(canonicalRoot, relative).getCanonicalFile();
        if (!resolved.getPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("Yamagi Core path escapes its app-private installation directory.");
        }
        return resolved;
    }

    private static JSONObject readJson(File file, int maximumBytes) throws IOException {
        if (!file.isFile() || Files.isSymbolicLink(file.toPath())
                || file.length() <= 0L || file.length() > maximumBytes) {
            throw new IOException("Yamagi Core metadata is missing, unsafe or too large.");
        }
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count <= 0) continue;
                if (output.size() > maximumBytes - count) {
                    throw new IOException("Yamagi Core metadata exceeds its size limit.");
                }
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        } catch (org.json.JSONException error) {
            throw new IOException("Yamagi Core metadata is not valid JSON.", error);
        }
    }

    private static void verifyArm64And16k(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] ident = new byte[16];
            if (input.length() < 64) throw new IOException("Truncated ELF header: " + file.getName());
            input.readFully(ident);
            if (ident[0] != 0x7f || ident[1] != 'E' || ident[2] != 'L' || ident[3] != 'F'
                    || ident[4] != 2 || ident[5] != 1) {
                throw new IOException("Native Core library is not ELF64 little-endian: " + file.getName());
            }
            input.seek(18);
            int machine = readShortLE(input);
            if (machine != 183) throw new IOException("Native Core library is not AArch64: " + file.getName());

            input.seek(32);
            long phoff = readLongLE(input);
            input.seek(54);
            int phentsize = readShortLE(input);
            int phnum = readShortLE(input);
            if (phentsize < 56 || phnum <= 0 || phnum > 4096
                    || phoff < 64 || phoff > input.length()
                    || (long) phnum * phentsize > input.length() - phoff) {
                throw new IOException("Native Core library has an invalid ELF program-header table.");
            }

            int loadSegments = 0;
            for (int i = 0; i < phnum; i++) {
                input.seek(phoff + (long) i * phentsize);
                long type = readIntLE(input);
                if (type != 1) continue;
                input.skipBytes(4);
                long offset = readLongLE(input);
                long virtualAddress = readLongLE(input);
                input.skipBytes(8);
                long fileSize = readLongLE(input);
                input.skipBytes(8);
                long alignment = readLongLE(input);
                if (offset < 0 || virtualAddress < 0 || fileSize < 0
                        || offset > input.length() || fileSize > input.length() - offset) {
                    throw new IOException("Native Core PT_LOAD segment exceeds the file.");
                }
                if (alignment < 0x4000L || alignment % 0x4000L != 0
                        || (alignment & (alignment - 1L)) != 0
                        || offset % 0x4000L != virtualAddress % 0x4000L) {
                    throw new IOException("Native Core library does not meet 16 KB alignment: " + file.getName());
                }
                loadSegments++;
            }
            if (loadSegments == 0) throw new IOException("Native Core library has no PT_LOAD segment: " + file.getName());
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
                while ((count = input.read(buffer)) != -1) {
                    if (count > 0) digest.update(buffer, 0, count);
                }
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) {
                output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            }
            return output.toString();
        } catch (IOException error) {
            throw error;
        } catch (Exception error) {
            throw new IOException("Could not verify a Yamagi Core library.", error);
        }
    }

    private static String safeMessage(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown linker error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }

    public static final class LoadedCore {
        public final String version;
        public final File engineLibrary;
        public final File nativeLibraryDirectory;

        private LoadedCore(String version, File engineLibrary, File nativeLibraryDirectory) {
            this.version = version;
            this.engineLibrary = engineLibrary;
            this.nativeLibraryDirectory = nativeLibraryDirectory;
        }
    }
}
