package com.oagin.app.engine.dhewm3;

import java.io.File;
import java.io.IOException;

/** Creates only app-private writable directories; commercial PK4 data is never copied into the APK. */
final class Dhewm3RuntimeInstaller {
    private Dhewm3RuntimeInstaller() { }

    static void prepare(Dhewm3LaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("dhewm3 launch plan is missing.");
        ensure(plan.userDirectory);
        ensure(new File(plan.userDirectory, "base"));
        ensure(new File(plan.userDirectory, "savegames"));
        ensure(new File(plan.userDirectory, "screenshots"));
        if (Dhewm3RuntimeSpec.requiresRoe(plan.gameId)) ensure(new File(plan.userDirectory, "d3xp"));
    }

    private static void ensure(File directory) throws IOException {
        File root = directory.getCanonicalFile();
        if (!root.exists() && !root.mkdirs() && !root.isDirectory()) throw new IOException("Could not create dhewm3 user-data directory.");
        if (!root.isDirectory() || !root.canWrite()) throw new IOException("dhewm3 user-data directory is not writable.");
    }
}
