package com.oagin.app.engine.rtcw;

import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.rtcw.RtcwGameDataValidator;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Resolves only a user-provided, complete RTCW single-player profile. */
public final class RtcwLaunchPlan {
    public final String gameId;
    public final File gameRoot;
    public final File mainDirectory;
    public final File homeDirectory;
    public final List<String> arguments;

    private RtcwLaunchPlan(String gameId, File gameRoot, File mainDirectory, File homeDirectory, List<String> arguments) {
        this.gameId = gameId;
        this.gameRoot = gameRoot;
        this.mainDirectory = mainDirectory;
        this.homeDirectory = homeDirectory;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static RtcwLaunchPlan create(EngineLaunchRequest request) throws IOException {
        if (request == null || !RtcwRuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !RtcwRuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new IOException("RTCW adapter received an unsupported game or engine ID.");
        }
        if (request.gameDirectory == null || !"game-incoming".equals(request.gameDirectory.getName())) {
            throw new IOException("RTCW data must be staged inside the selected OAgin private game profile.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("RTCW add-on/mod loading is not enabled in the first single-player integration.");
        }
        File root = request.gameDirectory.getCanonicalFile();
        File session = root.getParentFile();
        if (session == null || !session.isDirectory()) throw new IOException("RTCW private profile session is missing.");
        File main = RtcwGameDataValidator.validate(root).getCanonicalFile();
        File primary = new File(main, "pak0.pk3").getCanonicalFile();
        if (request.primaryDataFile != null && !request.primaryDataFile.getCanonicalFile().equals(primary)) {
            throw new IOException("RTCW primary data selection must be main/pak0.pk3.");
        }
        File home = new File(session, "rtcwhome").getCanonicalFile();
        if (!isInside(home, session)) throw new IOException("RTCW home directory escapes the private profile.");
        if (!home.exists() && !home.mkdirs()) throw new IOException("Could not create the RTCW private save/config directory.");
        if (!home.isDirectory()) throw new IOException("RTCW private save/config path is not a directory.");

        List<String> args = new ArrayList<>(Arrays.asList(
                "+set", "fs_basepath", root.getAbsolutePath(),
                "+set", "fs_homepath", home.getAbsolutePath(),
                "+set", "r_fullscreen", "1",
                "+set", "r_mode", "-2",
                "+set", "s_useOpenAL", "0",
                "+set", "in_joystick", "1"));
        return new RtcwLaunchPlan(request.gameId, root, main, home, args);
    }

    private static boolean isInside(File child, File parent) throws IOException {
        return child.getCanonicalPath().startsWith(parent.getCanonicalPath() + File.separator);
    }
}