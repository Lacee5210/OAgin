package com.oagin.app.engine.outlast;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public final class OutlastGameDataInspectorTest {
    @Rule public final TemporaryFolder temporary = new TemporaryFolder();

    @Test
    public void acceptsCompleteLinuxInstallAndCountsFiles() throws Exception {
        File root = createLinuxInstall();
        OutlastGameDataInspector.Result result = OutlastGameDataInspector.validateBase(root);
        assertEquals(3, result.files);
        assertTrue(result.bytes >= 64L);
        assertEquals("OLGame.x86_64", result.executable.getName());
    }

    @Test
    public void rejectsWindowsOnlyInstall() throws Exception {
        File root = temporary.newFolder("windows-outlast");
        write(new File(root, "Binaries/Win64/OLGame.exe"), new byte[] { (byte) 'M', (byte) 'Z' });
        write(new File(root, "Engine/Config/Default.ini"), new byte[] { 1 });
        write(new File(root, "OLGame/Config/Default.ini"), new byte[] { 1 });
        try {
            OutlastGameDataInspector.validateBase(root);
            fail("Windows PE data must not be accepted by the Linux Core.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("Binaries/Linux/OLGame.x86_64"));
        }
    }

    @Test
    public void rejectsEmptyEngineOrGameTree() throws Exception {
        File root = temporary.newFolder("partial-outlast");
        writeElf(new File(root, OutlastGameDataInspector.EXECUTABLE));
        new File(root, "Engine").mkdirs();
        write(new File(root, "OLGame/Config/Default.ini"), new byte[] { 1 });
        try {
            OutlastGameDataInspector.validateBase(root);
            fail("An empty Engine tree must not be accepted.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("contain game files"));
        }
    }

    private File createLinuxInstall() throws Exception {
        File root = temporary.newFolder("linux-outlast");
        writeElf(new File(root, OutlastGameDataInspector.EXECUTABLE));
        write(new File(root, "Engine/Config/Default.ini"), new byte[] { 1 });
        write(new File(root, "OLGame/Config/Default.ini"), new byte[] { 1 });
        return root;
    }

    private static void writeElf(File target) throws IOException {
        byte[] header = new byte[64];
        header[0] = 0x7f; header[1] = 'E'; header[2] = 'L'; header[3] = 'F';
        header[4] = 2; header[5] = 1;
        header[18] = 62; header[19] = 0;
        write(target, header);
    }

    private static void write(File target, byte[] bytes) throws IOException {
        File parent = target.getParentFile();
        if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
            throw new IOException("Could not create fixture directory: " + parent);
        }
        try (FileOutputStream output = new FileOutputStream(target)) {
            output.write(bytes);
        }
    }
}
