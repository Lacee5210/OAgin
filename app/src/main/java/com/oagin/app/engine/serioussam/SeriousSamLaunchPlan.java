package com.oagin.app.engine.serioussam;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Validates the eight GRO containers and creates a private Serious Engine home directory. */
public final class SeriousSamLaunchPlan {
    public final File sessionRoot;
    public final File incomingDirectory;
    public final File homeDirectory;
    public final List<File> gameArchives;

    private SeriousSamLaunchPlan(File sessionRoot, File incoming, File home, List<File> archives) {
        this.sessionRoot = sessionRoot;
        this.incomingDirectory = incoming;
        this.homeDirectory = home;
        this.gameArchives = Collections.unmodifiableList(new ArrayList<>(archives));
    }

    public static SeriousSamLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null) throw new IOException("No Serious Sam launch request was supplied.");
        if (!SeriousSamRuntimeSpec.ENGINE_ID.equals(request.engineId)) throw new IOException("The profile is not assigned to Serious Sam.");
        if (!SeriousSamRuntimeSpec.GAME_SE2.equals(request.gameId)) throw new IOException("This runtime supports Serious Sam Classic: The Second Encounter only.");
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) throw new IOException("The private Serious Sam staging directory is missing.");
        if (request.baseGameDataFile != null) throw new IOException("A separate base-game override is not supported for The Second Encounter.");
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) throw new IOException("External Serious Sam mods are not yet supported by this Android adapter.");

        File root = request.gameDirectory.getCanonicalFile();
        File incoming = childDirectory(root, "game-incoming");
        List<File> archives = new ArrayList<>();
        for (String name : SeriousSamRuntimeSpec.REQUIRED_GAME_FILES) {
            File archive = new File(incoming, name).getCanonicalFile();
            requireInside(incoming, archive, name);
            if (!archive.isFile() || !archive.canRead() || archive.length() < 22 || archive.length() > 0xffffffffL) {
                throw new IOException("Required Serious Sam game archive is missing, unreadable or out of range: " + name);
            }
            validateGro(archive, "SE1_00.gro".equals(name));
            archives.add(archive);
        }
        File primary = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        File expectedPrimary = new File(incoming, "SE1_00.gro").getCanonicalFile();
        if (primary == null || !primary.equals(expectedPrimary)) throw new IOException("The profile primary file must be game-incoming/SE1_00.gro.");
        File user = childDirectory(root, "user_files");
        File home = childDirectory(user, "serioussam");
        return new SeriousSamLaunchPlan(root, incoming, home, archives);
    }

    private static final int MAX_GRO_ENTRIES = 200_000;
    private static final long MAX_GRO_EXPANDED_BYTES = 64L * 1024L * 1024L * 1024L;

    /** GRO is a ZIP container. Validate the central directory and reject paths the engine could interpret outside its root. */
    static void validateGro(File file, boolean requireDataTree) throws IOException {
        int entries = 0;
        long expandedBytes = 0;
        boolean dataTree = false;
        java.util.Set<String> normalizedNames = new java.util.HashSet<>();
        try (ZipFile zip = new ZipFile(file)) {
            java.util.Enumeration<? extends ZipEntry> enumeration = zip.entries();
            while (enumeration.hasMoreElements()) {
                ZipEntry entry = enumeration.nextElement();
                if (++entries > MAX_GRO_ENTRIES) throw new IOException("GRO archive contains too many entries: " + file.getName());
                String name = entry.getName();
                if (name == null || name.isEmpty() || name.startsWith("/") || name.startsWith("\\")
                        || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0 || name.indexOf('\0') >= 0) {
                    throw new IOException("Unsafe path in Serious Sam GRO archive: " + file.getName());
                }
                String[] parts = name.split("/", -1);
                for (int partIndex = 0; partIndex < parts.length; partIndex++) {
                    String part = parts[partIndex];
                    if ("..".equals(part) || ".".equals(part)) {
                        throw new IOException("Path traversal entry in Serious Sam GRO archive: " + file.getName());
                    }
                    if (part.isEmpty() && partIndex != parts.length - 1) {
                        throw new IOException("Empty path component in Serious Sam GRO archive: " + file.getName());
                    }
                }
                String normalizedName = name.toLowerCase(Locale.ROOT);
                if (!normalizedNames.add(normalizedName)) {
                    throw new IOException("Duplicate/case-colliding path in Serious Sam GRO archive: " + name);
                }
                if (entry.getSize() < -1 || entry.getCompressedSize() < -1) throw new IOException("Invalid GRO entry size.");
                if (entry.getSize() > 0) {
                    // Subtraction-based check avoids integer overflow on attacker-controlled ZIP metadata.
                    if (entry.getSize() > MAX_GRO_EXPANDED_BYTES - expandedBytes) {
                        throw new IOException("GRO expanded-size metadata exceeds the supported limit.");
                    }
                    expandedBytes += entry.getSize();
                }
                String lower = name.toLowerCase(Locale.ROOT);
                if (lower.equals("data/") || lower.startsWith("data/")) dataTree = true;
            }
        } catch (java.util.zip.ZipException e) {
            throw new IOException("Serious Sam game package is not a valid GRO/ZIP container: " + file.getName(), e);
        }
        if (entries == 0) throw new IOException("Serious Sam GRO archive is empty: " + file.getName());
        if (requireDataTree && !dataTree) throw new IOException("SE1_00.gro does not contain the expected Data/ resource tree.");
    }

    private static File childDirectory(File parent, String name) throws IOException {
        File child = new File(parent, name).getCanonicalFile();
        requireInside(parent, child, name);
        if (!child.exists() && !child.mkdirs() && !child.isDirectory()) throw new IOException("Could not create Serious Sam directory: " + name);
        if (!child.isDirectory() || !child.canWrite()) throw new IOException("Serious Sam path is not a writable directory: " + name);
        return child;
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!candidate.getCanonicalPath().startsWith(prefix)) throw new IOException(label + " escapes the private Serious Sam directory.");
    }
}
