package com.oagin.app.engine.rtcw;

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
import java.util.zip.ZipFile;

/** Validates the user's private RTCW single-player PK3 set and prepares a safe SDL launch request. */
public final class RtcwLaunchPlan {
    public final String gameId;
    public final File gameRoot;
    public final File mainDirectory;
    public final File primaryPackage;
    public final File homeDirectory;
    public final List<String> arguments;

    private static final String[] REQUIRED_PACKAGES = {
            "pak0.pk3", "sp_pak1.pk3", "sp_pak2.pk3", "sp_pak3.pk3", "sp_pak4.pk3"
    };

    private RtcwLaunchPlan(File root, File main, File primary, File home, List<String> args) {
        gameId = RtcwRuntimeSpec.GAME_ID;
        gameRoot = root;
        mainDirectory = main;
        primaryPackage = primary;
        homeDirectory = home;
        arguments = Collections.unmodifiableList(new ArrayList<>(args));
    }

    public static RtcwLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !RtcwRuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !RtcwRuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new IOException("The launch request is not assigned to Return to Castle Wolfenstein.");
        }
        if (request.gameDirectory == null || !"game-incoming".equals(request.gameDirectory.getName())) {
            throw new IOException("RTCW game data must be staged in the private game-incoming directory.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("RTCW add-on loading is disabled until a separate mod-profile contract is verified.");
        }
        File root = request.gameDirectory.getCanonicalFile();
        if (!root.isDirectory()) throw new IOException("The private RTCW game-data directory is missing.");
        File main = new File(root, "main").getCanonicalFile();
        requireInside(main, root, "main");
        if (!main.isDirectory()) throw new IOException("The RTCW main/ directory is missing.");
        File primary = new File(main, "pak0.pk3").getCanonicalFile();
        for (String packageName : REQUIRED_PACKAGES) {
            File archive = new File(main, packageName).getCanonicalFile();
            requireInside(archive, main, packageName);
            validatePk3(archive);
        }
        if (request.primaryDataFile != null && !request.primaryDataFile.getCanonicalFile().equals(primary)) {
            throw new IOException("The selected RTCW primary package must be main/pak0.pk3.");
        }
        File session = root.getParentFile();
        if (session == null || !session.isDirectory()) throw new IOException("RTCW profile session directory is missing.");
        File home = new File(session, "rtcw-home").getCanonicalFile();
        requireInside(home, session, "rtcw-home");
        File homeMain = new File(home, "main").getCanonicalFile();
        requireInside(homeMain, home, "rtcw-home/main");
        if (!homeMain.exists() && !homeMain.mkdirs()) throw new IOException("Could not create the RTCW save/config directory.");
        if (!homeMain.isDirectory()) throw new IOException("RTCW save/config path is not a directory.");
        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "fs_basepath", root.getAbsolutePath(),
                "+set", "fs_homepath", home.getAbsolutePath(),
                "+set", "fs_basegame", "main",
                "+set", "fs_game", "main",
                "+set", "r_fullscreen", "1",
                "+set", "r_mode", "-2",
                "+set", "s_useOpenAL", "0",
                "+set", "in_joystick", "1");
        return new RtcwLaunchPlan(root, main, primary, home, args);
    }

    public static void validatePk3(File archive) throws IOException {
        if (archive == null || !archive.isFile() || archive.length() < 22) {
            throw new IOException("Required RTCW PK3 package is missing or too small: "
                    + (archive == null ? "(null)" : archive.getName()));
        }
        Set<String> names = new HashSet<>();
        int files = 0;
        try (ZipFile zip = new ZipFile(archive)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String name = entry.getName();
                if (!isSafeArchivePath(name)) throw new IOException("Unsafe path in RTCW PK3: " + shortName(name));
                if (!names.add(name.toLowerCase(Locale.ROOT))) {
                    throw new IOException("Duplicate case-insensitive path in RTCW PK3: " + shortName(name));
                }
                if (!entry.isDirectory()) files++;
                if (names.size() > 200000) throw new IOException("RTCW PK3 contains too many entries.");
                long uncompressed = entry.getSize();
                if (uncompressed > 8L * 1024L * 1024L * 1024L) {
                    throw new IOException("Oversized entry in RTCW PK3: " + shortName(name));
                }
            }
        } catch (java.util.zip.ZipException e) {
            throw new IOException("Invalid RTCW PK3 archive: " + archive.getName(), e);
        }
        if (files == 0) throw new IOException("RTCW PK3 archive is empty: " + archive.getName());
    }

    private static boolean isSafeArchivePath(String name) {
        if (name == null || name.isEmpty() || name.startsWith("/") || name.startsWith("\\\\")
                || name.indexOf('\\\\') >= 0 || name.indexOf(':') >= 0 || name.indexOf('\\0') >= 0) return false;
        String normalized = name.endsWith("/") ? name.substring(0, name.length() - 1) : name;
        if (normalized.isEmpty()) return false;
        for (String component : normalized.split("/", -1)) {
            if (component.isEmpty() || ".".equals(component) || "..".equals(component)) return false;
            for (int i = 0; i < component.length(); i++) {
                char c = component.charAt(i);
                if (c < 0x20 || c == 0x7f) return false;
            }
        }
        return true;
    }

    private static void requireInside(File child, File parent, String label) throws IOException {
        String parentPath = parent.getCanonicalPath();
        if (!child.getCanonicalPath().startsWith(parentPath + File.separator)) {
            throw new IOException("RTCW path escapes its approved directory: " + label);
        }
    }

    private static String shortName(String value) {
        String clean = value == null ? "(null)" : value.replace('\n', ' ').replace('\r', ' ');
        return clean.length() > 96 ? clean.substring(0, 96) : clean;
    }
}
