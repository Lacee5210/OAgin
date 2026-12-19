package com.oagin.app.engine.quake4;

import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.storage.PersistentGameDataCache;
import com.oagin.app.storage.OAginLogger;
import com.oagin.quake4.Quake4RuntimeSpec;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Fail-closed validation of the full retail q4base payload and profile paths. */
public final class Quake4LaunchPlan {
    public final File dataDirectory;
    public final File q4baseDirectory;
    public final File userDirectory;
    public final File primaryPackage;
    public final List<File> retailPackages;

    private Quake4LaunchPlan(File data, File base, File user, File primary, List<File> packages) {
        dataDirectory = data;
        q4baseDirectory = base;
        userDirectory = user;
        primaryPackage = primary;
        retailPackages = Collections.unmodifiableList(new ArrayList<>(packages));
    }

    public static Quake4LaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !Quake4RuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !"quake4".equals(request.gameId)) {
            throw new IOException("The launch request is not assigned to the Quake 4 runtime.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("External Quake 4 mods are disabled until profile search paths are verified.");
        }
        File data = request.gameDirectory == null ? null : request.gameDirectory.getCanonicalFile();
        if (data == null || !data.isDirectory() || !"game-incoming".equals(data.getName())) {
            throw new IOException("Quake 4 requires the private profile game-incoming directory.");
        }
        File session = data.getParentFile();
        if (session == null) throw new IOException("The Quake 4 profile session directory is missing.");
        File base = child(data, "q4base");
        if (!base.isDirectory()) throw new IOException("The staged Quake 4 q4base directory is missing.");
        File user = new File(session, "user-data").getCanonicalFile();
        requireInside(session, user, "profile user-data");

        Map<String, File> allArchives = new TreeMap<>();
        for (String name : Quake4RuntimeSpec.REQUIRED_RETAIL_PACKAGES) {
            File archive = child(base, name);
            if (!archive.isFile() || !archive.canRead() || archive.length() < 64 || archive.length() > 4L * 1024 * 1024 * 1024) {
                throw new IOException("Required Quake 4 retail package is missing, unreadable or invalid in size: " + name);
            }
            allArchives.put(name.toLowerCase(Locale.ROOT), archive);
        }

        // Preserve optional localization, multiplayer and post-release pak files.
        // Match openQ4 RetailData: obsolete game000/game100/game200/game300 and
        // gamex*.pk4 payloads are retail game-code archives and are intentionally ignored.
        File[] discoveredArchives = base.listFiles((directory, name) ->
                name.toLowerCase(Locale.ROOT).endsWith(".pk4"));
        if (discoveredArchives == null) throw new IOException("Could not enumerate Quake 4 q4base PK4 archives.");
        for (File candidate : discoveredArchives) {
            String name = candidate.getName();
            if (Quake4RuntimeSpec.isIgnoredRetailGameCode(name)) continue;
            if (name.isEmpty() || name.contains("/") || name.contains("\\")
                    || ".".equals(name) || "..".equals(name)) {
                throw new IOException("Quake 4 q4base contains an unsafe PK4 filename.");
            }
            File archive = child(base, name);
            allArchives.putIfAbsent(name.toLowerCase(Locale.ROOT), archive);
            if (allArchives.size() > Quake4RuntimeSpec.MAX_RETAIL_PACKAGES) {
                throw new IOException("Quake 4 q4base contains too many PK4 archives.");
            }
        }

        boolean pk4ValidationCached = PersistentGameDataCache.isValidationCached(
                data, "quake4-pk4-central-directories", 1);
        List<File> packages = new ArrayList<>();
        for (Map.Entry<String, File> item : allArchives.entrySet()) {
            File archive = item.getValue();
            if (!archive.isFile() || !archive.canRead() || archive.length() < 64 || archive.length() > 4L * 1024 * 1024 * 1024) {
                throw new IOException("Quake 4 PK4 archive is missing, unreadable or invalid in size: " + archive.getName());
            }
            if (!pk4ValidationCached) validatePk4(archive);
            packages.add(archive);
        }
        if (!pk4ValidationCached) {
            try {
                PersistentGameDataCache.markValidationCached(data, "quake4-pk4-central-directories", 1);
            } catch (IOException cacheError) {
                OAginLogger.warn("QUAKE4_PK4_VALIDATION_CACHE_WRITE_FAILED",
                        "The PK4 files were validated; their ZIP directories will be checked again next launch.");
            }
        } else {
            OAginLogger.info("QUAKE4_PK4_VALIDATION_CACHE_HIT",
                    "profile=" + session.getName() + " archives=" + packages.size());
        }
        File primary = new File(base, "pak001.pk4").getCanonicalFile();
        File supplied = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        if (supplied == null || !primary.equals(supplied)) {
            throw new IOException("The primary Quake 4 package path does not match q4base/pak001.pk4.");
        }
        return new Quake4LaunchPlan(data, base, user, primary, packages);
    }

    private static void validatePk4(File archive) throws IOException {
        // ZipFile validates the central directory without extracting retail assets.
        // Entry names are checked before the native filesystem sees the archive.
        try (ZipFile zip = new ZipFile(archive)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            int count = 0;
            long expanded = 0;
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                if (++count > 200000) throw new IOException("Quake 4 package contains too many entries: " + archive.getName());
                String name = entry.getName().replace('\\', '/');
                if (entry.isDirectory() && name.endsWith("/")) name = name.substring(0, name.length() - 1);
                if (name.isEmpty() || name.startsWith("/") || name.matches("^[A-Za-z]:.*")) {
                    throw new IOException("Quake 4 package has an absolute or empty entry path: " + archive.getName());
                }
                for (String component : name.split("/", -1)) {
                    if (component.isEmpty() || ".".equals(component) || "..".equals(component) || component.indexOf(':') >= 0) {
                        throw new IOException("Quake 4 package contains an unsafe entry path: " + archive.getName());
                    }
                }
                if (entry.getSize() < -1 || entry.getSize() > 4L * 1024 * 1024 * 1024) {
                    throw new IOException("Quake 4 package entry exceeds the supported size: " + archive.getName());
                }
                if (entry.getSize() > 0) {
                    if (expanded > 32L * 1024 * 1024 * 1024 - entry.getSize()) {
                        throw new IOException("Quake 4 package expansion size is unreasonable: " + archive.getName());
                    }
                    expanded += entry.getSize();
                }
            }
            if (count == 0) throw new IOException("Quake 4 package is empty: " + archive.getName());
        } catch (java.util.zip.ZipException corrupt) {
            throw new IOException("Quake 4 package is not a valid PK4/ZIP archive: " + archive.getName(), corrupt);
        }
    }

    private static File child(File parent, String name) throws IOException {
        File root = parent.getCanonicalFile();
        File result = new File(root, name).getCanonicalFile();
        requireInside(root, result, name);
        return result;
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!candidate.getCanonicalPath().startsWith(prefix)) {
            throw new IOException("The " + label + " path escapes the private Quake 4 profile directory.");
        }
    }
}
