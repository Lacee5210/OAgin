package com.oagin.app.engine.openjk;

import com.oagin.openjk.diagnostics.OpenJkProcessLog;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

public class OpenJkProcessLogTest {
    @Rule public TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test public void appendsTimestampedEventsAndSanitizesMultilineValues() throws Exception {
        File gameRoot = temporaryFolder.newFolder("game-incoming");
        File log = OpenJkProcessLog.inGameRoot(gameRoot);

        assertTrue(OpenJkProcessLog.write(log, "INFO", "scan.begin", "first event"));
        assertTrue(OpenJkProcessLog.write(log, "WARN", "scan.warning", "line one\nline two\rline three"));

        String content = new String(Files.readAllBytes(log.toPath()), StandardCharsets.UTF_8);
        assertTrue(content.contains("INFO scan.begin: first event"));
        assertTrue(content.contains("WARN scan.warning: line one line two line three"));
        assertTrue(content.matches("(?s).*\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\.\\d{3}.*"));
        assertEquals(new File(gameRoot, OpenJkProcessLog.FILE_NAME).getCanonicalFile(), log.getCanonicalFile());
    }

    @Test public void includesThrowableStackTrace() throws Exception {
        File log = new File(temporaryFolder.newFolder("game-root"), OpenJkProcessLog.FILE_NAME);
        IllegalStateException failure = new IllegalStateException("simulated launch failure");

        assertTrue(OpenJkProcessLog.write(log, "ERROR", "launch.failed", failure.getMessage(), failure));
        String content = new String(Files.readAllBytes(log.toPath()), StandardCharsets.UTF_8);

        assertTrue(content.contains("ERROR launch.failed: simulated launch failure"));
        assertTrue(content.contains("java.lang.IllegalStateException: simulated launch failure"));
        assertTrue(content.contains("OpenJkProcessLogTest"));
    }

    @Test public void rotatesCurrentLogBeforeItExceedsConfiguredLimit() throws Exception {
        File log = new File(temporaryFolder.newFolder("rotation"), OpenJkProcessLog.FILE_NAME);
        byte[] previousBytes = new byte[(int) OpenJkProcessLog.MAX_LOG_BYTES];
        java.util.Arrays.fill(previousBytes, (byte) 'x');
        Files.write(log.toPath(), previousBytes);

        assertTrue(OpenJkProcessLog.write(log, "INFO", "rotation.test", "new record"));
        File rotated = new File(log.getParentFile(), log.getName() + ".1");

        assertTrue(rotated.isFile());
        assertEquals(OpenJkProcessLog.MAX_LOG_BYTES, rotated.length());
        String current = new String(Files.readAllBytes(log.toPath()), StandardCharsets.UTF_8);
        assertTrue(current.contains("INFO rotation.test: new record"));
        assertTrue(log.length() < OpenJkProcessLog.MAX_LOG_BYTES);
    }

    @Test public void serializesConcurrentWritersWithoutLosingRecords() throws Exception {
        File log = new File(temporaryFolder.newFolder("concurrent"), OpenJkProcessLog.FILE_NAME);
        int workers = 8;
        int eventsPerWorker = 25;
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(workers);
        List<Throwable> failures = new ArrayList<>();

        for (int worker = 0; worker < workers; worker++) {
            final int workerId = worker;
            Thread thread = new Thread(() -> {
                try {
                    assertTrue(start.await(5, TimeUnit.SECONDS));
                    for (int event = 0; event < eventsPerWorker; event++) {
                        if (!OpenJkProcessLog.write(log, "INFO", "worker." + workerId,
                                "event=" + event)) {
                            throw new AssertionError("A log append failed.");
                        }
                    }
                } catch (Throwable failure) {
                    synchronized (failures) { failures.add(failure); }
                } finally {
                    finished.countDown();
                }
            }, "log-test-" + worker);
            thread.start();
        }

        start.countDown();
        assertTrue("Concurrent log writers did not finish.", finished.await(20, TimeUnit.SECONDS));
        assertTrue("Concurrent writer failure: " + failures, failures.isEmpty());

        String content = new String(Files.readAllBytes(log.toPath()), StandardCharsets.UTF_8);
        int records = 0;
        for (String line : content.split("\\n")) {
            if (line.contains("event=")) records++;
        }
        assertEquals(workers * eventsPerWorker, records);
    }

    @Test public void readsCurrentAndRotatedLogsUnderOneSharedSnapshotLock() throws Exception {
        File root = temporaryFolder.newFolder("snapshot");
        File current = new File(root, OpenJkProcessLog.FILE_NAME);
        File rotated = new File(root, OpenJkProcessLog.FILE_NAME + ".1");
        Files.write(current.toPath(), "current process event\\n".getBytes(StandardCharsets.UTF_8));
        Files.write(rotated.toPath(), "previous process event\\n".getBytes(StandardCharsets.UTF_8));

        String snapshot = OpenJkProcessLog.readSnapshot(current, rotated, OpenJkProcessLog.MAX_LOG_BYTES);

        assertTrue(snapshot.contains("Previous OAgin process log"));
        assertTrue(snapshot.contains("previous process event"));
        assertTrue(snapshot.contains("Current OAgin process log"));
        assertTrue(snapshot.contains("current process event"));
        assertTrue(root.listFiles(file -> file.getName().equals(OpenJkProcessLog.FILE_NAME + ".lock")).length == 1);
    }

    @Test public void rejectsNullDestinationWithoutThrowing() {
        assertFalse(OpenJkProcessLog.write(null, "INFO", "test", "no destination"));
        assertNotNull(OpenJkProcessLog.FILE_NAME);
    }
}
