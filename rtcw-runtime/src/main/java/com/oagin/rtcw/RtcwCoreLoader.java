package com.oagin.rtcw;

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
 * Verifies and loads the separately installed RTCW Engine Core in the isolated :rtcw process.
 * No RTCW native library is loaded from the base APK.
 */
public final class RtcwCoreLoader {
    public static final String ENGINE_ID = "rtcw";
    private static final String RTCW_COMMIT = "a96888bbd3c1ac42e7300d2526c4f71194371ed2";
    private static final String IORTCW_COMMIT = "438e7d413b5f7277187c35b032eb0ef9093ae778";
    private static final String SDL_COMMIT = "0aef2c3612294b8ed4fb9626b8426f4c9c835c6d";
    private static final String GL4ES_COMMIT = "a025615bc79ac43ec911dced8fe5b8eb45a0b72d";
    private static final String NDK_VERSION = "28.2.13676358";

    private static final Set<String> REQUIRED_LIBRARIES = new LinkedHashSet<>(Arrays.asList(
            "libRTCWSL.so", "libRTCWGL.so", "libRTCWCG.so", "libRTCWQG.so",
            "libRTCWUI.so", "libRTCWMain.so", "libc++_shared.so"));

    private static LoadedCore loadedCore;

    private RtcwCoreLoader() { }

    public static synchronized LoadedCore load(Context context) throws IOException {
        if (context == null) throw new IOException("RTCW application context is missing.");
        if (Build.VERSION.SDK_INT < 29) throw new IOException("RTCW requires Android API 29 or newer.");
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) throw new IOException("RTCW requires an arm64-v8a device.");

        File filesRoot = context.getFilesDir().getCanonicalFile();
        File coreRoot = resolveInside(filesRoot, "oagin/engine-cores/" + ENGINE_ID);
        JSONObject active = readJson(resolveInside(coreRoot, "active-core.json"), 64 * 1024);
        String version = active.optString("version", "");
        long buildNumber = active.optLong("buildNumber", -1L);
        if (!ENGINE_ID.equals(active.optString("engineId", ""))
                || !version.matches("[0-9]{1,20}")
                || buildNumber <= 0L
                || !version.equals(Long.toString(buildNumber))) {
            throw new IOException("RTCW active Core pointer is invalid.");
        }

        if (loadedCore != null) {
            if (!loadedCore.version.equals(version)) {
                throw new IOException("A newer RTCW Core is installed. Restart OAgin to activate it.");
            }
            return loadedCore;
        }

        File versionRoot = resolveInside(coreRoot, version);
        JSONObject installed = readJson(resolveInside(versionRoot, "installed-core.json"), 1024 * 1024);
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || buildNumber != installed.optLong("buildNumber", -1L)
                || !version.equals(Long.toString(installed.optLong("buildNumber", -2L)))
                || !("oagin-engine-rtcw-" + buildNumber).equals(installed.optString("releaseTag", ""))
                || !"arm64-v8a".equals(installed.optString("abi", ""))
                || !installed.optBoolean("native16kAligned", false)
                || !installed.optString("archiveSha256", "").matches("(?i)[0-9a-f]{64}")) {
            throw new IOException("Installed RTCW Core metadata does not match the active build.");
        }

        File payload = resolveInside(versionRoot, "payload");
        JSONObject manifest = readJson(resolveInside(payload, installed.optString("runtimeManifest", "")), 2 * 1024 * 1024);
        validateManifest(manifest);

        JSONArray entries = installed.optJSONArray("libraries");
        JSONObject manifestHashes = manifest.optJSONObject("nativeLibrarySha256");
        if (entries == null || entries.length() != REQUIRED_LIBRARIES.size() || manifestHashes == null) {
            throw new IOException("RTCW Core native-library inventory is incomplete.");
        }

        Map<String, File> libraries = new LinkedHashMap<>();
        String nativeDirectory = null;
        for (int i = 0; i < entries.length(); i++) {
            JSONObject item = entries.optJSONObject(i);
            if (item == null) throw new IOException("RTCW Core library metadata is malformed.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String expectedHash = item.optString("sha256", "").toLowerCase(Locale.ROOT);
            if (!REQUIRED_LIBRARIES.contains(name) || libraries.containsKey(name)
                    || !expectedHash.matches("[0-9a-f]{64}")
                    || !expectedHash.equalsIgnoreCase(manifestHashes.optString(name, ""))) {
                throw new IOException("RTCW Core library entry is invalid: " + name);
            }

            File library = resolveInside(payload, relative);
            if (!library.isFile() || Files.isSymbolicLink(library.toPath()) || library.length() <= 0L) {
                throw new IOException("RTCW Core library is missing or unsafe: " + name);
            }
            verifyArm64And16k(library);
            if (!expectedHash.equals(sha256(library))) {
                throw new IOException("RTCW Core SHA-256 mismatch: " + name);
            }

            String parent = library.getParentFile().getCanonicalPath();
            if (nativeDirectory == null) nativeDirectory = parent;
            else if (!nativeDirectory.equals(parent)) {
                throw new IOException("RTCW Core libraries must share one native directory.");
            }
            libraries.put(name, library);
        }

        if (!libraries.keySet().equals(REQUIRED_LIBRARIES)) {
            throw new IOException("RTCW Core does not contain the exact required native-library set.");
        }
        int sdlIndex = indexOf(entries, "libRTCWSL.so");
        int glIndex = indexOf(entries, "libRTCWGL.so");
        int mainIndex = indexOf(entries, "libRTCWMain.so");
        if (sdlIndex < 0 || glIndex < 0 || mainIndex < 0
                || sdlIndex > mainIndex || glIndex > mainIndex) {
            throw new IOException("RTCW Core dependency order must load SDL2 and GL4ES before the engine entrypoint.");
        }

        try {
            // Installer metadata is already dependency-sorted. Preserve that order:
            // SDL2, GL4ES and libc++ must be mapped before the engine and game modules.
            for (int i = 0; i < entries.length(); i++) {
                String name = entries.getJSONObject(i).getString("name");
                System.load(libraries.get(name).getAbsolutePath());
            }
        } catch (UnsatisfiedLinkError error) {
            throw new IOException("Android could not load RTCW Core library: " + safeMessage(error.getMessage()), error);
        } catch (org.json.JSONException error) {
            throw new IOException("RTCW Core load-order metadata is malformed.", error);
        }

        File main = libraries.get("libRTCWMain.so");
        if (main == null || nativeDirectory == null) throw new IOException("RTCW engine entrypoint is missing.");
        loadedCore = new LoadedCore(version, main, new File(nativeDirectory));
        return loadedCore;
    }

    private static int indexOf(JSONArray entries, String name) {
        for (int i = 0; i < entries.length(); i++) {
            JSONObject item = entries.optJSONObject(i);
            if (item != null && name.equals(item.optString("name", ""))) return i;
        }
        return -1;
    }

    private static void validateManifest(JSONObject manifest) throws IOException {
        if (manifest.optInt("schemaVersion", -1) != 1
                || !ENGINE_ID.equals(manifest.optString("engineId", ""))
                || !RTCW_COMMIT.equals(manifest.optString("upstreamCommit", ""))
                || !IORTCW_COMMIT.equals(manifest.optString("iortcwCommit", ""))
                || !SDL_COMMIT.equals(manifest.optString("sdlCommit", ""))
                || !GL4ES_COMMIT.equals(manifest.optString("gl4esCommit", ""))
                || !("3drtcw:" + RTCW_COMMIT).equals(manifest.optString("sourceRevision", ""))) {
            throw new IOException("RTCW Core source provenance does not match the reviewed pinned commits.");
        }
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || !NDK_VERSION.equals(manifest.optString("nativeBuildNdkVersion", ""))
                || !manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !manifest.optBoolean("nativeLibrariesPackagedVerified", false)
                || !manifest.optBoolean("nativeCorePackage", false)
                || !"POSIX-USTAR".equals(manifest.optString("nativeCorePackageFormat", ""))
                || manifest.optBoolean("nativeCorePackageIncludesGameData", true)
                || !manifest.optBoolean("androidApi29BuildVerified", false)
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("RTCW Core ARM64/NDK/16 KB build provenance is incomplete or unsafe.");
        }
        if (!"libRTCWSL.so".equals(manifest.optString("sdlSoname", ""))
                || !"RTCWSL".equals(manifest.optString("sdlLoadLibraryName", ""))
                || !"com.oagin.rtcw.sdl".equals(manifest.optString("sdlJavaPackage", ""))
                || !manifest.optBoolean("androidActivityImported", false)
                || !manifest.optBoolean("androidSdlHostVerified", false)
                || !"com.oagin.rtcw.sdl".equals(manifest.optString("androidSdlJavaPackageVerified", ""))) {
            throw new IOException("RTCW Core SDL2/JNI namespace or Android host integration is not attested.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"))
                || !sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"))) {
            throw new IOException("RTCW Core manifest has an unexpected native-library inventory.");
        }
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        if (hashes == null || hashes.length() != REQUIRED_LIBRARIES.size()) {
            throw new IOException("RTCW Core manifest has an incomplete SHA-256 inventory.");
        }
        for (String name : REQUIRED_LIBRARIES) {
            if (!hashes.optString(name, "").matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("RTCW Core manifest has an invalid SHA-256 for " + name);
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

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("RTCW Core contains an unsafe relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("RTCW Core contains a path traversal component.");
            }
        }
        File canonicalRoot = root.getCanonicalFile();
        File result = new File(canonicalRoot, relative).getCanonicalFile();
        if (!result.getPath().startsWith(canonicalRoot.getPath() + File.separator)) {
            throw new IOException("RTCW Core path escapes its app-private installation directory.");
        }
        return result;
    }

    private static JSONObject readJson(File file, int maximumBytes) throws IOException {
        if (!file.isFile() || Files.isSymbolicLink(file.toPath())
                || file.length() <= 0L || file.length() > maximumBytes) {
            throw new IOException("RTCW Core metadata is missing, unsafe or too large.");
        }
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count <= 0) continue;
                if (output.size() > maximumBytes - count) throw new IOException("RTCW Core metadata exceeds its size limit.");
                output.write(buffer, 0, count);
            }
            return new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        } catch (org.json.JSONException error) {
            throw new IOException("RTCW Core metadata is not valid JSON.", error);
        }
    }

    private static void verifyArm64And16k(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] ident = new byte[16];
            if (input.length() < 64) throw new IOException("Truncated ELF header: " + file.getName());
            input.readFully(ident);
            if (ident[0] != 0x7f || ident[1] != 'E' || ident[2] != 'L' || ident[3] != 'F'
                    || ident[4] != 2 || ident[5] != 1) {
                throw new IOException("RTCW Core library is not ELF64 little-endian: " + file.getName());
            }
            input.seek(18);
            if (readShortLE(input) != 183) throw new IOException("RTCW Core library is not AArch64: " + file.getName());
            input.seek(32);
            long phoff = readLongLE(input);
            input.seek(54);
            int phentsize = readShortLE(input);
            int phnum = readShortLE(input);
            if (phentsize < 56 || phnum <= 0 || phnum > 4096
                    || phoff < 64 || phoff > input.length()
                    || (long) phnum * phentsize > input.length() - phoff) {
                throw new IOException("RTCW Core library has an invalid ELF program-header table.");
            }
            int loads = 0;
            for (int i = 0; i < phnum; i++) {
                input.seek(phoff + (long) i * phentsize);
                if (readIntLE(input) != 1) continue;
                input.skipBytes(4);
                long offset = readLongLE(input);
                long virtualAddress = readLongLE(input);
                input.skipBytes(8);
                long fileSize = readLongLE(input);
                input.skipBytes(8);
                long alignment = readLongLE(input);
                if (offset < 0 || virtualAddress < 0 || fileSize < 0
                        || offset > input.length() || fileSize > input.length() - offset) {
                    throw new IOException("RTCW Core PT_LOAD segment exceeds the file.");
                }
                if (alignment < 0x4000L || alignment % 0x4000L != 0
                        || (alignment & (alignment - 1L)) != 0
                        || offset % 0x4000L != virtualAddress % 0x4000L) {
                    throw new IOException("RTCW Core library does not meet 16 KB alignment: " + file.getName());
                }
                loads++;
            }
            if (loads == 0) throw new IOException("RTCW Core library has no PT_LOAD segment: " + file.getName());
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
        } catch (IOException error) {
            throw error;
        } catch (Exception error) {
            throw new IOException("Could not verify an RTCW Core library.", error);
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