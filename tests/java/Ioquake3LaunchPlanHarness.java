import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.ioquake3.Ioquake3LaunchPlan;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Host-JVM integration tests for the real ioquake3 launch planner and PK3 validator. */
public final class Ioquake3LaunchPlanHarness {
    private static int passed;
    private static final String[] BASE_VMS = {"vm/cgame.qvm", "vm/ui.qvm", "vm/qagame.qvm"};

    public static void main(String[] args) throws Exception {
        testQuake3Launch();
        testTeamArenaLaunch();
        testOpenArenaLaunch();
        testRejectExternalMods();
        testRejectMissingPrimary();
        testRejectMissionPackWithoutBaseGame();
        testRejectTraversalEntry();
        testRejectCaseCollidingEntries();
        testRejectMalformedPk3();
        testRejectPrimaryOutsideSession();
        System.out.println("ioquake3 JVM launch-plan harness: " + passed + "/10 cases passed");
    }

    private static void testQuake3Launch() throws Exception {
        Fixture f = new Fixture("quake3");
        f.pk3("baseq3/pak0.pk3", BASE_VMS);
        Ioquake3LaunchPlan p = f.launch(null, Collections.emptyList());
        check(p.primaryPk3.isFile(), "Quake III pak0 was not selected");
        check(p.baseGamePk3 == null, "Quake III unexpectedly has a secondary base package");
        check(p.arguments.contains("baseq3"), "Quake III baseq3 argument missing");
        check(hasPair(p.arguments, "com_basegame", "baseq3"), "Quake III standalone base selection missing");
        check(hasPair(p.arguments, "com_hunkMegs", "256"), "Quake III hunk memory setting missing");
        check(hasPair(p.arguments, "logfile", "2"), "Quake III startup log is not enabled");
        check(p.arguments.contains("1"), "GLES preference missing");
        f.close(); passed++;
    }

    private static void testTeamArenaLaunch() throws Exception {
        Fixture f = new Fixture("quake3-team-arena");
        f.pk3("baseq3/pak0.pk3", BASE_VMS);
        f.pk3("missionpack/pak0.pk3", "vm/qagame.qvm");
        Ioquake3LaunchPlan p = f.launch(new File(f.data, "baseq3/pak0.pk3"), Collections.emptyList());
        check(p.baseGamePk3 != null && p.baseGamePk3.isFile(), "Team Arena base package missing");
        check(p.arguments.contains("missionpack"), "Team Arena missionpack argument missing");
        check(hasPair(p.arguments, "com_basegame", "baseq3"), "Team Arena base game selection missing");
        f.close(); passed++;
    }

    private static void testOpenArenaLaunch() throws Exception {
        Fixture f = new Fixture("openarena");
        f.pk3("baseoa/pak0.pk3", BASE_VMS);
        Ioquake3LaunchPlan p = f.launch(null, Collections.emptyList());
        check(p.arguments.contains("baseoa"), "OpenArena baseoa argument missing");
        check(hasPair(p.arguments, "com_basegame", "baseoa"), "OpenArena standalone com_basegame selection missing");
        check(hasPair(p.arguments, "fs_basegame", "baseoa"), "OpenArena fs_basegame selection missing");
        check(hasPair(p.arguments, "com_protocol", "71"), "OpenArena protocol 71 is missing");
        check(hasPair(p.arguments, "com_legacyProtocol", "71"), "OpenArena legacy protocol 71 is missing");
        check(hasPair(p.arguments, "com_hunkMegs", "256"), "OpenArena hunk memory setting missing");
        check(hasPair(p.arguments, "com_zoneMegs", "64"), "OpenArena zone memory setting missing");
        check(hasPair(p.arguments, "com_soundMegs", "32"), "OpenArena sound memory setting missing");
        check(hasPair(p.arguments, "logfile", "2"), "OpenArena console logging is not enabled");
        check(p.primaryPk3.getParentFile().getName().equals("baseoa"), "OpenArena primary package resolved incorrectly");
        f.close(); passed++;
    }

    private static void testRejectExternalMods() throws Exception {
        Fixture f = new Fixture("quake3");
        f.pk3("baseq3/pak0.pk3", BASE_VMS);
        expectFailure(() -> f.launch(null, Collections.singletonList(new File("mod.pk3"))), "External ioquake3 profile mods are disabled");
        f.close(); passed++;
    }

    private static void testRejectMissingPrimary() throws Exception {
        Fixture f = new Fixture("quake3");
        f.directory("baseq3");
        expectFailure(() -> f.launch(null, Collections.emptyList()), "Required ioquake3 package is missing");
        f.close(); passed++;
    }

    private static void testRejectMissionPackWithoutBaseGame() throws Exception {
        Fixture f = new Fixture("quake3-team-arena");
        f.pk3("missionpack/pak0.pk3", "vm/qagame.qvm");
        expectFailure(() -> f.launch(null, Collections.emptyList()), "Required ioquake3 package is missing: baseq3/pak0.pk3");
        f.close(); passed++;
    }

    private static void testRejectTraversalEntry() throws Exception {
        Fixture f = new Fixture("quake3");
        f.pk3("baseq3/pak0.pk3", append(BASE_VMS, "../outside.cfg"));
        expectFailure(() -> f.launch(null, Collections.emptyList()), "Unsafe path in PK3");
        f.close(); passed++;
    }

    private static void testRejectCaseCollidingEntries() throws Exception {
        Fixture f = new Fixture("quake3");
        f.pk3("baseq3/pak0.pk3", append(BASE_VMS, "Textures/Wall.tga", "textures/wall.tga"));
        expectFailure(() -> f.launch(null, Collections.emptyList()), "Duplicate or case-colliding PK3 entry");
        f.close(); passed++;
    }

    private static void testRejectMalformedPk3() throws Exception {
        Fixture f = new Fixture("quake3");
        File data = f.directory("baseq3");
        File bad = new File(data, "pak0.pk3");
        Files.write(bad.toPath(), new byte[] {1, 2, 3, 4, 5, 6, 7, 8});
        expectFailure(() -> f.launch(null, Collections.emptyList()), "PK3 archive is missing, unreadable or truncated");
        f.close(); passed++;
    }

    private static void testRejectPrimaryOutsideSession() throws Exception {
        Fixture f = new Fixture("quake3");
        f.pk3("baseq3/pak0.pk3", BASE_VMS);
        File outside = File.createTempFile("ioq3-outside", ".pk3");
        try {
            EngineLaunchRequest request = new EngineLaunchRequest("ioquake3", "quake3", f.data,
                    outside, null, Collections.emptyList(), "test");
            expectFailure(() -> Ioquake3LaunchPlan.create(request), "selected primary PK3 escapes the private ioquake3 directory");
        } finally { outside.delete(); f.close(); }
        passed++;
    }

    private interface Checked { void run() throws Exception; }
    private static void expectFailure(Checked action, String message) throws Exception {
        try { action.run(); } catch (IOException expected) {
            if (!expected.getMessage().contains(message)) throw new AssertionError("Unexpected error: " + expected.getMessage(), expected);
            return;
        }
        throw new AssertionError("Expected launch planner to reject invalid input: " + message);
    }

    private static String[] append(String[] first, String... rest) {
        List<String> all = new ArrayList<>(Arrays.asList(first)); all.addAll(Arrays.asList(rest));
        return all.toArray(new String[0]);
    }

    private static boolean hasPair(List<String> arguments, String name, String value) {
        for (int i = 0; i + 2 < arguments.size(); i++) {
            if ("+set".equals(arguments.get(i)) && name.equals(arguments.get(i + 1))
                    && value.equals(arguments.get(i + 2))) return true;
        }
        return false;
    }

    private static void check(boolean value, String message) { if (!value) throw new AssertionError(message); }

    private static final class Fixture {
        final File root;
        final File data;
        final String game;
        Fixture(String gameId) throws IOException {
            root = Files.createTempDirectory("oagin-ioq3-" + gameId).toFile();
            data = new File(root, "game-incoming");
            if (!data.mkdirs()) throw new IOException("Cannot create fixture game directory");
            game = gameId;
        }
        File directory(String relative) throws IOException {
            File folder = new File(data, relative);
            if (!folder.mkdirs() && !folder.isDirectory()) throw new IOException("Cannot create " + relative);
            return folder;
        }
        void pk3(String relative, String... entries) throws IOException {
            File target = new File(data, relative);
            File parent = target.getParentFile();
            if (!parent.mkdirs() && !parent.isDirectory()) throw new IOException("Cannot create PK3 parent");
            try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(target))) {
                for (String name : entries) {
                    zip.putNextEntry(new ZipEntry(name));
                    zip.write(new byte[] {0x51, 0x56, 0x4d});
                    zip.closeEntry();
                }
            }
        }
        Ioquake3LaunchPlan launch(File baseGame, List<File> mods) throws IOException {
            String dir = game.equals("openarena") ? "baseoa" : game.equals("quake3-team-arena") ? "missionpack" : "baseq3";
            File primary = new File(data, dir + "/pak0.pk3");
            if (baseGame == null && game.equals("quake3-team-arena") && new File(data, "baseq3/pak0.pk3").isFile()) {
                baseGame = new File(data, "baseq3/pak0.pk3");
            }
            EngineLaunchRequest request = new EngineLaunchRequest("ioquake3", game, data, primary, baseGame, mods, "test");
            return Ioquake3LaunchPlan.create(request);
        }
        void close() throws IOException { delete(root); }
        static void delete(File file) throws IOException {
            if (file.isDirectory()) {
                File[] children = file.listFiles();
                if (children != null) for (File child : children) delete(child);
            }
            if (file.exists() && !file.delete()) throw new IOException("Could not remove test fixture " + file);
        }
    }
}
