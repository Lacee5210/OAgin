package com.oagin.app.engine.doom3bfg;

import java.io.File;
import java.io.IOException;

final class Doom3BfgRuntimeInstaller {
    private Doom3BfgRuntimeInstaller() { }

    static void prepare(Doom3BfgLaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("DOOM 3 BFG launch plan is missing.");
        ensure(plan.userDirectory);
        ensure(new File(plan.userDirectory, "base"));
        ensure(new File(plan.userDirectory, "savegames"));
        ensure(new File(plan.userDirectory, "screenshots"));
        ensure(new File(plan.userDirectory, "logs"));
    }

    private static void ensure(File directory) throws IOException {
        File canonical = directory.getCanonicalFile();
        if (!canonical.exists() && !canonical.mkdirs() && !canonical.isDirectory()) {
            throw new IOException("Could not create BFG user-data directory.");
        }
        if (!canonical.isDirectory() || !canonical.canWrite()) throw new IOException("BFG user-data directory is not writable.");
    }
}
