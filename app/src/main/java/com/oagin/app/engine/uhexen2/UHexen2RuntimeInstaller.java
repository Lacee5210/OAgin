package com.oagin.app.engine.uhexen2;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Copies only already validated game PAKs into the per-profile engine data root. */
final class UHexen2RuntimeInstaller {
    private static final long MAX_PAK_BYTES = 0xffffffffL;
    private UHexen2RuntimeInstaller() { }

    static void prepare(UHexen2LaunchPlan plan) throws IOException {
        if (plan == null) throw new IOException("uHexen2 launch plan is missing.");
        File data1 = ensureDirectory(new File(plan.dataDirectory, "data1"));
        copyAtomic(plan.pak0, new File(data1, "pak0.pak"));
        copyAtomic(plan.pak1, new File(data1, "pak1.pak"));
        if (plan.portalsPak3 != null) {
            File portals = ensureDirectory(new File(plan.dataDirectory, "portals"));
            copyAtomic(plan.portalsPak3, new File(portals, "pak3.pak"));
        }
        File userData = ensureDirectory(new File(plan.userDirectory, "data1"));
        if (!userData.canWrite()) throw new IOException("uHexen2 save/config data directory is not writable.");
        if (plan.portalsPak3 != null) ensureDirectory(new File(plan.userDirectory, "portals"));
    }

    private static File ensureDirectory(File directory) throws IOException {
        if (directory == null) throw new IOException("Invalid uHexen2 directory.");
        if (!directory.exists() && !directory.mkdirs() && !directory.isDirectory()) throw new IOException("Could not create uHexen2 directory.");
        if (!directory.isDirectory() || !directory.canWrite()) throw new IOException("uHexen2 directory is not writable.");
        return directory.getCanonicalFile();
    }

    private static void copyAtomic(File source, File destination) throws IOException {
        if (source == null || !source.isFile() || source.length() < 12 || source.length() > MAX_PAK_BYTES) {
            throw new IOException("uHexen2 source PAK is missing or exceeds the supported size.");
        }
        File parent = ensureDirectory(destination.getParentFile());
        File target = destination.getCanonicalFile();
        if (!target.getParentFile().equals(parent)) throw new IOException("uHexen2 target path escaped its data directory.");
        File temporary = new File(parent, destination.getName() + ".part");
        if (temporary.exists() && !temporary.delete()) throw new IOException("Could not remove stale uHexen2 import file.");
        try (FileInputStream input = new FileInputStream(source); FileOutputStream output = new FileOutputStream(temporary)) {
            byte[] buffer = new byte[64 * 1024];
            long copied = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                copied += count;
                if (copied > MAX_PAK_BYTES) throw new IOException("uHexen2 PAK exceeds the supported 32-bit archive size.");
                output.write(buffer, 0, count);
            }
            output.getFD().sync();
        } catch (IOException failure) {
            temporary.delete();
            throw failure;
        }
        if (destination.exists() && !destination.delete()) {
            temporary.delete();
            throw new IOException("Could not replace the existing uHexen2 data package.");
        }
        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IOException("Could not finalize the imported uHexen2 data package.");
        }
    }
}
