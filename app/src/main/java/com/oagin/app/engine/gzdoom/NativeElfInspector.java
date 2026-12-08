package com.oagin.app.engine.gzdoom;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;

/** Small ELF header validator: rejects non-ELF, 32-bit and non-AArch64 native libraries. */
public final class NativeElfInspector {
    private static final int ELF_HEADER_MINIMUM = 20;
    private static final int ELF_CLASS_OFFSET = 4;
    private static final int ELF_DATA_OFFSET = 5;
    private static final int ELF_MACHINE_OFFSET = 18;
    private static final int ELFCLASS64 = 2;
    private static final int ELFDATA2LSB = 1;
    private static final int EM_AARCH64 = 183;

    private NativeElfInspector() { }

    public static boolean isAarch64Elf(File file) throws IOException {
        if (file == null || !file.isFile() || file.length() < ELF_HEADER_MINIMUM) return false;
        try (FileInputStream input = new FileInputStream(file)) {
            return isAarch64Elf(input);
        }
    }

    public static boolean isAarch64Elf(java.io.InputStream input) throws IOException {
        if (input == null) return false;
        byte[] header = new byte[ELF_HEADER_MINIMUM];
        int offset = 0;
        while (offset < header.length) {
            int read = input.read(header, offset, header.length - offset);
            if (read < 0) return false;
            offset += read;
        }
        return (header[0] & 0xff) == 0x7f && header[1] == 'E' && header[2] == 'L' && header[3] == 'F'
                && (header[ELF_CLASS_OFFSET] & 0xff) == ELFCLASS64
                && (header[ELF_DATA_OFFSET] & 0xff) == ELFDATA2LSB
                && ((header[ELF_MACHINE_OFFSET] & 0xff) | ((header[ELF_MACHINE_OFFSET + 1] & 0xff) << 8)) == EM_AARCH64;
    }
}
