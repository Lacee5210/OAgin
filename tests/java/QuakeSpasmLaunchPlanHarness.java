import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.quakespasm.QuakeSpasmLaunchPlan;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Collections;

public final class QuakeSpasmLaunchPlanHarness {
    private static int passed;

    public static void main(String[] args) throws Exception {
        File root = Files.createTempDirectory("oagin-quakespasm-test").toFile();
        try {
            testBaseGame(root);
            testHipnoticRequiresBasePak1(root);
            testHipnoticPlan(root);
            testRoguePlan(root);
            testEnabledModsRejected(root);
            testUnsafePakPathRejected(root);
            testCaseCollisionRejected(root);
            testInvalidPakSignatureRejected(root);
            testWrongEngineRejected(root);
            testBasePakSymlinkCannotEscapePrivateDirectory(root);
            System.out.println("PASS QuakeSpasm Java launch-plan harness: " + passed + "/10 cases");
        } finally {
            delete(root);
        }
    }

    private static void testBaseGame(File root) throws Exception {
        File session = session(root, "base");
        File pak0 = pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        QuakeSpasmLaunchPlan plan = QuakeSpasmLaunchPlan.create(
                new EngineLaunchRequest("quakespasm", "quake1", session, pak0, Collections.emptyList(), "base"));
        check(plan.arguments.contains("-basedir") && plan.arguments.contains("-userdir"), "base game arguments");
        check(plan.primaryPak.equals(pak0.getCanonicalFile()), "base primary PAK");
        passed++;
    }

    private static void testHipnoticRequiresBasePak1(File root) throws Exception {
        File session = session(root, "hip-missing-pak1");
        pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        File mission = pak(new File(session, "game-incoming/hipnotic/pak0.pak"), "maps/hip1m1.bsp");
        expectIOException(() -> QuakeSpasmLaunchPlan.create(new EngineLaunchRequest(
                "quakespasm", "quake1-hipnotic", session, mission,
                new File(session, "game-incoming/id1/pak0.pak"), Collections.emptyList(), "hip")));
        passed++;
    }

    private static void testHipnoticPlan(File root) throws Exception {
        File session = session(root, "hip-valid");
        File base0 = pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        pak(new File(session, "game-incoming/id1/pak1.pak"), "maps/e1m1.bsp");
        File mission = pak(new File(session, "game-incoming/hipnotic/pak0.pak"), "maps/hip1m1.bsp");
        QuakeSpasmLaunchPlan plan = QuakeSpasmLaunchPlan.create(new EngineLaunchRequest(
                "quakespasm", "quake1-hipnotic", session, mission, base0, Collections.emptyList(), "hip"));
        check(plan.arguments.contains("-hipnotic"), "Hipnotic switch");
        check(plan.basePak1 != null && plan.basePak1.isFile(), "Hipnotic requires base pak1");
        passed++;
    }

    private static void testRoguePlan(File root) throws Exception {
        File session = session(root, "rogue-valid");
        File base0 = pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        pak(new File(session, "game-incoming/id1/pak1.pak"), "maps/e1m1.bsp");
        File mission = pak(new File(session, "game-incoming/rogue/pak0.pak"), "maps/r1m1.bsp");
        QuakeSpasmLaunchPlan plan = QuakeSpasmLaunchPlan.create(new EngineLaunchRequest(
                "quakespasm", "quake1-rogue", session, mission, base0, Collections.emptyList(), "rogue"));
        check(plan.arguments.contains("-rogue"), "Rogue switch");
        passed++;
    }

    private static void testEnabledModsRejected(File root) throws Exception {
        File session = session(root, "mods");
        File pak0 = pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        expectIOException(() -> QuakeSpasmLaunchPlan.create(new EngineLaunchRequest(
                "quakespasm", "quake1", session, pak0, null, Arrays.asList(new File("mod.pak")), "mods")));
        passed++;
    }

    private static void testUnsafePakPathRejected(File root) throws Exception {
        File unsafe = new File(root, "unsafe.pak");
        writePak(unsafe, new String[]{"../outside.cfg"});
        expectIOException(() -> QuakeSpasmLaunchPlan.validatePak(unsafe));
        passed++;
    }

    private static void testCaseCollisionRejected(File root) throws Exception {
        File duplicate = new File(root, "duplicate.pak");
        writePak(duplicate, new String[]{"maps/start.bsp", "MAPS/START.BSP"});
        expectIOException(() -> QuakeSpasmLaunchPlan.validatePak(duplicate));
        passed++;
    }

    private static void testInvalidPakSignatureRejected(File root) throws Exception {
        File invalid = new File(root, "invalid.pak");
        try (FileOutputStream out = new FileOutputStream(invalid)) { out.write(new byte[80]); }
        expectIOException(() -> QuakeSpasmLaunchPlan.validatePak(invalid));
        passed++;
    }

    private static void testWrongEngineRejected(File root) throws Exception {
        File session = session(root, "wrong-engine");
        File pak0 = pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        expectIOException(() -> QuakeSpasmLaunchPlan.create(new EngineLaunchRequest(
                "fteqw", "quake1", session, pak0, Collections.emptyList(), "wrong")));
        passed++;
    }

    private static void testBasePakSymlinkCannotEscapePrivateDirectory(File root) throws Exception {
        File session = session(root, "symlink-base-pak");
        File base0 = pak(new File(session, "game-incoming/id1/pak0.pak"), "maps/start.bsp");
        File outsidePak = pak(new File(root, "outside-pak1.pak"), "maps/e1m1.bsp");
        File link = new File(session, "game-incoming/id1/pak1.pak");
        Path relativeTarget = link.toPath().getParent().relativize(outsidePak.toPath());
        Files.createSymbolicLink(link.toPath(), relativeTarget);
        File mission = pak(new File(session, "game-incoming/hipnotic/pak0.pak"), "maps/hip1m1.bsp");
        expectIOException(() -> QuakeSpasmLaunchPlan.create(new EngineLaunchRequest(
                "quakespasm", "quake1-hipnotic", session, mission, base0,
                Collections.emptyList(), "symlink")));
        passed++;
    }

    private static File session(File root, String name) throws IOException {
        File session = new File(root, name);
        if (!session.mkdirs()) throw new IOException("Could not create test session");
        return session;
    }

    private static File pak(File file, String entry) throws IOException {
        writePak(file, new String[]{entry});
        return file;
    }

    private static void writePak(File file, String[] names) throws IOException {
        File parent = file.getParentFile();
        if (parent != null && !parent.exists() && !parent.mkdirs()) throw new IOException("mkdir failed");
        int directoryLength = names.length * 64;
        try (FileOutputStream out = new FileOutputStream(file)) {
            out.write(new byte[]{'P','A','C','K'});
            writeLe(out, 12); writeLe(out, directoryLength);
            for (String name : names) {
                byte[] raw = name.getBytes(StandardCharsets.ISO_8859_1);
                byte[] field = new byte[56];
                System.arraycopy(raw, 0, field, 0, Math.min(raw.length, field.length));
                out.write(field); writeLe(out, 12); writeLe(out, 0);
            }
        }
    }

    private static void writeLe(FileOutputStream out, int value) throws IOException {
        out.write(value & 255); out.write((value >>> 8) & 255); out.write((value >>> 16) & 255); out.write((value >>> 24) & 255);
    }

    private interface IoAction { void run() throws Exception; }
    private static void expectIOException(IoAction action) throws Exception {
        try { action.run(); } catch (IOException expected) { return; }
        throw new AssertionError("Expected IOException but the operation succeeded.");
    }
    private static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError("Failed: " + label);
    }
    private static void delete(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) delete(child);
        file.delete();
    }
}
