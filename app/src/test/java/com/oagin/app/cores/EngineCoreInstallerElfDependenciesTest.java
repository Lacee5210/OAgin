package com.oagin.app.cores;

import org.junit.Test;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.util.Collections;
import java.util.Set;

import static org.junit.Assert.assertEquals;

public final class EngineCoreInstallerElfDependenciesTest {
    private static final String DEPENDENCY = "liboagin_large_table_dependency.so";
    private static final long PROGRAM_HEADER_OFFSET = 64;
    private static final int PROGRAM_HEADER_SIZE = 56;
    private static final long DYNAMIC_OFFSET = 0x200;
    private static final long DYNAMIC_VADDR = 0x400000L + DYNAMIC_OFFSET;
    private static final long STRING_TABLE_OFFSET = 0x1000;
    private static final long BASE_VADDR = 0x400000L;

    @Test
    public void readsNeededLibraryWhenStringOffsetExceedsOneMiB() throws Exception {
        long neededOffset = (1L << 20) + 128;
        byte[] name = (DEPENDENCY + "\0").getBytes("US-ASCII");
        long stringTableSize = neededOffset + name.length;
        File elf = createElf(neededOffset, stringTableSize, true);
        try {
            Set<String> result = EngineCoreInstaller.ElfDependencies.read(elf);
            assertEquals(Collections.singleton(DEPENDENCY), result);
        } finally {
            Files.deleteIfExists(elf.toPath());
        }
    }

    @Test(expected = IOException.class)
    public void rejectsNeededOffsetAtEndOfDynamicStringTable() throws Exception {
        long neededOffset = 64;
        File elf = createElf(neededOffset, neededOffset, true);
        try {
            EngineCoreInstaller.ElfDependencies.read(elf);
        } finally {
            Files.deleteIfExists(elf.toPath());
        }
    }

    @Test(expected = IOException.class)
    public void rejectsNeededNameWithoutTerminatorInsideDynamicStringTable() throws Exception {
        long neededOffset = 32;
        long stringTableSize = neededOffset + DEPENDENCY.length();
        File elf = createElf(neededOffset, stringTableSize, false);
        try {
            EngineCoreInstaller.ElfDependencies.read(elf);
        } finally {
            Files.deleteIfExists(elf.toPath());
        }
    }

    private static File createElf(long neededOffset, long stringTableSize, boolean terminateName) throws IOException {
        byte[] name = DEPENDENCY.getBytes("US-ASCII");
        long fileSize = STRING_TABLE_OFFSET + stringTableSize;
        File file = File.createTempFile("oagin-elf-needed-", ".so");
        try (RandomAccessFile output = new RandomAccessFile(file, "rw")) {
            output.setLength(fileSize);

            output.seek(0);
            output.write(new byte[]{0x7f, 'E', 'L', 'F', 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0});
            output.seek(32);
            writeLongLE(output, PROGRAM_HEADER_OFFSET);
            output.seek(52);
            writeShortLE(output, 64);
            writeShortLE(output, PROGRAM_HEADER_SIZE);
            writeShortLE(output, 2);

            // One file-backed PT_LOAD covers the ELF and its complete dynamic string table.
            output.seek(PROGRAM_HEADER_OFFSET);
            writeIntLE(output, 1);          // PT_LOAD
            writeIntLE(output, 5);          // PF_R | PF_X
            writeLongLE(output, 0);         // p_offset
            writeLongLE(output, BASE_VADDR);
            writeLongLE(output, 0);         // p_paddr
            writeLongLE(output, fileSize);  // p_filesz
            writeLongLE(output, fileSize);  // p_memsz
            writeLongLE(output, 0x4000);    // p_align

            // A separate PT_DYNAMIC points at the four entries below.
            output.seek(PROGRAM_HEADER_OFFSET + PROGRAM_HEADER_SIZE);
            writeIntLE(output, 2);          // PT_DYNAMIC
            writeIntLE(output, 4);          // PF_R
            writeLongLE(output, DYNAMIC_OFFSET);
            writeLongLE(output, DYNAMIC_VADDR);
            writeLongLE(output, 0);         // p_paddr
            writeLongLE(output, 64);        // p_filesz
            writeLongLE(output, 64);        // p_memsz
            writeLongLE(output, 8);         // p_align

            output.seek(DYNAMIC_OFFSET);
            writeDynamic(output, 5, BASE_VADDR + STRING_TABLE_OFFSET); // DT_STRTAB
            writeDynamic(output, 10, stringTableSize);                 // DT_STRSZ
            writeDynamic(output, 1, neededOffset);                     // DT_NEEDED
            writeDynamic(output, 0, 0);                                 // DT_NULL

            if (neededOffset >= 0 && neededOffset < stringTableSize
                    && name.length <= stringTableSize - neededOffset) {
                output.seek(STRING_TABLE_OFFSET + neededOffset);
                output.write(name);
                if (terminateName && name.length < stringTableSize - neededOffset) output.write(0);
            }
        }
        return file;
    }

    private static void writeDynamic(RandomAccessFile output, long tag, long value) throws IOException {
        writeLongLE(output, tag);
        writeLongLE(output, value);
    }

    private static void writeShortLE(RandomAccessFile output, int value) throws IOException {
        output.write(value & 0xff);
        output.write((value >>> 8) & 0xff);
    }

    private static void writeIntLE(RandomAccessFile output, long value) throws IOException {
        for (int i = 0; i < 4; i++) output.write((int) (value >>> (8 * i)) & 0xff);
    }

    private static void writeLongLE(RandomAccessFile output, long value) throws IOException {
        for (int i = 0; i < 8; i++) output.write((int) (value >>> (8 * i)) & 0xff);
    }
}
