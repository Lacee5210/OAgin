package com.oagin.app.engine.ioquake3;

import java.io.File;
import java.io.IOException;

/** Creates profile-private writable directories used by ioquake3 configs, demos, screenshots and saves. */
final class Ioquake3RuntimeInstaller {
    private Ioquake3RuntimeInstaller() { }

    static void prepare(Ioquake3LaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("ioquake3 launch plan is missing.");
        ensureDirectory(plan.userDirectory);
        ensureDirectory(new File(plan.userDirectory, Ioquake3RuntimeSpec.gameDirectory(plan.gameId)));
        if (Ioquake3RuntimeSpec.requiresMissionPack(plan.gameId)) ensureDirectory(new File(plan.userDirectory, "missionpack"));
        ensureDirectory(new File(plan.userDirectory, "screenshots"));
        ensureDirectory(new File(plan.userDirectory, "demos"));
    }

    private static void ensureDirectory(File directory) throws IOException {
        File root = directory.getCanonicalFile();
        if (!root.exists() && !root.mkdirs() && !root.isDirectory()) throw new IOException("Could not create ioquake3 user-data directory.");
        if (!root.isDirectory() || !root.canWrite()) throw new IOException("ioquake3 user-data directory is not writable.");
    }
}
