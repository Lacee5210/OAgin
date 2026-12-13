package com.oagin.app.engine.gzdoom;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.io.FileInputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Validated command-line plan for the vendored GZDoom Android SDL runtime. */
public final class GzdoomLaunchPlan {
    public final File gameDirectory;
    public final File primaryDataFile;
    public final List<File> enabledMods;
    public final List<String> arguments;

    private GzdoomLaunchPlan(File gameDirectory, File primaryDataFile, List<File> enabledMods,
                             List<String> arguments) {
        this.gameDirectory = gameDirectory;
        this.primaryDataFile = primaryDataFile;
        this.enabledMods = Collections.unmodifiableList(new ArrayList<>(enabledMods));
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public String toCommandLine() {
        StringBuilder value = new StringBuilder();
        for (String argument : arguments) {
            if (value.length() > 0) value.append(' ');
            value.append(argument);
        }
        return value.toString();
    }

    public static GzdoomLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null) throw new IOException("No GZDoom launch request was provided.");
        if (!GzdoomRuntimeSpec.ENGINE_ID.equals(request.engineId)) throw new IOException("The selected request is not for GZDoom.");
        if (!GzdoomRuntimeSpec.SUPPORTED_GAMES.contains(request.gameId)) throw new IOException("GZDoom does not declare support for game ID: " + request.gameId);
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) throw new IOException("The private game staging directory is missing.");

        File root = request.gameDirectory.getCanonicalFile();
        requireNoWhitespace(root.getPath(), "Staging directory");
        File iwad = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
        requireInside(root, iwad, "Primary IWAD");
        if (!iwad.isFile() || !iwad.getName().toLowerCase(Locale.ROOT).endsWith(".wad")) {
            throw new IOException("The selected primary game data must be a staged WAD file.");
        }
        if (!hasIwadHeader(iwad)) throw new IOException("The primary WAD does not contain an IWAD header.");

        List<String> args = new ArrayList<>();
        args.add("-iwad");
        args.add(iwad.getPath());
        List<File> mods = new ArrayList<>();
        Set<String> seenPaths = new HashSet<>();
        seenPaths.add(iwad.getCanonicalPath());
        if (request.enabledMods != null) {
            if (request.enabledMods.size() > 256) throw new IOException("The profile exceeds the 256 active add-on safety limit.");
            for (File selected : request.enabledMods) {
                if (selected == null) throw new IOException("The mod list contains a missing file reference.");
                File mod = selected.getCanonicalFile();
                requireInside(root, mod, "Mod file");
                if (!mod.isFile() || mod.length() <= 0) throw new IOException("An active mod file is missing or empty: " + mod.getName());
                requireNoWhitespace(mod.getPath(), "Mod file path");
                String canonical = mod.getCanonicalPath();
                if (!seenPaths.add(canonical)) throw new IOException("The same file is selected more than once: " + mod.getName());
                String extension = extensionOf(mod.getName());
                if (!GzdoomRuntimeSpec.SUPPORTED_MOD_EXTENSIONS.contains(extension)) {
                    throw new IOException("Unsupported GZDoom add-on extension: ." + extension);
                }
                if ("deh".equals(extension) || "bex".equals(extension)) {
                    args.add("-deh");
                    args.add(mod.getPath());
                } else {
                    args.add("-file");
                    args.add(mod.getPath());
                }
                mods.add(mod);
            }
        }
        String command = join(args);
        if (command.length() > 32768) throw new IOException("The generated GZDoom command line is too long.");
        return new GzdoomLaunchPlan(root, iwad, mods, args);
    }

    private static void requireInside(File root, File file, String label) throws IOException {
        if (file == null) throw new IOException(label + " is not selected.");
        String rootPath = root.getCanonicalPath() + File.separator;
        if (!file.getCanonicalPath().startsWith(rootPath)) throw new IOException(label + " is outside the private OAgin staging directory.");
    }

    private static void requireNoWhitespace(String value, String label) throws IOException {
        if (value == null || value.isEmpty()) throw new IOException(label + " is empty.");
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (Character.isWhitespace(c)) {
                throw new IOException(label + " contains whitespace unsupported by the upstream SDL argument parser.");
            }
            if (c == '"' || c == '\'' || c < 0x20) {
                throw new IOException(label + " contains characters unsupported by the upstream SDL argument parser.");
            }
        }
    }


    private static boolean hasIwadHeader(File file) throws IOException {
        byte[] magic = new byte[4];
        try (FileInputStream input = new FileInputStream(file)) {
            int count = input.read(magic);
            return count == 4 && magic[0] == 'I' && magic[1] == 'W' && magic[2] == 'A' && magic[3] == 'D';
        }
    }

    private static String extensionOf(String name) {
        if (name == null) return "";
        int dot = name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot + 1).toLowerCase(Locale.ROOT);
    }

    private static String join(List<String> args) {
        StringBuilder result = new StringBuilder();
        for (String arg : args) {
            if (result.length() > 0) result.append(' ');
            result.append(arg);
        }
        return result.toString();
    }
}
