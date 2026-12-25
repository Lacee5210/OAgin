package com.oagin.quake4;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

/** Tests safe one-file quarantine for a previous failed openQ4 display transaction. */
public final class Quake4SettingsRecoveryTest {
    @Rule
    public final TemporaryFolder temporaryFolder = new TemporaryFolder();

    private File userDirectory() throws IOException {
        File user = temporaryFolder.newFolder("user-data");
        File base = new File(user, "baseoq4");
        File logs = new File(base, "logs");
        assertTrue(logs.mkdirs());
        return user;
    }

    private File recoveryFile(File user) throws IOException {
        File recovery = new File(new File(user, "baseoq4"), "ui-settings-recovery.dat");
        Files.write(recovery.toPath(), "failed transaction bytes".getBytes(StandardCharsets.UTF_8));
        return recovery;
    }

    private File engineLog(File user, String text) throws IOException {
        File log = new File(new File(new File(user, "baseoq4"), "logs"), "openq4.log");
        Files.write(log.toPath(), text.getBytes(StandardCharsets.UTF_8));
        return log;
    }

    @Test
    public void archivesOnlyTheFailedRecoveryJournalAndPreservesSavedSettings() throws Exception {
        File user = userDirectory();
        File recovery = recoveryFile(user);
        File savedConfig = new File(new File(user, "baseoq4"), "q4config.cfg");
        Files.write(savedConfig.toPath(), "last saved settings".getBytes(StandardCharsets.UTF_8));
        engineLog(user, "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "renderer startup complete\n"
                + "FATAL: Settings display recovery failed: Actual display policy differs.\n"
                + "idRenderSystem::Shutdown()\n");

        File backup = Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user, 12345L);

        assertNotNull(backup);
        assertFalse(recovery.exists());
        assertEquals("ui-settings-recovery.failed-12345.dat", backup.getName());
        assertEquals("failed transaction bytes",
                new String(Files.readAllBytes(backup.toPath()), StandardCharsets.UTF_8));
        assertEquals("last saved settings",
                new String(Files.readAllBytes(savedConfig.toPath()), StandardCharsets.UTF_8));
    }

    @Test
    public void acceptsTheUpstreamStartupRecoveryFailureMarker() throws Exception {
        File user = userDirectory();
        File recovery = recoveryFile(user);
        engineLog(user, "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "FATAL: Settings startup recovery failed: renderer settings differ.\n");

        File backup = Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user, 23456L);

        assertNotNull(backup);
        assertFalse(recovery.exists());
        assertTrue(backup.isFile());
    }

    @Test
    public void leavesJournalAloneWhenANewerRendererSessionFollowsTheOldFailure() throws Exception {
        File user = userDirectory();
        File recovery = recoveryFile(user);
        engineLog(user, "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "FATAL: Settings display recovery failed: old failure.\n"
                + "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "renderer startup complete\n");

        assertNull(Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user, 34567L));
        assertTrue(recovery.isFile());
    }

    @Test
    public void leavesJournalAloneWithoutAnExplicitPreviousDisplayRecoveryFailure() throws Exception {
        File user = userDirectory();
        File recovery = recoveryFile(user);
        engineLog(user, "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "renderer startup complete\n");

        assertNull(Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user, 45678L));
        assertTrue(recovery.isFile());
    }

    @Test
    public void doesNotFollowASymbolicLinkForTheRecoveryJournal() throws Exception {
        File user = userDirectory();
        File outside = temporaryFolder.newFile("outside-recovery.dat");
        Files.write(outside.toPath(), "outside".getBytes(StandardCharsets.UTF_8));
        File base = new File(user, "baseoq4");
        File recovery = new File(base, "ui-settings-recovery.dat");
        Files.createSymbolicLink(recovery.toPath(), outside.toPath());
        engineLog(user, "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "FATAL: Settings display recovery failed: policy differs.\n");

        try {
            Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user, 56789L);
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("symbolic link"));
            assertEquals("outside", new String(Files.readAllBytes(outside.toPath()), StandardCharsets.UTF_8));
            return;
        }
        throw new AssertionError("A symbolic-link recovery file must be rejected.");
    }

    @Test
    public void usesANumericSuffixWhenTheTimestampBackupAlreadyExists() throws Exception {
        File user = userDirectory();
        File recovery = recoveryFile(user);
        File logs = new File(new File(user, "baseoq4"), "logs");
        File first = new File(logs, "ui-settings-recovery.failed-67890.dat");
        Files.write(first.toPath(), "previous backup".getBytes(StandardCharsets.UTF_8));
        engineLog(user, "execing default.cfg\n----- R_InitOpenGL -----\n"
                + "FATAL: Settings display recovery failed: policy differs.\n");

        File backup = Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user, 67890L);

        assertNotNull(backup);
        assertEquals("ui-settings-recovery.failed-67890-1.dat", backup.getName());
        assertTrue(first.isFile());
        assertFalse(recovery.exists());
    }
}
