package com.oagin.gzdoom.runtime;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Small bridge used by the relocated GZDoom SDL Activity.
 *
 * The app module owns Core discovery and transactional installation. This class
 * deliberately has no compile-time dependency on the app module: the engine
 * runtime module can load an installed Core from the shared app-private filesDir
 * while running in the dedicated :GzdoomGame process.
 */
public final class OAginEngineCoreBridge {
    private static final String ENGINE_ID = "gzdoom";
    private static final String ACTIVE_FILE = "active-core.json";
    private static final long MAX_METADATA_BYTES = 2L * 1024L * 1024L;
    private static final List<String> REQUIRED_LIBRARIES = java.util.Arrays.asList(
            "libhidapi.so", "libsaffal.so", "libopenal.so", "libzmusic_uz.so",
            "libtouchcontrols.so", "libGZDM.so", "libuzdoom.so", "libc++_shared.so");

    private static boolean loaded;
    private static String mainSharedObject;

    private OAginEngineCoreBridge() { }

    /**
     * Load the active downloaded Core in dependency order.
     *
     * @return false only when no Core has been installed; invalid installed
     *         content or a linker error is a hard failure and must not silently
     *         fall back after any native library has been loaded.
     */
    public static synchronized boolean loadInstalledCoreLibraries(Context context) {
        if (loaded) return true;
        if (context == null) throw new IllegalArgumentException("GZDoom Core context is missing.");
        try {
            InstalledCore core = readActiveCore(context);
            if (core == null) return false;

            // Complete every path, hash and ELF check before mapping the first
            // library. A verification failure therefore cannot leave a partial
            // Core loaded into this process.
            for (Library library : core.libraries) {
                verifyLibrary(core.payloadDirectory, library);
            }

            String mainPath = null;
            for (Library library : core.libraries) {
                try {
                    System.load(library.file.getAbsolutePath());
                } catch (UnsatisfiedLinkError error) {
                    throw new IOException("Android could not load GZDoom Core library "
                            + library.name + ": " + safe(error.getMessage()), error);
                }
                if ("libuzdoom.so".equals(library.name)) {
                    mainPath = library.file.getAbsolutePath();
                }
            }
            if (mainPath == null) throw new IOException("Installed GZDoom Core has no libuzdoom.so entry point.");

            mainSharedObject = mainPath;
            loaded = true;
            android.util.Log.i("OAginCore", "Loaded GZDoom Core build " + core.version
                    + " from app-private storage (" + core.libraries.size() + " libraries).");
            return true;
        } catch (Exception failure) {
            throw new IllegalStateException("Installed GZDoom Core is invalid; refusing partial or unsafe activation: "
                    + safe(failure.getMessage()), failure);
        }
    }

    /** Return the already verified Core entry point after loadInstalledCoreLibraries(). */
    public static synchronized String mainSharedObject(Context context) {
        return loaded ? mainSharedObject : null;
    }

    private static InstalledCore readActiveCore(Context context) throws Exception {
        File root = new File(context.getFilesDir(), "oagin/engine-cores").getCanonicalFile();
        File engineRoot = new File(root, ENGINE_ID).getCanonicalFile();
        if (!engineRoot.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("GZDoom Core directory escapes OAgin private storage.");
        }
        File activeFile = new File(engineRoot, ACTIVE_FILE);
        if (!activeFile.isFile()) return null;

        JSONObject active = new JSONObject(readUtf8(activeFile, 64 * 1024));
        String version = active.optString("version", "");
        if (!version.matches("[0-9]{1,20}") || !ENGINE_ID.equals(active.optString("engineId", ""))) {
            throw new IOException("GZDoom active Core pointer is invalid.");
        }
        File versionDirectory = new File(engineRoot, version).getCanonicalFile();
        if (!versionDirectory.getPath().startsWith(engineRoot.getPath() + File.separator)) {
            throw new IOException("GZDoom Core version directory escapes its private root.");
        }
        File installedFile = new File(versionDirectory, "installed-core.json");
        JSONObject installed = new JSONObject(readUtf8(installedFile, 1024 * 1024));
        if (!ENGINE_ID.equals(installed.optString("engineId", ""))
                || !version.equals(installed.optString("version", ""))
                || !"arm64-v8a".equals(installed.optString("abi", ""))) {
            throw new IOException("Installed GZDoom Core metadata does not match the active pointer.");
        }

        File payload = new File(versionDirectory, "payload").getCanonicalFile();
        if (!payload.isDirectory()) throw new IOException("Installed GZDoom Core payload is missing.");
        String manifestRelative = installed.optString("runtimeManifest", "");
        File manifestFile = resolveInside(payload, manifestRelative);
        JSONObject manifest = new JSONObject(readUtf8(manifestFile, MAX_METADATA_BYTES));
        if (!manifest.optBoolean("nativeBuildCompleted", false)
                || !manifest.optBoolean("native16kAligned", false)
                || !"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            throw new IOException("GZDoom Core provenance manifest is incomplete or unsafe.");
        }

        JSONArray expected = manifest.optJSONArray("nativeLibrariesPackaged");
        JSONArray installedLibraries = installed.optJSONArray("libraries");
        if (expected == null || installedLibraries == null
                || expected.length() != REQUIRED_LIBRARIES.size()
                || installedLibraries.length() != expected.length()) {
            throw new IOException("GZDoom Core native-library inventory is incomplete.");
        }
        Set<String> expectedNames = new HashSet<>();
        for (int i = 0; i < expected.length(); i++) {
            String name = expected.optString(i, "");
            if (!REQUIRED_LIBRARIES.contains(name) || !expectedNames.add(name)) {
                throw new IOException("GZDoom Core contains an unexpected native library: " + name);
            }
        }
        if (!expectedNames.equals(new HashSet<>(REQUIRED_LIBRARIES))) {
            throw new IOException("GZDoom Core does not contain the exact required native-library inventory.");
        }

        List<Library> libraries = new ArrayList<>();
        Set<String> installedNames = new HashSet<>();
        for (int i = 0; i < installedLibraries.length(); i++) {
            JSONObject item = installedLibraries.optJSONObject(i);
            if (item == null) throw new IOException("GZDoom Core library entry is invalid.");
            String name = item.optString("name", "");
            String relative = item.optString("path", "");
            String hash = item.optString("sha256", "");
            if (!expectedNames.contains(name) || !installedNames.add(name)
                    || !hash.matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("GZDoom Core library metadata is invalid: " + name);
            }
            File libraryFile = resolveInside(payload, relative);
            libraries.add(new Library(name, libraryFile, hash.toLowerCase(Locale.ROOT)));
        }
        if (!installedNames.equals(expectedNames)) {
            throw new IOException("GZDoom Core installed inventory differs from its provenance manifest.");
        }
        return new InstalledCore(version, payload, libraries);
    }

    private static void verifyLibrary(File payload, Library library) throws Exception {
        if (!library.file.isFile() || library.file.length() <= 0) {
            throw new IOException("GZDoom Core library is missing: " + library.name);
        }
        String payloadRoot = payload.getCanonicalPath() + File.separator;
        String actualPath = library.file.getCanonicalPath();
        if (!actualPath.startsWith(payloadRoot)) {
            throw new IOException("GZDoom Core library escaped its payload directory: " + library.name);
        }
        String actualHash = sha256(library.file);
        if (!library.sha256.equalsIgnoreCase(actualHash)) {
            throw new IOException("GZDoom Core library SHA-256 changed after installation: " + library.name);
        }
        verifyArm64Elf(library.file);
    }

    private static File resolveInside(File root, String relative) throws IOException {
        if (relative == null || relative.isEmpty() || relative.startsWith("/")
                || relative.startsWith("\\") || relative.indexOf('\\') >= 0
                || relative.matches("^[A-Za-z]:.*")) {
            throw new IOException("GZDoom Core contains an invalid relative path.");
        }
        for (String part : relative.split("/")) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) {
                throw new IOException("GZDoom Core contains a path traversal component.");
            }
        }
        File file = new File(root, relative).getCanonicalFile();
        if (!file.getPath().startsWith(root.getCanonicalPath() + File.separator)) {
            throw new IOException("GZDoom Core path escapes the installed payload.");
        }
        return file;
    }

    private static void verifyArm64Elf(File file) throws IOException {
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            if (input.length() < 64 || input.readUnsignedByte() != 0x7f
                    || input.readUnsignedByte() != 'E' || input.readUnsignedByte() != 'L'
                    || input.readUnsignedByte() != 'F') {
                throw new IOException("Invalid ELF header: " + file.getName());
            }
            int elfClass = input.readUnsignedByte();
            int data = input.readUnsignedByte();
            input.seek(18);
            int machine = input.readUnsignedByte() | (input.readUnsignedByte() << 8);
            if (elfClass != 2 || data != 1 || machine != 183) {
                throw new IOException("GZDoom Core library is not ELF64 little-endian AArch64: " + file.getName());
            }
            input.seek(32);
            long phoff = readLongLE(input);
            input.seek(54);
            int phentsize = readShortLE(input);
            int phnum = readShortLE(input);
            if (phentsize < 56 || phnum <= 0 || phnum > 4096
                    || phoff < 64 || phoff > input.length()
                    || (long) phnum * phentsize > input.length() - phoff) {
                throw new IOException("Invalid ELF program-header table: " + file.getName());
            }
            int loadSegments = 0;
            for (int i = 0; i < phnum; i++) {
                input.seek(phoff + (long) i * phentsize);
                long type = readIntLE(input);
                if (type != 1) continue;
                input.skipBytes(4);
                long offset = readLongLE(input);
                long vaddr = readLongLE(input);
                input.skipBytes(8);
                long fileSize = readLongLE(input);
                input.skipBytes(8);
                long alignment = readLongLE(input);
                if (offset < 0 || vaddr < 0 || fileSize < 0
                        || offset > input.length() || fileSize > input.length() - offset
                        || alignment < 0x4000L || alignment % 0x4000L != 0
                        || (alignment & (alignment - 1L)) != 0
                        || offset % 0x4000L != vaddr % 0x4000L) {
                    throw new IOException("GZDoom Core library failed its 16 KB ELF check: " + file.getName());
                }
                loadSegments++;
            }
            if (loadSegments == 0) throw new IOException("ELF library has no PT_LOAD segment: " + file.getName());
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
        if (!file.isFile() || file.length() <= 0 || file.length() > maxBytes) {
            throw new IOException("GZDoom Core metadata file is missing or too large: " + file.getName());
        }
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (output.size() + count > maxBytes) throw new IOException("GZDoom Core metadata exceeded its size limit.");
                output.write(buffer, 0, count);
            }
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (FileInputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[128 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        StringBuilder output = new StringBuilder(64);
        for (byte value : digest.digest()) output.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return output.toString();
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown Core loader error";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 200 ? clean.substring(0, 200) : clean;
    }

    private static final class InstalledCore {
        final String version;
        final File payloadDirectory;
        final List<Library> libraries;

        InstalledCore(String version, File payloadDirectory, List<Library> libraries) {
            this.version = version;
            this.payloadDirectory = payloadDirectory;
            this.libraries = libraries;
        }
    }

    private static final class Library {
        final String name;
        final File file;
        final String sha256;

        Library(String name, File file, String sha256) {
            this.name = name;
            this.file = file;
            this.sha256 = sha256;
        }
    }
}
