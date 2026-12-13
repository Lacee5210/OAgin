package com.oagin.app.engine.yamagi;

import java.io.File;
import java.io.IOException;

/** Creates profile-private writable directories; original game archives remain staged read-only. */
public final class YamagiRuntimeInstaller {
    private YamagiRuntimeInstaller() { }

    public static void prepare(YamagiLaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("Yamagi launch plan is missing.");
        ensureDirectory(plan.userDirectory);
        ensureDirectory(new File(plan.userDirectory, "oagin-yamagi"));
        ensureDirectory(new File(plan.userDirectory, "oagin-yamagi/baseq2"));
        ensureDirectory(new File(plan.userDirectory, "oagin-yamagi/saves"));
    }

    private static void ensureDirectory(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create private Yamagi directory: " + directory.getName());
        }
        if (!directory.canWrite()) throw new IOException("Private Yamagi directory is not writable: " + directory.getName());
    }
}
