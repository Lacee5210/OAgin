package com.oagin.app.engine.serioussam;

import android.content.Context;
import android.content.res.AssetManager;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.List;

/** Copies validated GRO archives and upstream UI configuration into profile-private storage. */
final class SeriousSamRuntimeInstaller {
    private SeriousSamRuntimeInstaller() { }

    static void prepare(Context context, SeriousSamLaunchPlan plan) throws IOException {
        if (context == null || plan == null) throw new IOException("Serious Sam installer context or launch plan is missing.");
        List<File> archives = plan.gameArchives;
        for (File source : archives) copyAtomic(source, new File(plan.homeDirectory, source.getName()));
        copyAssetTree(context.getAssets(), "serioussam/Menu", new File(plan.homeDirectory, "Scripts/Menu"));
        copyAssetTree(context.getAssets(), "serioussam/NetSettings", new File(plan.homeDirectory, "Scripts/NetSettings"));
        File saveDir = new File(plan.homeDirectory, "Savegames").getCanonicalFile();
        requireInside(plan.homeDirectory, saveDir);
        if (!saveDir.exists() && !saveDir.mkdirs() && !saveDir.isDirectory()) throw new IOException("Could not create Serious Sam save-game directory.");
    }

    private static void copyAssetTree(AssetManager assets, String assetPath, File destination) throws IOException {
        String[] children = assets.list(assetPath);
        if (children == null) return;
        if (!destination.exists() && !destination.mkdirs() && !destination.isDirectory()) throw new IOException("Could not create Serious Sam asset directory.");
        for (String child : children) {
            File target = new File(destination, child).getCanonicalFile();
            requireInside(destination, target);
            String source = assetPath + "/" + child;
            String[] nested = assets.list(source);
            if (nested != null && nested.length > 0) {
                copyAssetTree(assets, source, target);
            } else {
                try (InputStream input = assets.open(source); FileOutputStream output = new FileOutputStream(target)) {
                    byte[] buffer = new byte[32 * 1024];
                    int count;
                    while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
                    output.getFD().sync();
                }
            }
        }
    }

    private static void copyAtomic(File source, File destination) throws IOException {
        if (source == null || !source.isFile() || source.length() < 22) throw new IOException("Serious Sam GRO archive is missing.");
        File parent = destination.getParentFile().getCanonicalFile();
        if (!parent.isDirectory() && !parent.mkdirs() && !parent.isDirectory()) throw new IOException("Could not create Serious Sam home directory.");
        File target = destination.getCanonicalFile();
        requireInside(parent, target);
        File temporary = new File(parent, target.getName() + ".part");
        if (temporary.exists() && !temporary.delete()) throw new IOException("Could not remove stale Serious Sam import file.");
        try (FileInputStream input = new FileInputStream(source); FileOutputStream output = new FileOutputStream(temporary)) {
            byte[] buffer = new byte[128 * 1024];
            long copied = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                copied += count;
                if (copied > 0xffffffffL) throw new IOException("Serious Sam GRO exceeds the supported 4 GiB limit.");
                output.write(buffer, 0, count);
            }
            output.getFD().sync();
        } catch (IOException failure) {
            temporary.delete();
            throw failure;
        }
        if (target.exists() && !target.delete()) { temporary.delete(); throw new IOException("Could not replace existing Serious Sam package."); }
        if (!temporary.renameTo(target)) { temporary.delete(); throw new IOException("Could not finalize Serious Sam package import."); }
    }

    private static void requireInside(File root, File candidate) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        if (!candidate.getCanonicalPath().startsWith(prefix)) throw new IOException("Serious Sam asset path escaped its private directory.");
    }
}
