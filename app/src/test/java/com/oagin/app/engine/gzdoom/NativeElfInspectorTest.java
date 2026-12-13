package com.oagin.app.engine.gzdoom;

import org.junit.Test;

import java.io.File;
import java.io.FileOutputStream;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public class NativeElfInspectorTest {
    @Test public void acceptsOnlyElf64LittleEndianAarch64Header() throws Exception {
        File elf = File.createTempFile("oagin-elf", ".so");
        try {
            byte[] header = new byte[64];
            header[0] = 0x7f; header[1] = 'E'; header[2] = 'L'; header[3] = 'F';
            header[4] = 2; header[5] = 1; header[18] = (byte) 183; header[19] = 0;
            try (FileOutputStream out = new FileOutputStream(elf)) { out.write(header); }
            assertTrue(NativeElfInspector.isAarch64Elf(elf));
            header[18] = 3;
            try (FileOutputStream out = new FileOutputStream(elf)) { out.write(header); }
            assertFalse(NativeElfInspector.isAarch64Elf(elf));
        } finally { elf.delete(); }
    }

    @Test public void rejectsTruncatedAndNonElfFiles() throws Exception {
        File file = File.createTempFile("oagin-elf-short", ".so");
        try {
            try (FileOutputStream out = new FileOutputStream(file)) { out.write(new byte[]{1, 2, 3}); }
            assertFalse(NativeElfInspector.isAarch64Elf(file));
        } finally { file.delete(); }
    }
}
