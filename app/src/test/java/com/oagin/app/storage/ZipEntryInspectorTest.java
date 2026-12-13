package com.oagin.app.storage;

import org.junit.Test;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

public class ZipEntryInspectorTest {
    @Test public void findsRootProductIdEntryInPk3CentralDirectory() throws Exception {
        File archive = createZip("productid.txt", "assets/default.cfg");
        try (RandomAccessFile input = new RandomAccessFile(archive, "r")) {
            assertTrue(ZipEntryInspector.containsEntry(source(input), "productid.txt"));
        } finally {
            archive.delete();
        }
    }

    @Test public void readsExactEntryAndDoesNotTreatNestedProductIdAsRootEntry() throws Exception {
        File archive = createZip("PRODUCTID.TXT", "metadata/productid.txt");
        try (RandomAccessFile input = new RandomAccessFile(archive, "r")) {
            assertTrue(ZipEntryInspector.containsEntry(source(input), "productid.txt"));
            assertTrue(ZipEntryInspector.containsEntry(source(input), "metadata/productid.txt"));
            assertArrayEquals("fixture:PRODUCTID.TXT".getBytes(StandardCharsets.UTF_8),
                    ZipEntryInspector.readEntry(source(input), "productid.txt", 4096));
        } finally {
            archive.delete();
        }

        // A nested productid.txt must not satisfy the root-level key lookup used by the game detector.
        File nestedOnly = createZip("metadata/productid.txt");
        try (RandomAccessFile input = new RandomAccessFile(nestedOnly, "r")) {
            assertFalse(ZipEntryInspector.containsEntry(source(input), "productid.txt"));
            assertNull(ZipEntryInspector.readEntry(source(input), "productid.txt", 4096));
        } finally {
            nestedOnly.delete();
        }
    }

    @Test public void reportsMissingProductIdEntry() throws Exception {
        File archive = createZip("assets/default.cfg", "maps/test.bsp");
        try (RandomAccessFile input = new RandomAccessFile(archive, "r")) {
            assertFalse(ZipEntryInspector.containsEntry(source(input), "productid.txt"));
            assertNull(ZipEntryInspector.readEntry(source(input), "productid.txt", 4096));
        } finally {
            archive.delete();
        }
    }

    @Test public void readsSmallDeflatedProductIdWithoutExtractingArchive() throws Exception {
        byte[] expected = "small exact product key fixture".getBytes(StandardCharsets.US_ASCII);
        File archive = createZipWithContent("productid.txt", expected, false);
        try (RandomAccessFile input = new RandomAccessFile(archive, "r")) {
            byte[] actual = ZipEntryInspector.readEntry(source(input), "productid.txt", 4096);
            assertArrayEquals(expected, actual);
        } finally {
            archive.delete();
        }
    }

    @Test public void readsSmallStoredProductIdWithoutExtractingArchive() throws Exception {
        byte[] expected = "stored product key".getBytes(StandardCharsets.US_ASCII);
        File archive = createZipWithContent("productid.txt", expected, true);
        try (RandomAccessFile input = new RandomAccessFile(archive, "r")) {
            byte[] actual = ZipEntryInspector.readEntry(source(input), "productid.txt", 4096);
            assertArrayEquals(expected, actual);
        } finally {
            archive.delete();
        }
    }

    @Test public void nonSeekableStreamFallbackReadsOnlyTheRequestedZipEntry() throws Exception {
        byte[] expected = "stream product key".getBytes(StandardCharsets.US_ASCII);
        File archive = createZipWithContent("productid.txt", expected, false);
        byte[] bytes = java.nio.file.Files.readAllBytes(archive.toPath());
        assertArrayEquals(expected, ZipEntryInspector.readEntry(
                new ByteArrayInputStream(bytes), "productid.txt", 4096));
        archive.delete();
    }

    @Test public void readEntryStreamDoesNotAcceptNestedProductId() throws Exception {
        File archive = createZipWithContent("metadata/productid.txt",
                "not a root product id".getBytes(StandardCharsets.US_ASCII), false);
        byte[] bytes = java.nio.file.Files.readAllBytes(archive.toPath());
        assertNull(ZipEntryInspector.readEntry(
                new ByteArrayInputStream(bytes), "productid.txt", 4096));
        archive.delete();
    }

    private static ZipEntryInspector.RandomAccessSource source(RandomAccessFile file) {
        return new ZipEntryInspector.RandomAccessSource() {
            @Override public long size() throws java.io.IOException { return file.length(); }
            @Override public int read(long position, byte[] destination, int offset, int length)
                    throws java.io.IOException {
                file.seek(position);
                return file.read(destination, offset, length);
            }
        };
    }

    private static File createZip(String... entries) throws Exception {
        File file = File.createTempFile("oagin-pk3-signature-", ".pk3");
        try (ZipOutputStream output = new ZipOutputStream(new FileOutputStream(file))) {
            for (String name : entries) {
                output.putNextEntry(new ZipEntry(name));
                output.write(("fixture:" + name).getBytes(StandardCharsets.UTF_8));
                output.closeEntry();
            }
        }
        return file;
    }

    private static File createZipWithContent(String name, byte[] content, boolean stored) throws Exception {
        File file = File.createTempFile("oagin-pk3-product-id-", ".pk3");
        try (ZipOutputStream output = new ZipOutputStream(new FileOutputStream(file))) {
            ZipEntry entry = new ZipEntry(name);
            if (stored) {
                CRC32 crc = new CRC32();
                crc.update(content);
                entry.setMethod(ZipEntry.STORED);
                entry.setSize(content.length);
                entry.setCompressedSize(content.length);
                entry.setCrc(crc.getValue());
            }
            output.putNextEntry(entry);
            output.write(content);
            output.closeEntry();
        }
        return file;
    }
}
