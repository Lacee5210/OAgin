import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.yamagi.YamagiLaunchPlan;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Collections;

/** Host-JVM regression harness for Yamagi's private Quake II PAK launch contract. */
public final class YamagiLaunchPlanHarness {
    private static int passed;

    public static void main(String[] args) throws Exception {
        File root = Files.createTempDirectory("oagin-yamagi-launch-").toFile();
        try {
            testBaseGame(root);
            testXatrix(root);
            testRogue(root);
            testMissingBasePackageRejected(root);
            testMalformedHeaderRejected(root);
            testDirectoryBoundsRejected(root);
            testUnsafeArchivePathRejected(root);
            testCaseCollisionRejected(root);
            testOutOfRangeEntryRejected(root);
            testEnabledModsRejected(root);
            testPrimaryPackageMismatchRejected(root);
            testWrongEngineRejected(root);
            System.out.println("PASS Yamagi Java launch-plan harness: " + passed + "/12 cases");
        } finally {
            delete(root);
        }
    }

    private static void testBaseGame(File root) throws Exception {
        File session = session(root, "base");
        createBasePackages(session);
        File primary = pak(new File(session, "game-incoming/baseq2/pak0.pak"), "maps/base1.bsp");
        YamagiLaunchPlan plan = YamagiLaunchPlan.create(request("quake2", session, primary, null,
                Collections.emptyList()));
        check(plan.arguments.contains("-datadir") && plan.arguments.contains("-cfgdir"), "base data/config args");
        check(plan.primaryPak.equals(primary.getCanonicalFile()), "base primary pak");
        check(plan.basePackages.size() == 3, "all base pak files validated");
        check(!plan.arguments.contains("-game"), "base game has no mission-pack switch");
        passed++;
    }

    private static void testXatrix(File root) throws Exception {
        File session = session(root, "xatrix");
        createBasePackages(session);
        File mission = pak(new File(session, "game-incoming/xatrix/pak0.pak"), "maps/xsewer1.bsp");
        File base0 = new File(session, "game-incoming/baseq2/pak0.pak");
        YamagiLaunchPlan plan = YamagiLaunchPlan.create(request("quake2-xatrix", session, mission, base0,
                Collections.emptyList()));
        check(plan.arguments.contains("-game") && plan.arguments.contains("xatrix"), "Xatrix game switch");
        check(plan.basePak0.equals(base0.getCanonicalFile()), "Xatrix base pak reference");
        passed++;
    }

    private static void testRogue(File root) throws Exception {
        File session = session(root, "rogue");
        createBasePackages(session);
        File mission = pak(new File(session, "game-incoming/rogue/pak0.pak"), "maps/r_unit1.bsp");
        File base0 = new File(session, "game-incoming/baseq2/pak0.pak");
        YamagiLaunchPlan plan = YamagiLaunchPlan.create(request("quake2-rogue", session, mission, base0,
                Collections.emptyList()));
        check(plan.arguments.contains("-game") && plan.arguments.contains("rogue"), "Ground Zero game switch");
        passed++;
    }

    private static void testMissingBasePackageRejected(File root) throws Exception {
        File session = session(root, "missing-base");
        pak(new File(session, "game-incoming/baseq2/pak0.pak"), "maps/base1.bsp");
        pak(new File(session, "game-incoming/baseq2/pak1.pak"), "maps/base2.bsp");
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session,
                new File(session, "game-incoming/baseq2/pak0.pak"), null, Collections.emptyList())));
        passed++;
    }

    private static void testMalformedHeaderRejected(File root) throws Exception {
        File session = session(root, "bad-header");
        createBasePackages(session);
        File invalid = new File(session, "game-incoming/baseq2/pak0.pak");
        try (FileOutputStream out = new FileOutputStream(invalid)) { out.write(new byte[96]); }
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, invalid, null,
                Collections.emptyList())));
        passed++;
    }

    private static void testDirectoryBoundsRejected(File root) throws Exception {
        File session = session(root, "bad-directory");
        createBasePackages(session);
        File invalid = new File(session, "game-incoming/baseq2/pak0.pak");
        writeRawPak(invalid, new String[]{"maps/base1.bsp"}, 0xfffffff0L, 64, 12, 1);
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, invalid, null,
                Collections.emptyList())));
        passed++;
    }

    private static void testUnsafeArchivePathRejected(File root) throws Exception {
        File session = session(root, "traversal");
        createBasePackages(session);
        File invalid = new File(session, "game-incoming/baseq2/pak0.pak");
        writePak(invalid, new String[]{"../outside.cfg"});
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, invalid, null,
                Collections.emptyList())));
        passed++;
    }

    private static void testCaseCollisionRejected(File root) throws Exception {
        File session = session(root, "collision");
        createBasePackages(session);
        File invalid = new File(session, "game-incoming/baseq2/pak0.pak");
        writePak(invalid, new String[]{"maps/start.bsp", "MAPS/START.BSP"});
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, invalid, null,
                Collections.emptyList())));
        passed++;
    }

    private static void testOutOfRangeEntryRejected(File root) throws Exception {
        File session = session(root, "entry-bounds");
        createBasePackages(session);
        File invalid = new File(session, "game-incoming/baseq2/pak0.pak");
        writeRawPak(invalid, new String[]{"maps/start.bsp"}, 13, 64, 0xfffffff0L, 64);
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, invalid, null,
                Collections.emptyList())));
        passed++;
    }

    private static void testEnabledModsRejected(File root) throws Exception {
        File session = session(root, "mods");
        createBasePackages(session);
        File primary = new File(session, "game-incoming/baseq2/pak0.pak");
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, primary, null,
                Arrays.asList(new File("user-mod.pak")))));
        passed++;
    }

    private static void testPrimaryPackageMismatchRejected(File root) throws Exception {
        File session = session(root, "wrong-primary");
        createBasePackages(session);
        File alternate = pak(new File(session, "outside.pak"), "maps/elsewhere.bsp");
        expectIOException(() -> YamagiLaunchPlan.create(request("quake2", session, alternate, null,
                Collections.emptyList())));
        passed++;
    }

    private static void testWrongEngineRejected(File root) throws Exception {
        File session = session(root, "wrong-engine");
        createBasePackages(session);
        File primary = new File(session, "game-incoming/baseq2/pak0.pak");
        expectIOException(() -> YamagiLaunchPlan.create(new EngineLaunchRequest("fteqw", "quake2",
                new File(session, "game-incoming"), primary, Collections.emptyList(), "wrong-engine")));
        passed++;
    }

    private static EngineLaunchRequest request(String game, File session, File primary, File base,
                                              java.util.List<File> mods) {
        return new EngineLaunchRequest("yamagi", game, new File(session, "game-incoming"), primary, base,
                mods, "test-profile");
    }

    private static File session(File root, String name) throws IOException {
        File session = new File(root, name);
        if (!session.mkdirs()) throw new IOException("Could not create test session: " + session);
        File incoming = new File(session, "game-incoming");
        if (!incoming.mkdirs()) throw new IOException("Could not create game-incoming");
        return session;
    }

    private static void createBasePackages(File session) throws IOException {
        pak(new File(session, "game-incoming/baseq2/pak0.pak"), "maps/base1.bsp");
        pak(new File(session, "game-incoming/baseq2/pak1.pak"), "maps/base2.bsp");
        pak(new File(session, "game-incoming/baseq2/pak2.pak"), "maps/base3.bsp");
    }

    private static File pak(File file, String entry) throws IOException {
        writePak(file, new String[]{entry});
        return file;
    }

    private static void writePak(File file, String[] names) throws IOException {
        writeRawPak(file, names, 13, names.length * 64L, 12, 1);
    }

    private static void writeRawPak(File file, String[] names, long directoryOffset, long directoryLength,
                                    long entryOffset, long entrySize) throws IOException {
        File parent = file.getParentFile();
        if (parent != null && !parent.exists() && !parent.mkdirs()) throw new IOException("mkdir failed: " + parent);
        try (FileOutputStream out = new FileOutputStream(file)) {
            out.write(new byte[]{'P', 'A', 'C', 'K'});
            writeLe(out, directoryOffset);
            writeLe(out, directoryLength);
            out.write(0x41); // a one-byte payload before the normal directory at offset 13
            for (String name : names) {
                byte[] raw = name.getBytes(StandardCharsets.ISO_8859_1);
                byte[] field = new byte[56];
                System.arraycopy(raw, 0, field, 0, Math.min(raw.length, field.length));
                out.write(field);
                writeLe(out, entryOffset);
                writeLe(out, entrySize);
            }
        }
    }

    private static void writeLe(FileOutputStream out, long value) throws IOException {
        out.write((int) value & 255);
        out.write((int) (value >>> 8) & 255);
        out.write((int) (value >>> 16) & 255);
        out.write((int) (value >>> 24) & 255);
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
