package com.oagin.app.engine.dhewm3;

import com.oagin.app.engine.EngineLaunchRequest;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collections;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Host-JVM integration tests for the real DOOM 3/Resurrection of Evil PK4 launch planner. */
public final class Dhewm3LaunchPlanHarness {
    private static int passed;

    public static void main(String[] args) throws Exception {
        testBaseGame();
        testResurrectionOfEvil();
        testRejectExternalMods();
        testRejectMissingBasePackage();
        testRejectMissingRoePackage();
        testRejectUnsupportedGame();
        testRejectWrongEngine();
        testRejectMalformedPk4();
        testRejectTraversalEntry();
        testRejectCaseCollision();
        testRejectPrimaryOutsideSession();
        testRejectSymlinkedPackageOutsidePrivateData();
        testRejectEmptyPk4();
        System.out.println("dhewm3 JVM launch-plan harness: " + passed + "/13 cases passed");
    }

    private static void testBaseGame() throws Exception {
        Fixture f = new Fixture();
        f.basePackages();
        Dhewm3LaunchPlan plan = f.launch("doom3", new File(f.data, "base/pak000.pk4"), null, Collections.emptyList());
        check(plan.primaryPk4.equals(new File(f.data, "base/pak000.pk4").getCanonicalFile()), "wrong DOOM 3 primary PK4");
        check(plan.arguments.contains("net_serverDedicated") && plan.arguments.contains("0"), "dedicated networking was not disabled");
        check(plan.arguments.contains("net_port") && plan.arguments.contains("0"), "network port was not disabled");
        check(plan.userDirectory.isDirectory() && new File(plan.userDirectory, "base").isDirectory(), "private writable user directories were not created");
        f.close(); passed++;
    }

    private static void testResurrectionOfEvil() throws Exception {
        Fixture f = new Fixture();
        f.basePackages();
        f.roePackages();
        File primary = new File(f.data, "d3xp/pak000.pk4");
        File base = new File(f.data, "base/pak000.pk4");
        Dhewm3LaunchPlan plan = f.launch("doom3-roe", primary, base, Collections.emptyList());
        check(plan.primaryPk4.equals(primary.getCanonicalFile()), "wrong RoE primary package");
        check(plan.baseGamePk4.equals(base.getCanonicalFile()), "wrong RoE base package reference");
        check(plan.arguments.contains("d3xp"), "RoE fs_game argument missing");
        f.close(); passed++;
    }

    private static void testRejectExternalMods() throws Exception {
        Fixture f = new Fixture(); f.basePackages();
        expectFailure(() -> f.launch("doom3", new File(f.data, "base/pak000.pk4"), null,
                Collections.singletonList(new File("unreviewed.pk4"))), "External dhewm3 mods are disabled");
        f.close(); passed++;
    }

    private static void testRejectMissingBasePackage() throws Exception {
        Fixture f = new Fixture(); f.pk4("base/pak000.pk4", "base/content.dat");
        expectFailure(() -> Dhewm3LaunchPlan.create(new EngineLaunchRequest("dhewm3", "doom3", f.data,
                new File(f.data, "base/pak000.pk4"), null, Collections.emptyList(), "test")), "Required DOOM 3 package is missing: base/pak001.pk4");
        f.close(); passed++;
    }

    private static void testRejectMissingRoePackage() throws Exception {
        Fixture f = new Fixture(); f.basePackages(); f.pk4("d3xp/pak000.pk4", "d3xp/expansion.dat");
        expectFailure(() -> Dhewm3LaunchPlan.create(new EngineLaunchRequest("dhewm3", "doom3-roe", f.data,
                new File(f.data, "d3xp/pak000.pk4"), new File(f.data, "base/pak000.pk4"), Collections.emptyList(), "test")), "Required DOOM 3 package is missing: d3xp/pak001.pk4");
        f.close(); passed++;
    }

    private static void testRejectUnsupportedGame() throws Exception {
        Fixture f = new Fixture();
        expectFailure(() -> f.launch("doom3-mod", null, null, Collections.emptyList()), "supports DOOM 3 and Resurrection of Evil only");
        f.close(); passed++;
    }

    private static void testRejectWrongEngine() throws Exception {
        Fixture f = new Fixture(); f.basePackages();
        EngineLaunchRequest request = new EngineLaunchRequest("ioquake3", "doom3", f.data,
                new File(f.data, "base/pak000.pk4"), null, Collections.emptyList(), "test");
        expectFailure(() -> Dhewm3LaunchPlan.create(request), "not assigned to dhewm3");
        f.close(); passed++;
    }

    private static void testRejectMalformedPk4() throws Exception {
        Fixture f = new Fixture(); f.basePackages();
        Files.write(new File(f.data, "base/pak003.pk4").toPath(), new byte[] {1,2,3,4,5,6,7,8});
        expectFailure(() -> f.launch("doom3", new File(f.data, "base/pak000.pk4"), null, Collections.emptyList()), "PK4 is missing, unreadable, truncated");
        f.close(); passed++;
    }

    private static void testRejectTraversalEntry() throws Exception {
        Fixture f = new Fixture(); f.basePackages(); f.pk4("base/pak004.pk4", "../outside.cfg");
        expectFailure(() -> f.launch("doom3", new File(f.data, "base/pak000.pk4"), null, Collections.emptyList()), "Unsafe path inside PK4");
        f.close(); passed++;
    }

    private static void testRejectCaseCollision() throws Exception {
        Fixture f = new Fixture(); f.basePackages(); f.pk4("base/pak005.pk4", "Textures/Wall.tga", "textures/wall.tga");
        expectFailure(() -> f.launch("doom3", new File(f.data, "base/pak000.pk4"), null, Collections.emptyList()), "Duplicate or case-colliding path inside PK4");
        f.close(); passed++;
    }

    private static void testRejectPrimaryOutsideSession() throws Exception {
        Fixture f = new Fixture(); f.basePackages();
        File outside = File.createTempFile("dhewm3-outside", ".pk4");
        try {
            EngineLaunchRequest request = new EngineLaunchRequest("dhewm3", "doom3", f.data,
                    outside, null, Collections.emptyList(), "test");
            expectFailure(() -> Dhewm3LaunchPlan.create(request), "selected primary PK4 escapes its private directory");
        } finally { outside.delete(); f.close(); }
        passed++;
    }

    private static void testRejectSymlinkedPackageOutsidePrivateData() throws Exception {
        Fixture f = new Fixture(); f.basePackages();
        File outside = File.createTempFile("dhewm3-symlink", ".pk4");
        Path target = new File(f.data, "base/pak006.pk4").toPath();
        try {
            Files.delete(target);
            Files.createSymbolicLink(target, outside.toPath());
            expectFailure(() -> f.launch("doom3", new File(f.data, "base/pak000.pk4"), null, Collections.emptyList()), "escapes its private directory");
        } finally { outside.delete(); f.close(); }
        passed++;
    }

    private static void testRejectEmptyPk4() throws Exception {
        Fixture f = new Fixture(); f.basePackages(); f.pk4("base/pak008.pk4");
        expectFailure(() -> f.launch("doom3", new File(f.data, "base/pak000.pk4"), null, Collections.emptyList()), "PK4 archive is empty");
        f.close(); passed++;
    }

    private interface Checked { void run() throws Exception; }
    private static void expectFailure(Checked checked, String expected) throws Exception {
        try { checked.run(); }
        catch (IOException e) {
            if (e.getMessage() == null || !e.getMessage().contains(expected)) throw new AssertionError("Unexpected rejection: " + e.getMessage(), e);
            return;
        }
        throw new AssertionError("Expected rejection containing: " + expected);
    }
    private static void check(boolean value, String message) { if (!value) throw new AssertionError(message); }

    private static final class Fixture {
        final File root;
        final File session;
        final File data;
        Fixture() throws IOException {
            root = Files.createTempDirectory("oagin-dhewm3-").toFile();
            session = new File(root, "session");
            data = new File(session, "game-incoming");
            if (!data.mkdirs()) throw new IOException("Cannot create private staging directory");
        }
        void basePackages() throws IOException {
            for (int i = 0; i <= 8; i++) pk4("base/pak00" + i + ".pk4", "base/file" + i + ".dat");
        }
        void roePackages() throws IOException {
            pk4("d3xp/pak000.pk4", "d3xp/expansion.dat");
            pk4("d3xp/pak001.pk4", "d3xp/expansion2.dat");
        }
        void pk4(String relative, String... entries) throws IOException {
            File target = new File(data, relative);
            File parent = target.getParentFile();
            if (!parent.mkdirs() && !parent.isDirectory()) throw new IOException("Cannot create " + parent);
            try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(target))) {
                for (String entry : entries) {
                    zip.putNextEntry(new ZipEntry(entry));
                    zip.write(new byte[] {0x44, 0x33, 0x50, 0x4b});
                    zip.closeEntry();
                }
            }
        }
        Dhewm3LaunchPlan launch(String gameId, File primary, File base, List<File> mods) throws IOException {
            return Dhewm3LaunchPlan.create(new EngineLaunchRequest("dhewm3", gameId, data, primary, base, mods, "test"));
        }
        void close() throws IOException { delete(root); }
        static void delete(File file) throws IOException {
            if (file.isDirectory() && !Files.isSymbolicLink(file.toPath())) {
                File[] children = file.listFiles();
                if (children != null) for (File child : children) delete(child);
            }
            if (Files.exists(file.toPath()) || Files.isSymbolicLink(file.toPath())) {
                if (!file.delete()) throw new IOException("Cannot delete test fixture " + file);
            }
        }
    }
}
