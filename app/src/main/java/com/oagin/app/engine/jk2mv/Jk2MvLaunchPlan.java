package com.oagin.app.engine.jk2mv;

import android.content.Context;

import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.openjk.OpenJkLaunchPlan;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Validates and stages a complete Jedi Outcast 1.02/1.03/1.04 multiplayer launch. */
public final class Jk2MvLaunchPlan {
    public final String gameId;
    public final File gameRoot;
    public final File baseDirectory;
    public final File primaryPackage;
    public final File homeDirectory;
    public final List<String> arguments;

    private Jk2MvLaunchPlan(File gameRoot, File baseDirectory, File primaryPackage,
                            File homeDirectory, List<String> arguments) {
        this.gameId = Jk2MvRuntimeSpec.GAME_ID;
        this.gameRoot = gameRoot;
        this.baseDirectory = baseDirectory;
        this.primaryPackage = primaryPackage;
        this.homeDirectory = homeDirectory;
        this.arguments = Collections.unmodifiableList(new ArrayList<>(arguments));
    }

    public static Jk2MvLaunchPlan create(Context context, EngineLaunchRequest request) throws IOException {
        if (request == null || !Jk2MvRuntimeSpec.ENGINE_ID.equals(request.engineId)
                || !Jk2MvRuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new IOException("The launch request is not assigned to Jedi Outcast Multiplayer.");
        }
        if (request.gameDirectory == null || !request.gameDirectory.isDirectory()
                || !"game-incoming".equals(request.gameDirectory.getName())) {
            throw new IOException("JK2MV game data must be staged inside the private game-incoming directory.");
        }
        if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
            throw new IOException("JK2MV add-ons remain disabled until its Android fs_game bridge is verified.");
        }
        File root = request.gameDirectory.getCanonicalFile();
        File base = new File(root, "base").getCanonicalFile();
        if (!base.getParentFile().equals(root) || !base.isDirectory()) {
            throw new IOException("The private Jedi Outcast base/ directory is missing or invalid.");
        }
        Jk2MvRuntimeStatus status = Jk2MvRuntimeStatus.inspect(context);
        if (!status.ready) {
            throw new IOException(status.blockers.isEmpty() ? status.summary() : status.blockers.get(0));
        }
        Jk2MvRuntimeInstaller.install(context, base, status.runtimeAssetSha256);

        File primary = new File(base, "assets0.pk3").getCanonicalFile();
        for (String name : Jk2MvRuntimeSpec.REQUIRED_GAME_ASSETS) {
            File asset = new File(base, name).getCanonicalFile();
            if (!asset.getParentFile().equals(base) || !asset.isFile() || !asset.canRead() || asset.length() < 22) {
                throw new IOException("Jedi Outcast Multiplayer requires a readable base/" + name + ".");
            }
            OpenJkLaunchPlan.validatePk3(asset);
        }
        if (request.primaryDataFile != null && !request.primaryDataFile.getCanonicalFile().equals(primary)) {
            throw new IOException("The selected JK2MV primary package must be base/assets0.pk3.");
        }

        File session = root.getParentFile();
        if (session == null || !session.isDirectory()) throw new IOException("JK2MV profile session directory is missing.");
        File home = new File(session, "jk2mv-home/" + Jk2MvRuntimeSpec.GAME_ID).getCanonicalFile();
        if (!home.toPath().startsWith(session.toPath())) {
            throw new IOException("JK2MV home directory escapes the private profile session.");
        }
        if (!home.exists() && !home.mkdirs()) throw new IOException("Could not create the JK2MV save/config directory.");
        if (!home.isDirectory()) throw new IOException("JK2MV save/config path is not a directory.");

        List<String> args = new ArrayList<>();
        Collections.addAll(args,
                "+set", "fs_basepath", root.getAbsolutePath(),
                "+set", "fs_homepath", home.getAbsolutePath(),
                "+set", "fs_game", "base");
        return new Jk2MvLaunchPlan(root, base, primary, home, args);
    }
}
