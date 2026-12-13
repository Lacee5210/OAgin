package com.oagin.app.engine.serioussam;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** JVM-only integration checks for the real GRO launch planner (no Android SDK required). */
public final class SeriousSamLaunchPlanHarness {
    private interface CheckedAction { void run() throws Exception; }

    private static void expectIOException(String label, CheckedAction action) throws Exception {
        try {
            action.run();
            throw new AssertionError(label + " was incorrectly accepted");
        } catch (IOException expected) {
            System.out.println("PASS " + label + " rejected: " + expected.getMessage());
        }
    }

    private static File createSession(boolean includeLast, String mainEntry, boolean duplicate) throws Exception {
        File root = Files.createTempDirectory("oagin-serioussam-gro-").toFile();
        File incoming = new File(root, "game-incoming");
        if (!incoming.mkdirs()) throw new IOException("Could not create test staging directory");
        List<String> files = new ArrayList<>(SeriousSamRuntimeSpec.REQUIRED_GAME_FILES);
        if (!includeLast) files.remove(files.size() - 1);
        for (String name : files) {
            File archive = new File(incoming, name);
            try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(archive))) {
                if ("SE1_00.gro".equals(name)) {
                    zip.putNextEntry(new ZipEntry(mainEntry));
                    zip.write(new byte[] {1, 2, 3});
                    zip.closeEntry();
                    if (duplicate) {
                        zip.putNextEntry(new ZipEntry("data/boot.dat"));
                        zip.write(new byte[] {4});
                        zip.closeEntry();
                    }
                } else {
                    zip.putNextEntry(new ZipEntry("metadata/readme.txt"));
                    zip.write(new byte[] {9});
                    zip.closeEntry();
                }
            }
        }
        return root;
    }

    private static EngineLaunchRequest request(File root, List<File> mods, File primary) {
        File selectedPrimary = primary == null ? new File(new File(root, "game-incoming"), "SE1_00.gro") : primary;
        return new EngineLaunchRequest("serioussam", "serioussam-se2", root, selectedPrimary, mods, "JVM test");
    }

    private static void deleteTree(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) deleteTree(child);
        file.delete();
    }

    public static void main(String[] args) throws Exception {
        File valid = createSession(true, "Data/Boot/Init.dat", false);
        try {
            SeriousSamLaunchPlan plan = SeriousSamLaunchPlan.create(request(valid, Collections.emptyList(), null));
            if (plan.gameArchives.size() != 8 || !plan.homeDirectory.isDirectory()) {
                throw new AssertionError("Valid eight-GRO install was not planned correctly");
            }
            System.out.println("PASS valid eight-GRO installation accepted and private home created");
        } finally { deleteTree(valid); }

        File missing = createSession(false, "Data/Boot/Init.dat", false);
        try { expectIOException("missing eighth GRO", () -> SeriousSamLaunchPlan.create(request(missing, Collections.emptyList(), null))); }
        finally { deleteTree(missing); }

        File traversal = createSession(true, "../escape.dat", false);
        try { expectIOException("GRO path traversal", () -> SeriousSamLaunchPlan.create(request(traversal, Collections.emptyList(), null))); }
        finally { deleteTree(traversal); }

        File duplicate = createSession(true, "Data/boot.dat", true);
        try { expectIOException("case-colliding duplicate entry", () -> SeriousSamLaunchPlan.create(request(duplicate, Collections.emptyList(), null))); }
        finally { deleteTree(duplicate); }

        File mods = createSession(true, "Data/Boot/Init.dat", false);
        try { expectIOException("enabled external mods", () -> SeriousSamLaunchPlan.create(request(mods,
                Collections.singletonList(new File("external-mod.gro")), null))); }
        finally { deleteTree(mods); }

        File wrongPrimary = createSession(true, "Data/Boot/Init.dat", false);
        try { expectIOException("wrong primary GRO path", () -> SeriousSamLaunchPlan.create(request(wrongPrimary,
                Collections.emptyList(), new File(wrongPrimary, "wrong.gro")))); }
        finally { deleteTree(wrongPrimary); }

        File badZip = createSession(true, "Data/Boot/Init.dat", false);
        try {
            File target = new File(new File(badZip, "game-incoming"), "1_07_tools.gro");
            try (FileOutputStream output = new FileOutputStream(target)) { output.write(new byte[] {1, 2, 3, 4}); }
            expectIOException("invalid GRO/ZIP central directory", () -> SeriousSamLaunchPlan.create(request(badZip, Collections.emptyList(), null)));
        } finally { deleteTree(badZip); }
    }
}
