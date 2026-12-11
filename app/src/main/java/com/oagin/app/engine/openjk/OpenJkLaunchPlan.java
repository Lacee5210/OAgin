package com.oagin.app.engine.openjk;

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

/**
 * Validates the user's private Jedi game-data tree and creates an OpenJK single-player or Jedi Academy multiplayer launch contract.
 * A valid assets0.pk3 is only a data signature check; it does not prove the whole install works.
 */
public final class OpenJkLaunchPlan {
    public final String gameId;
    public final String engineVariant;
    public final String displayName;
    public final File gameRoot;
    public final File baseDirectory;
    public final File primaryPackage;
    public final File homeDirectory;
    public final List<String> arguments;

    private OpenJkLaunchPlan(String gameId, String engineVariant, String displayName,
                             File gameRoot, File baseDirectory, File primaryPackage,
                             File homeDirectory, List<String> arguments) {
        this.gameId = gameId;
        this.engineVariant = engineVariant;
        this.displayName = displayName;
        this.gameRoot = gameRoot;
        this.baseDirectory = baseDirectory;
        this.primaryPackage = primaryPackage;
        this.homeDirectory = homeDirectory;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static OpenJkLaunchPlan forGame(String gameId) throws IOException {
        String variant = OpenJkRuntimeSpec.engineVariantForGame(gameId);
        if (variant == null) throw new IOException("OpenJK does not support game ID: " + safe(gameId));
        return new OpenJkLaunchPlan(gameId, variant, OpenJkRuntimeSpec.displayNameForGame(gameId),
                null, null, null, null, Collections.emptyList());
    }

    public static OpenJkLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !OpenJkRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The launch request is not assigned to OpenJK.");
        }
        OpenJkLaunchPlan template = forGame(request.gameId);
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private OpenJK game-data directory is missing.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("OpenJK archive mods are disabled until the Android filesystem and fs_game integration is completed.");
        }

        File root = request.gameDirectory.getCanonicalFile();
        // OAgin's launch importer always stages the game below a profile-owned game-incoming directory.
        if (!"game-incoming".equals(root.getName())) {
            throw new IOException("OpenJK game data must be staged in the private game-incoming directory.");
        }
        File base = new File(root, "base").getCanonicalFile();
        requireChildDirectory(root, base, "base");
        File assets0 = new File(base, "assets0.pk3").getCanonicalFile();
        if (!isInside(assets0, base) || !assets0.isFile() || assets0.length() < 22) {
            throw new IOException("Required Jedi game package is missing: base/assets0.pk3.");
        }
        validatePk3(assets0);
        validatePresentAssetPackages(base);
        if ("jka-mp".equals(template.gameId)) {
            // Jedi Academy MP requires the complete four-part asset set.
            for (int index = 1; index <= 3; index++) {
                File asset = new File(base, "assets" + index + ".pk3").getCanonicalFile();
                if (!isInside(asset, base) || !asset.isFile() || !asset.canRead() || asset.length() < 22) {
                    throw new IOException("Jedi Academy Multiplayer requires base/assets" + index + ".pk3.");
                }
                validatePk3(asset);
            }
        }

        if (request.primaryDataFile != null) {
            File selected = request.primaryDataFile.getCanonicalFile();
            if (!selected.equals(assets0)) {
                throw new IOException("The selected OpenJK primary package must be the detected base/assets0.pk3.");
            }
        }

        File session = root.getParentFile();
        if (session == null || !session.isDirectory()) throw new IOException("OpenJK profile session directory is missing.");
        File home = new File(session, "openjk-home/" + template.gameId).getCanonicalFile();
        if (!isInside(home, session)) throw new IOException("OpenJK home directory escapes the private profile session.");
        if (!home.exists() && !home.mkdirs()) throw new IOException("Could not create the OpenJK save/config directory.");
        if (!home.isDirectory()) throw new IOException("OpenJK save/config path is not a directory.");

        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "fs_basepath", root.getAbsolutePath(),
                "+set", "fs_homepath", home.getAbsolutePath(),
                "+set", "fs_game", "base");
        return new OpenJkLaunchPlan(template.gameId, template.engineVariant, template.displayName,
                root, base, assets0, home, args);
    }

    /**
     * Validates the central directory and entry names without extracting user-controlled archive paths.
     * The native engine remains responsible for full PK3 parsing and game-version compatibility.
     */
    public static void validatePk3(File archive) throws IOException {
        if (archive == null || !archive.isFile() || archive.length() < 22) {
            throw new IOException("OpenJK PK3 package is missing or too small.");
        }
        Set<String> entryNames = new HashSet<>();
        int files = 0;
        try (ZipFile zip = new ZipFile(archive)) {
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String name = entry.getName();
                if (!isSafeArchivePath(name)) {
                    throw new IOException("OpenJK PK3 contains an unsafe entry path: " + shortName(name));
                }
                String key = name.toLowerCase(Locale.ROOT);
                if (!entryNames.add(key)) {
                    throw new IOException("OpenJK PK3 contains duplicate case-insensitive paths: " + shortName(name));
                }
                if (!entry.isDirectory()) files++;
                if (entryNames.size() > 200000) {
                    throw new IOException("OpenJK PK3 contains too many archive entries.");
                }
                long uncompressed = entry.getSize();
                if (uncompressed > 8L * 1024L * 1024L * 1024L) {
                    throw new IOException("OpenJK PK3 contains an oversized file entry: " + shortName(name));
                }
            }
        } catch (java.util.zip.ZipException e) {
            throw new IOException("Invalid OpenJK PK3/ZIP archive: " + archive.getName(), e);
        }
        if (files == 0) throw new IOException("OpenJK PK3 archive is empty: " + archive.getName());
    }

    private static void validatePresentAssetPackages(File base) throws IOException {
        File[] children = base.listFiles();
        if (children == null) throw new IOException("Could not read the Jedi base game directory.");
        int checked = 0;
        for (File child : children) {
            String name = child.getName().toLowerCase(Locale.ROOT);
            if (!name.matches("assets[0-9]{1,2}\\.pk3")) continue;
            File canonical = child.getCanonicalFile();
            if (!isInside(canonical, base) || !canonical.isFile()) {
                throw new IOException("Jedi asset package is not a regular file inside base/: " + name);
            }
            if (!canonical.getName().equals("assets0.pk3")) validatePk3(canonical);
            checked++;
        }
        if (checked == 0) throw new IOException("No Jedi assets*.pk3 packages were found in base/.");
    }

    private static void requireChildDirectory(File root, File child, String label) throws IOException {
        if (!isInside(child, root) || !child.isDirectory()) {
            throw new IOException("Required OpenJK game directory is missing or invalid: " + label);
        }
    }

    private static boolean isSafeArchivePath(String path) {
        if (path == null || path.isEmpty() || path.startsWith("/") || path.startsWith("\\")
                || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0 || path.indexOf('\0') >= 0) return false;
        String normalized = path.endsWith("/") ? path.substring(0, path.length() - 1) : path;
        if (normalized.isEmpty()) return false;
        String[] components = normalized.split("/", -1);
        for (String component : components) {
            if (component.isEmpty() || ".".equals(component) || "..".equals(component)) return false;
            for (int i = 0; i < component.length(); i++) {
                char c = component.charAt(i);
                if (c < 0x20 || c == 0x7f) return false;
            }
        }
        return true;
    }

    private static boolean isInside(File child, File root) throws IOException {
        String rootPath = root.getCanonicalPath();
        String childPath = child.getCanonicalPath();
        return childPath.startsWith(rootPath + File.separator);
    }

    private static String shortName(String value) {
        if (value == null) return "(null)";
        String clean = value.replace('\n', ' ').replace('\r', ' ');
        return clean.length() > 96 ? clean.substring(0, 96) : clean;
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "(empty)";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 48 ? clean.substring(0, 48) : clean;
    }
}
