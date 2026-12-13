package com.oagin.app.engine;

import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Immutable local-filesystem launch request passed to an Android-native runtime adapter. */
public final class EngineLaunchRequest {
    public final String engineId;
    public final String gameId;
    /** Private OAgin staging directory containing the selected game data. */
    public final File gameDirectory;
    /** Primary game data file (for example an IWAD for the Doom-family runtime). */
    public final File primaryDataFile;
    /** Optional base-game package for mission packs that require the original game. */
    public final File baseGameDataFile;
    /** Enabled add-ons in the exact order selected by the active profile. */
    public final List<File> enabledMods;
    public final String profileName;

    public EngineLaunchRequest(String engineId, String gameId, File gameDirectory,
                               List<File> enabledMods, String profileName) {
        this(engineId, gameId, gameDirectory, null, null, enabledMods, profileName);
    }

    public EngineLaunchRequest(String engineId, String gameId, File gameDirectory, File primaryDataFile,
                               List<File> enabledMods, String profileName) {
        this(engineId, gameId, gameDirectory, primaryDataFile, null, enabledMods, profileName);
    }

    public EngineLaunchRequest(String engineId, String gameId, File gameDirectory, File primaryDataFile,
                               File baseGameDataFile, List<File> enabledMods, String profileName) {
        this.engineId = engineId;
        this.gameId = gameId;
        this.gameDirectory = gameDirectory;
        this.primaryDataFile = primaryDataFile;
        this.baseGameDataFile = baseGameDataFile;
        this.enabledMods = Collections.unmodifiableList(new ArrayList<>(enabledMods == null
                ? Collections.emptyList() : enabledMods));
        this.profileName = profileName == null ? "Default" : profileName;
    }
}
