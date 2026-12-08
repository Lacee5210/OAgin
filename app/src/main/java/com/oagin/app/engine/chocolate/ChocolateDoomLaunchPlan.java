package com.oagin.app.engine.chocolate;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/** Strict filesystem- and file-format-validated argv builder for Chocolate Doom. */
public final class ChocolateDoomLaunchPlan {
    public final File gameDirectory;
    public final File primaryIwad;
    public final File configFile;
    public final File saveDirectory;
    public final String nativeEngineLibrary;
    public final List<String> arguments;

    private ChocolateDoomLaunchPlan(File gameDirectory, File primaryIwad, File configFile,
                                    File saveDirectory, String nativeEngineLibrary, List<String> arguments) {
        this.gameDirectory = gameDirectory;
        this.primaryIwad = primaryIwad;
        this.configFile = configFile;
        this.saveDirectory = saveDirectory;
        this.nativeEngineLibrary = nativeEngineLibrary;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static ChocolateDoomLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null) throw new IOException("No Chocolate Doom launch request was provided.");
        if (!ChocolateDoomRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new IOException("The selected profile is not assigned to Chocolate Doom.");
        }
        String engineLibrary = ChocolateDoomRuntimeSpec.engineLibraryForGame(request.gameId);
        if (engineLibrary == null) throw new IOException("Chocolate Doom does not support game ID: " + request.gameId);
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
            throw new IOException("The private Chocolate Doom game-data directory is missing.");
        }

        File root = request.gameDirectory.getCanonicalFile();
        File iwad = requireChildFile(root, request.primaryDataFile, "Primary IWAD");
        if (!"wad".equals(extension(iwad.getName()))) throw new IOException("The selected game data must be a .wad IWAD file.");
        validateWad(iwad, true);

        File userRoot = requireChildDirectory(root, "user_files");
        File configDir = requireChildDirectory(userRoot, "config");
        File saveDir = requireChildDirectory(userRoot, "savegames");
        File config = new File(configDir, "chocolate-doom.cfg").getCanonicalFile();
        requireInside(configDir, config, "Configuration file");

        List<String> args = new ArrayList<>();
        args.add("-iwad");
        args.add(iwad.getAbsolutePath());
        args.add("-config");
        args.add(config.getAbsolutePath());
        args.add("-savedir");
        args.add(saveDir.getAbsolutePath());

        if (request.enabledMods != null) {
            if (request.enabledMods.size() > 32) throw new IOException("A maximum of 32 active Chocolate Doom add-ons is allowed.");
            for (File supplied : request.enabledMods) {
                File mod = requireChildFile(root, supplied, "Active add-on");
                String ext = extension(mod.getName());
                if (!ChocolateDoomRuntimeSpec.SUPPORTED_MOD_EXTENSIONS.contains(ext)) {
                    throw new IOException("Unsupported Chocolate Doom add-on type: " + ext);
                }
                if ("wad".equals(ext)) {
                    validateWad(mod, false);
                    args.add("-file");
                } else {
                    validatePatch(mod);
                    args.add("-deh");
                }
                args.add(mod.getAbsolutePath());
            }
        }
        return new ChocolateDoomLaunchPlan(root, iwad, config, saveDir, engineLibrary, args);
    }

    private static File requireChildFile(File root, File supplied, String label) throws IOException {
        if (supplied == null) throw new IOException(label + " was not supplied.");
        File file = supplied.getCanonicalFile();
        requireInside(root, file, label);
        if (!file.isFile() || !file.canRead() || file.length() < 1) throw new IOException(label + " is missing or unreadable.");
        return file;
    }

    private static File requireChildDirectory(File parent, String name) throws IOException {
        File child = new File(parent, name).getCanonicalFile();
        requireInside(parent, child, "OAgin user-data directory");
        if (!child.exists() && !child.mkdirs() && !child.isDirectory()) {
            throw new IOException("Could not create OAgin user-data directory: " + name);
        }
        if (!child.isDirectory()) throw new IOException("OAgin user-data path is not a directory: " + name);
        return child;
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String rootPath = root.getCanonicalPath();
        String candidatePath = candidate.getCanonicalPath();
        if (!candidatePath.startsWith(rootPath + File.separator)) {
            throw new IOException(label + " is outside the private OAgin staging directory.");
        }
    }

    private static void validateWad(File file, boolean mustBeIwad) throws IOException {
        if (file.length() < 12) throw new IOException("WAD header is truncated: " + file.getName());
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] header = new byte[12];
            input.readFully(header);
            boolean iwad = header[0] == 'I' && header[1] == 'W' && header[2] == 'A' && header[3] == 'D';
            boolean pwad = header[0] == 'P' && header[1] == 'W' && header[2] == 'A' && header[3] == 'D';
            if ((mustBeIwad && !iwad) || (!mustBeIwad && !iwad && !pwad)) {
                throw new IOException(mustBeIwad ? "The selected primary WAD does not have an IWAD header."
                        : "The add-on WAD does not have a valid IWAD/PWAD header.");
            }
            long count = littleEndianInt(header, 4);
            long directory = littleEndianInt(header, 8);
            if (count > 2_000_000L || directory < 12 || directory > file.length()
                    || count > (file.length() - directory) / 16L) {
                throw new IOException("WAD directory bounds are invalid: " + file.getName());
            }
        }
    }

    private static void validatePatch(File file) throws IOException {
        if (file.length() < 1 || file.length() > 16L * 1024L * 1024L) {
            throw new IOException("DEH/BEX patch must be between 1 byte and 16 MiB: " + file.getName());
        }
    }

    private static long littleEndianInt(byte[] value, int offset) {
        return (value[offset] & 0xffL) | ((value[offset + 1] & 0xffL) << 8)
                | ((value[offset + 2] & 0xffL) << 16) | ((value[offset + 3] & 0xffL) << 24);
    }

    private static String extension(String name) {
        int dot = name == null ? -1 : name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot + 1).toLowerCase(Locale.ROOT);
    }
}
