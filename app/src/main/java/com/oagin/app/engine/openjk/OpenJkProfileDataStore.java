package com.oagin.app.engine.openjk;

import java.io.File;
import java.io.IOException;

/**
 * Resolves the persistent, profile-private OpenJK data layout.
 *
 * The base directory is never deleted or refreshed here. The caller imports
 * game data only when base/ did not exist before this method was called.
 */
public final class OpenJkProfileDataStore {
    private OpenJkProfileDataStore() { }

    public static final class Layout {
        public final File sessionDirectory;
        public final File gameRootDirectory;
        public final File baseDirectory;
        public final boolean gameRootDirectoryExisted;
        public final boolean baseDirectoryExisted;

        private Layout(File sessionDirectory, File gameRootDirectory, File baseDirectory,
                       boolean gameRootDirectoryExisted, boolean baseDirectoryExisted) {
            this.sessionDirectory = sessionDirectory;
            this.gameRootDirectory = gameRootDirectory;
            this.baseDirectory = baseDirectory;
            this.gameRootDirectoryExisted = gameRootDirectoryExisted;
            this.baseDirectoryExisted = baseDirectoryExisted;
        }
    }

    /**
     * Creates game-incoming/base/ when missing and returns which directories
     * existed before this call. Existing base/ content is never modified.
     */
    public static Layout resolve(File profileSession) throws IOException {
        if (profileSession == null) throw new IOException("The private OpenJK profile directory is missing.");
        File session = profileSession.getCanonicalFile();
        if (!session.isDirectory()) throw new IOException("The private OpenJK profile directory is not available.");

        File rootCandidate = new File(session, "game-incoming");
        boolean rootExisted = rootCandidate.exists();
        File root = rootCandidate.getCanonicalFile();
        requireDirectChild(root, session, "game-incoming");
        if (!root.exists() && !root.mkdirs()) {
            throw new IOException("Could not create the private OpenJK game-incoming directory.");
        }
        if (!root.isDirectory()) throw new IOException("The private OpenJK game-incoming path is not a directory.");

        File baseCandidate = new File(root, "base");
        boolean baseExisted = baseCandidate.exists();
        File base = baseCandidate.getCanonicalFile();
        requireDirectChild(base, root, "base");
        if (!base.exists() && !base.mkdirs()) {
            throw new IOException("Could not create the private OpenJK base/ directory.");
        }
        if (!base.isDirectory()) throw new IOException("The private OpenJK base path is not a directory.");

        return new Layout(session, root, base, rootExisted, baseExisted);
    }

    /** Removes only empty directories created for a failed first import; existing data is never removed. */
    public static void removeEmptyCreatedDirectories(Layout layout) throws IOException {
        if (layout == null) return;
        File session = layout.sessionDirectory.getCanonicalFile();
        File root = layout.gameRootDirectory.getCanonicalFile();
        File base = layout.baseDirectory.getCanonicalFile();
        requireDirectChild(root, session, "game-incoming");
        requireDirectChild(base, root, "base");

        if (!layout.baseDirectoryExisted && base.isDirectory()) {
            String[] children = base.list();
            if (children != null && children.length == 0 && !base.delete()) {
                throw new IOException("Could not remove the empty base/ directory from a failed first import.");
            }
        }
        if (!layout.gameRootDirectoryExisted && root.isDirectory()) {
            String[] children = root.list();
            if (children != null && children.length == 0 && !root.delete()) {
                throw new IOException("Could not remove the empty game-incoming/ directory from a failed first import.");
            }
        }
    }

    private static void requireDirectChild(File child, File parent, String label) throws IOException {
        File canonicalParent = parent.getCanonicalFile();
        File canonicalChild = child.getCanonicalFile();
        if (canonicalChild.getParentFile() == null
                || !canonicalParent.equals(canonicalChild.getParentFile().getCanonicalFile())
                || !label.equals(canonicalChild.getName())) {
            throw new IOException("Unsafe OpenJK profile directory rejected: " + label);
        }
    }
}
