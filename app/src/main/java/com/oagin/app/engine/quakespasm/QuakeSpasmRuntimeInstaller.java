package com.oagin.app.engine.quakespasm;

import java.io.File;
import java.io.IOException;

/** Creates only profile-private writable folders; original PAKs remain in the persistent staging tree. */
final class QuakeSpasmRuntimeInstaller {
    private QuakeSpasmRuntimeInstaller() { }

    static void prepare(QuakeSpasmLaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("QuakeSpasm launch plan is missing.");
        ensureWritableDirectory(plan.userDirectory);
        ensureWritableDirectory(new File(plan.userDirectory, "id1"));
        if ("quake1-hipnotic".equals(plan.gameId)) ensureWritableDirectory(new File(plan.userDirectory, "hipnotic"));
        if ("quake1-rogue".equals(plan.gameId)) ensureWritableDirectory(new File(plan.userDirectory, "rogue"));
    }

    private static void ensureWritableDirectory(File directory) throws IOException {
        File canonical = directory.getCanonicalFile();
        if (!canonical.exists() && !canonical.mkdirs() && !canonical.isDirectory()) {
            throw new IOException("Could not create QuakeSpasm user-data directory.");
        }
        if (!canonical.isDirectory() || !canonical.canWrite()) {
            throw new IOException("QuakeSpasm user-data directory is not writable.");
        }
    }
}
