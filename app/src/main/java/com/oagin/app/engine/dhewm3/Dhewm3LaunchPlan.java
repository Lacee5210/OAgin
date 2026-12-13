package com.oagin.app.engine.dhewm3;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipException;
import java.util.zip.ZipFile;

/** Validates the retail PK4 layout and builds an offline-only, path-confined launch plan. */
public final class Dhewm3LaunchPlan {
    private static final int MAX_PK4_ENTRIES = 250000;
    private static final long MAX_PK4_COMPRESSED_BYTES = 2L * 1024L * 1024L * 1024L;
    private static final long MAX_PK4_EXPANDED_BYTES = 6L * 1024L * 1024L * 1024L;
    private static final long MAX_PK4_ENTRY_BYTES = 3L * 1024L * 1024L * 1024L;

    public final String gameId;
    public final File sessionRoot;
    public final File dataDirectory;
    public final File userDirectory;
    public final File primaryPk4;
    public final File baseGamePk4;
    public final List<String> arguments;

    private Dhewm3LaunchPlan(String gameId, File sessionRoot, File dataDirectory, File userDirectory,
                             File primaryPk4, File baseGamePk4, List<String> arguments) {
        this.gameId = gameId;
        this.sessionRoot = sessionRoot;
        this.dataDirectory = dataDirectory;
        this.userDirectory = userDirectory;
        this.primaryPk4 = primaryPk4;
        this.baseGamePk4 = baseGamePk4;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static Dhewm3LaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !Dhewm3RuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The launch request is not assigned to dhewm3.");
        }
        if (!Dhewm3RuntimeSpec.SUPPORTED_GAMES.contains(request.gameId)) {
            throw new IOException("dhewm3 supports DOOM 3 and Resurrection of Evil only.");
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private dhewm3 game-data staging directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External dhewm3 mods are disabled until their search-path and DLL loading behavior is reviewed.");
        }

        File data = request.gameDirectory.getCanonicalFile();
        File session = data.getParentFile();
        if (session == null || !"game-incoming".equals(data.getName())) {
            throw new IOException("dhewm3 data must be staged in the private game-incoming directory.");
        }
        session = session.getCanonicalFile();
        ensureInside(session, data, "game data directory");

        File base = requireChildDirectory(data, "base");
        File basePrimary = requirePk4(base, "pak000.pk4");
        for (String name : Dhewm3RuntimeSpec.BASE_PACKAGES) {
            File packageFile = requirePk4(base, name);
            validatePk4(packageFile);
        }

        File primary;
        File baseReference = null;
        if (Dhewm3RuntimeSpec.requiresRoe(request.gameId)) {
            File d3xp = requireChildDirectory(data, "d3xp");
            primary = requirePk4(d3xp, "pak000.pk4");
            for (String name : Dhewm3RuntimeSpec.ROE_PACKAGES) validatePk4(requirePk4(d3xp, name));
            baseReference = canonicalChild(session, request.baseGameDataFile, "base DOOM 3 PK4");
            if (!basePrimary.equals(baseReference)) {
                throw new IOException("Resurrection of Evil must reference the staged base/pak000.pk4 package.");
            }
        } else {
            primary = basePrimary;
            if (request.baseGameDataFile != null) throw new IOException("A base-game override is only valid for Resurrection of Evil.");
        }
        File selected = canonicalChild(session, request.primaryDataFile, "selected primary PK4");
        if (!primary.equals(selected)) throw new IOException("The selected primary PK4 does not match the selected game profile.");

        File user = requireOrCreateChildDirectory(session, "user-data");
        requireOrCreateChildDirectory(user, "base");
        if (Dhewm3RuntimeSpec.requiresRoe(request.gameId)) requireOrCreateChildDirectory(user, "d3xp");
        requireOrCreateChildDirectory(user, "savegames");
        requireOrCreateChildDirectory(user, "screenshots");

        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "fs_basepath", data.getAbsolutePath(),
                "+set", "fs_savepath", user.getAbsolutePath(),
                "+set", "fs_cdpath", data.getAbsolutePath(),
                "+set", "net_serverDedicated", "0",
                "+set", "net_port", "0",
                "+set", "com_allowConsole", "1");
        if (Dhewm3RuntimeSpec.requiresRoe(request.gameId)) {
            Collections.addAll(args, "+set", "fs_game", "d3xp");
        }
        return new Dhewm3LaunchPlan(request.gameId, session, data, user, primary, baseReference, args);
    }

    /** Validates a PK4 ZIP central directory without extracting untrusted entries. */
    public static void validatePk4(File file) throws IOException {
        if (file == null || !file.isFile() || !file.canRead() || file.length() < 22 || file.length() > MAX_PK4_COMPRESSED_BYTES) {
            throw new IOException("PK4 is missing, unreadable, truncated or exceeds the 2 GiB archive limit.");
        }
        Set<String> names = new HashSet<>();
        long totalExpanded = 0;
        int count = 0;
        try (ZipFile zip = new ZipFile(file)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                if (++count > MAX_PK4_ENTRIES) throw new IOException("PK4 contains too many entries: " + file.getName());
                String raw = entry.getName();
                boolean directory = entry.isDirectory();
                String path = directory && raw.endsWith("/") ? raw.substring(0, raw.length() - 1) : raw;
                if (!safeEntryPath(path)) throw new IOException("Unsafe path inside PK4: " + raw);
                if (!names.add(path.toLowerCase(Locale.ROOT))) throw new IOException("Duplicate or case-colliding path inside PK4: " + raw);
                long size = entry.getSize();
                if (size < 0 || size > MAX_PK4_ENTRY_BYTES) throw new IOException("Invalid or oversized PK4 entry: " + raw);
                if (!directory) {
                    if (Long.MAX_VALUE - totalExpanded < size) throw new IOException("PK4 expanded size overflow.");
                    totalExpanded += size;
                    if (totalExpanded > MAX_PK4_EXPANDED_BYTES) throw new IOException("PK4 expanded size exceeds the 6 GiB safety limit.");
                }
            }
        } catch (ZipException e) {
            throw new IOException("PK4 is not a valid ZIP archive: " + file.getName(), e);
        }
        if (count == 0) throw new IOException("PK4 archive is empty: " + file.getName());
    }

    private static boolean safeEntryPath(String path) {
        if (path == null || path.isEmpty() || path.startsWith("/") || path.startsWith("\\")
                || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0 || path.indexOf('\0') >= 0) return false;
        for (String part : path.split("/", -1)) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) return false;
            for (int i = 0; i < part.length(); i++) {
                char c = part.charAt(i);
                if (c < 0x20 || c == 0x7f) return false;
            }
        }
        return true;
    }

    private static File requireChildDirectory(File parent, String name) throws IOException {
        File child = new File(parent, name).getCanonicalFile();
        ensureInside(parent.getCanonicalFile(), child, name);
        if (!child.isDirectory()) throw new IOException("Required dhewm3 data directory is missing: " + name);
        return child;
    }

    private static File requireOrCreateChildDirectory(File parent, String name) throws IOException {
        File child = new File(parent, name).getCanonicalFile();
        ensureInside(parent.getCanonicalFile(), child, name);
        if (!child.exists() && !child.mkdirs() && !child.isDirectory()) throw new IOException("Could not create dhewm3 user directory: " + name);
        if (!child.isDirectory() || !child.canWrite()) throw new IOException("dhewm3 user directory is not writable: " + name);
        return child;
    }

    private static File requirePk4(File folder, String name) throws IOException {
        File file = new File(folder, name).getCanonicalFile();
        ensureInside(folder.getCanonicalFile(), file, name);
        if (!file.isFile() || !file.canRead()) throw new IOException("Required DOOM 3 package is missing: " + folder.getName() + "/" + name);
        return file;
    }

    private static File canonicalChild(File root, File candidate, String label) throws IOException {
        if (candidate == null) throw new IOException("The " + label + " reference is missing.");
        File canonical = candidate.getCanonicalFile();
        ensureInside(root.getCanonicalFile(), canonical, label);
        if (!canonical.isFile()) throw new IOException("The " + label + " is not a regular file.");
        return canonical;
    }

    private static void ensureInside(File root, File child, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        if (!childPath.equals(rootPath) && !childPath.startsWith(rootPath + File.separator)) {
            throw new IOException(label + " escapes its private directory.");
        }
    }
}
