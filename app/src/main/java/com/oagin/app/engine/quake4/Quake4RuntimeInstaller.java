package com.oagin.app.engine.quake4;

import com.oagin.quake4.Quake4LaunchPlan;

import java.io.File;
import java.io.IOException;

/** Creates profile-private save and diagnostic locations without changing retail files. */
public final class Quake4RuntimeInstaller {
    private Quake4RuntimeInstaller() { }

    public static void prepare(Quake4LaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("Quake 4 launch plan is missing.");
        ensureDirectory(plan.userDirectory);
        ensureDirectory(new File(plan.userDirectory, "saves"));
        ensureDirectory(new File(plan.userDirectory, "logs"));
        ensureDirectory(new File(plan.userDirectory, "base"));
        ensureDirectory(new File(plan.userDirectory, "q4base"));
    }

    private static void ensureDirectory(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create private Quake 4 directory: " + directory.getName());
        }
        if (!directory.canWrite()) throw new IOException("Private Quake 4 directory is not writable: " + directory.getName());
    }
}
