package com.oagin.app.engine.chocolate;

import java.io.File;
import java.io.IOException;

/** Creates persistent per-profile config and save directories without deleting user progress. */
final class ChocolateDoomRuntimeInstaller {
    private ChocolateDoomRuntimeInstaller() { }

    static void prepare(ChocolateDoomLaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("Chocolate Doom launch plan is missing.");
        ensureDirectory(plan.configFile.getParentFile());
        ensureDirectory(plan.saveDirectory);
        if (plan.configFile.exists() && (!plan.configFile.isFile() || !plan.configFile.canRead() || !plan.configFile.canWrite())) {
            throw new IOException("Existing Chocolate Doom configuration file is not writable.");
        }
        if (!plan.configFile.exists() && !plan.configFile.createNewFile()) {
            throw new IOException("Could not create Chocolate Doom configuration file.");
        }
    }

    private static void ensureDirectory(File directory) throws IOException {
        if (directory == null) throw new IOException("Chocolate Doom user-data directory is invalid.");
        if (!directory.exists() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create Chocolate Doom user-data directory.");
        }
        if (!directory.isDirectory() || !directory.canWrite()) {
            throw new IOException("Chocolate Doom user-data directory is not writable.");
        }
    }
}
