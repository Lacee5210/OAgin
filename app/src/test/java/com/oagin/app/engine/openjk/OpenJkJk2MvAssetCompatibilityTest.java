package com.oagin.app.engine.openjk;

import com.oagin.openjk.Jk2MvPk3Content;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class OpenJkJk2MvAssetCompatibilityTest {
    @Rule public TemporaryFolder temporaryFolder = new TemporaryFolder();

    @Test public void acceptsIdenticalPayloadWithDifferentZipTimestampsCompressionAndOrdering() throws Exception {
        File legacy = writePackage("legacy.pk3", 1_600_000_000_000L, Deflater.BEST_SPEED, false, false, false);
        File authenticated = writePackage("authenticated.pk3", 1_700_000_000_000L, Deflater.BEST_COMPRESSION, true, false, false);

        assertFalse("The ZIP containers should differ in their metadata.", java.util.Arrays.equals(
                java.nio.file.Files.readAllBytes(legacy.toPath()),
                java.nio.file.Files.readAllBytes(authenticated.toPath())));
        assertTrue(Jk2MvPk3Content.hasSamePayload(legacy, authenticated));
    }

    @Test public void rejectsAnExistingPackageWithDifferentFileContents() throws Exception {
        File legacy = writePackage("legacy.pk3", 1_600_000_000_000L, Deflater.DEFAULT_COMPRESSION, false, false, false);
        File authenticated = writePackage("authenticated.pk3", 1_700_000_000_000L, Deflater.DEFAULT_COMPRESSION, false, true, false);

        assertFalse("different file contents must not be treated as an OAgin refresh.",
                Jk2MvPk3Content.hasSamePayload(legacy, authenticated));
    }

    @Test public void rejectsAnExistingPackageWithAdditionalOrMissingEntries() throws Exception {
        File legacy = writePackage("legacy.pk3", 1_600_000_000_000L, Deflater.DEFAULT_COMPRESSION, false, false, false);
        File authenticated = writePackage("authenticated.pk3", 1_700_000_000_000L, Deflater.DEFAULT_COMPRESSION, true, false, true);

        // Different entry sets and different file contents must remain untouched, not become an OAgin refresh.
        assertFalse("Different entry sets must not be treated as an OAgin refresh.",
                Jk2MvPk3Content.hasSamePayload(legacy, authenticated));
    }

    @Test public void rejectsCaseInsensitiveDuplicateEntries() throws Exception {
        File duplicate = new File(temporaryFolder.getRoot(), "duplicate.pk3");
        try (ZipOutputStream output = new ZipOutputStream(new FileOutputStream(duplicate))) {
            put(output, "menu/main.menu", "one", 1_700_000_000_000L);
            put(output, "MENU/MAIN.MENU", "two", 1_700_000_000_000L);
        }
        File valid = writePackage("valid.pk3", 1_700_000_000_000L, Deflater.DEFAULT_COMPRESSION, false, false, false);
        try {
            Jk2MvPk3Content.hasSamePayload(duplicate, valid);
            fail("Ambiguous duplicate archive paths must not be accepted as upgrade-equivalent.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage().contains("duplicate"));
        }
    }

    @Test public void rejectsMalformedExistingPackage() throws Exception {
        File malformed = new File(temporaryFolder.getRoot(), "broken.pk3");
        try (FileOutputStream output = new FileOutputStream(malformed)) {
            output.write("not a zip archive".getBytes(StandardCharsets.UTF_8));
        }
        File valid = writePackage("valid.pk3", 1_700_000_000_000L, Deflater.DEFAULT_COMPRESSION, false, false, false);
        try {
            Jk2MvPk3Content.hasSamePayload(malformed, valid);
            fail("Malformed archives must never be treated as an OAgin-owned package.");
        } catch (IOException expected) {
            assertTrue(expected.getMessage() != null);
        }
    }

    private File writePackage(String name, long timestamp, int compression,
                              boolean reverseOrder, boolean changeContent, boolean addExtraEntry) throws Exception {
        File file = new File(temporaryFolder.getRoot(), name);
        try (ZipOutputStream output = new ZipOutputStream(new FileOutputStream(file))) {
            output.setLevel(compression);
            if (reverseOrder) {
                put(output, "ui/jk2mv.menu", changeContent ? "different menu" : "menu payload", timestamp);
                put(output, "menu/main.menu", "main menu payload", timestamp);
            } else {
                put(output, "menu/main.menu", "main menu payload", timestamp);
                put(output, "ui/jk2mv.menu", "menu payload", timestamp);
            }
            if (addExtraEntry) put(output, "ui/extra.cfg", "legacy-only content", timestamp);
        }
        return file;
    }

    private void put(ZipOutputStream output, String name, String content) throws IOException {
        put(output, name, content, System.currentTimeMillis());
    }

    private void put(ZipOutputStream output, String name, String content, long timestamp) throws IOException {
        ZipEntry entry = new ZipEntry(name);
        entry.setTime(timestamp + name.length());
        output.putNextEntry(entry);
        output.write(content.getBytes(StandardCharsets.UTF_8));
        output.closeEntry();
    }
}
