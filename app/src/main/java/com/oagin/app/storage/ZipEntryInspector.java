package com.oagin.app.storage;

import android.content.ContentResolver;
import android.net.Uri;
import android.os.ParcelFileDescriptor;

import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.Locale;
import java.util.zip.Inflater;
import java.util.zip.InflaterInputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Reads ZIP/PK3 central-directory filenames without unpacking large game archives.
 * Uses positional reads for seekable SAF descriptors and a bounded tail buffer
 * for providers that expose a non-seekable stream.
 */
public final class ZipEntryInspector {
    private static final int EOCD_FIXED_BYTES = 22;
    private static final int MAX_ZIP_COMMENT_BYTES = 0xFFFF;
    private static final int EOCD_WINDOW_BYTES = EOCD_FIXED_BYTES + MAX_ZIP_COMMENT_BYTES;
    private static final long MAX_CENTRAL_DIRECTORY_BYTES = 16L * 1024L * 1024L;
    private static final int MAX_CENTRAL_DIRECTORY_ENTRIES = 200_000;
    private static final int STREAM_TAIL_CAPACITY =
            (int) MAX_CENTRAL_DIRECTORY_BYTES + EOCD_WINDOW_BYTES;

    private static final long EOCD_SIGNATURE = 0x06054b50L;
    private static final long CENTRAL_DIRECTORY_SIGNATURE = 0x02014b50L;

    private ZipEntryInspector() { }

    interface RandomAccessSource {
        long size() throws IOException;
        int read(long position, byte[] destination, int offset, int length) throws IOException;
    }

    private static final class ChannelSource implements RandomAccessSource {
        private final FileChannel channel;

        ChannelSource(FileChannel channel) {
            this.channel = channel;
        }

        @Override public long size() throws IOException {
            return channel.size();
        }

        @Override public int read(long position, byte[] destination, int offset, int length)
                throws IOException {
            ByteBuffer buffer = ByteBuffer.wrap(destination, offset, length);
            return channel.read(buffer, position);
        }
    }

    /** Returns true only for the exact root-level ZIP entry, case-insensitively. */
    public static boolean containsEntry(ContentResolver resolver, Uri uri, String wantedEntry)
            throws IOException {
        if (resolver == null || uri == null) {
            throw new IOException("The selected PK3 archive has no readable Android document URI.");
        }
        String wanted = normalizeWantedName(wantedEntry);
        if (wanted.isEmpty() || wanted.indexOf('/') >= 0) return false;
        IOException randomAccessFailure;

        try {
            ParcelFileDescriptor descriptor = resolver.openFileDescriptor(uri, "r");
            if (descriptor == null) {
                throw new IOException("Android could not open the selected PK3 archive.");
            }
            try (ParcelFileDescriptor.AutoCloseInputStream input =
                         new ParcelFileDescriptor.AutoCloseInputStream(descriptor)) {
                return containsEntry(new ChannelSource(input.getChannel()), wanted);
            }
        } catch (IOException | RuntimeException e) {
            randomAccessFailure = e instanceof IOException
                    ? (IOException) e
                    : new IOException("The selected SAF document is not seekable.", e);
        }

        // Cloud/virtual SAF providers may expose a pipe instead of a seekable file.
        // Retain only the ZIP index tail; never decompress or copy the game assets.
        try (InputStream input = resolver.openInputStream(uri)) {
            if (input == null) throw new IOException("Android returned no input stream for the PK3 archive.");
            return containsEntry(input, wanted);
        } catch (IOException fallbackFailure) {
            fallbackFailure.addSuppressed(randomAccessFailure);
            throw fallbackFailure;
        }
    }

    /**
     * Reads one small ZIP entry without extracting the archive. For a seekable SAF
     * descriptor this reads only the central directory, local header and the
     * selected compressed entry. A non-seekable provider uses a streaming ZIP reader.
     */
    public static byte[] readEntry(ContentResolver resolver, Uri uri, String wantedEntry,
                                   int maximumUncompressedBytes) throws IOException {
        if (resolver == null || uri == null) {
            throw new IOException("The selected PK3 archive has no readable Android document URI.");
        }
        if (maximumUncompressedBytes <= 0 || maximumUncompressedBytes > 4096) {
            throw new IOException("The requested ZIP entry size limit is invalid.");
        }
        String wanted = normalizeWantedName(wantedEntry);
        if (wanted.isEmpty() || wanted.indexOf('/') >= 0) return null;
        IOException randomAccessFailure;
        try {
            ParcelFileDescriptor descriptor = resolver.openFileDescriptor(uri, "r");
            if (descriptor == null) throw new IOException("Android could not open the selected PK3 archive.");
            try (ParcelFileDescriptor.AutoCloseInputStream input =
                         new ParcelFileDescriptor.AutoCloseInputStream(descriptor)) {
                return readEntry(new ChannelSource(input.getChannel()), wanted, maximumUncompressedBytes);
            }
        } catch (IOException | RuntimeException e) {
            randomAccessFailure = e instanceof IOException
                    ? (IOException) e
                    : new IOException("The selected SAF document is not seekable.", e);
        }

        // Some cloud-backed providers expose only a pipe. ZipInputStream skips
        // unrelated data without retaining it and decompresses only the requested key.
        try {
            InputStream raw = resolver.openInputStream(uri);
            if (raw == null) throw new IOException("Android returned no input stream for the PK3 archive.");
            return readEntry(raw, wanted, maximumUncompressedBytes);
        } catch (IOException fallbackFailure) {
            fallbackFailure.addSuppressed(randomAccessFailure);
            throw fallbackFailure;
        }
    }

    static byte[] readEntry(InputStream input, String wantedEntry, int maximumBytes)
            throws IOException {
        if (input == null) throw new IOException("Missing ZIP input stream.");
        String wanted = normalizeWantedName(wantedEntry);
        if (wanted.isEmpty() || wanted.indexOf('/') >= 0) return null;
        try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(input)))
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (entry.getName() != null && wanted.equals(normalizeWantedName(entry.getName()))) {
                    byte[] result = readBounded(zip, maximumBytes);
                    zip.closeEntry();
                    return result;
                }
                zip.closeEntry();
            }
            return null;
        }
    }

    static byte[] readEntry(RandomAccessSource source, String wanted, int maximumBytes)
            throws IOException {
        if (wanted.isEmpty() || wanted.indexOf('/') >= 0) return null;
        long fileSize = source.size();
        if (fileSize < EOCD_FIXED_BYTES) throw new IOException("The selected file is too small to be a ZIP/PK3 archive.");
        int tailLength = (int) Math.min(fileSize, EOCD_WINDOW_BYTES);
        byte[] tail = new byte[tailLength];
        readFully(source, fileSize - tailLength, tail, 0, tail.length);
        int eocd = findEocd(tail);
        if (eocd < 0) throw new IOException("The PK3 archive has no valid ZIP end-of-central-directory record.");

        int diskNumber = u16(tail, eocd + 4);
        int directoryDisk = u16(tail, eocd + 6);
        int entriesOnDisk = u16(tail, eocd + 8);
        int totalEntries = u16(tail, eocd + 10);
        long directorySize = u32(tail, eocd + 12);
        long directoryOffset = u32(tail, eocd + 16);
        long absoluteEocd = fileSize - tailLength + eocd;
        if (diskNumber != 0 || directoryDisk != 0 || entriesOnDisk != totalEntries) {
            throw new IOException("Multi-disk ZIP/PK3 archives are not supported.");
        }
        if (totalEntries == 0xFFFF || directorySize == 0xFFFFFFFFL
                || directoryOffset == 0xFFFFFFFFL) {
            throw new IOException("ZIP64 PK3 indexes are not supported by this detector.");
        }
        if (totalEntries < 0 || totalEntries > MAX_CENTRAL_DIRECTORY_ENTRIES
                || directorySize < 0 || directorySize > MAX_CENTRAL_DIRECTORY_BYTES
                || directoryOffset + directorySize > absoluteEocd) {
            throw new IOException("The PK3 central-directory bounds are invalid.");
        }

        long position = directoryOffset;
        long directoryEnd = directoryOffset + directorySize;
        for (int index = 0; index < totalEntries; index++) {
            if (position + 46 > directoryEnd) throw new IOException("The PK3 central directory ended unexpectedly.");
            byte[] header = new byte[46];
            readFully(source, position, header, 0, header.length);
            if (u32(header, 0) != CENTRAL_DIRECTORY_SIGNATURE) {
                throw new IOException("Invalid ZIP central-directory entry in the PK3 archive.");
            }
            int nameLength = u16(header, 28);
            int extraLength = u16(header, 30);
            int commentLength = u16(header, 32);
            long recordLength = 46L + nameLength + extraLength + commentLength;
            if (nameLength <= 0 || position + recordLength > directoryEnd) {
                throw new IOException("Invalid ZIP filename bounds in the PK3 archive.");
            }
            byte[] name = new byte[nameLength];
            readFully(source, position + 46, name, 0, name.length);
            if (!equalsAsciiIgnoreCase(name, wanted)) {
                position += recordLength;
                continue;
            }

            int flags = u16(header, 8);
            int compressionMethod = u16(header, 10);
            long compressedSize = u32(header, 20);
            long uncompressedSize = u32(header, 24);
            long localHeaderOffset = u32(header, 42);
            if ((flags & 1) != 0) throw new IOException("Encrypted PK3 entries cannot be inspected.");
            if (uncompressedSize > maximumBytes || compressedSize > 64 * 1024) {
                throw new IOException("The embedded product-id entry exceeds the inspection size limit.");
            }
            if (localHeaderOffset < 0 || localHeaderOffset + 30 > directoryOffset) {
                throw new IOException("The embedded product-id local-header offset is invalid.");
            }

            byte[] localHeader = new byte[30];
            readFully(source, localHeaderOffset, localHeader, 0, localHeader.length);
            if (u32(localHeader, 0) != 0x04034b50L) {
                throw new IOException("The embedded product-id local header is invalid.");
            }
            int localNameLength = u16(localHeader, 26);
            int localExtraLength = u16(localHeader, 28);
            if (localNameLength <= 0 || localHeaderOffset + 30L + localNameLength + localExtraLength > directoryOffset) {
                throw new IOException("The embedded product-id local filename bounds are invalid.");
            }
            byte[] localName = new byte[localNameLength];
            readFully(source, localHeaderOffset + 30L, localName, 0, localName.length);
            if (!equalsAsciiIgnoreCase(localName, wanted)) {
                throw new IOException("The ZIP local and central product-id filenames do not match.");
            }
            long dataOffset = localHeaderOffset + 30L + localNameLength + localExtraLength;
            if (dataOffset + compressedSize > directoryOffset) {
                throw new IOException("The embedded product-id data bounds are invalid.");
            }
            byte[] compressed = new byte[(int) compressedSize];
            if (compressed.length > 0) readFully(source, dataOffset, compressed, 0, compressed.length);

            byte[] uncompressed;
            if (compressionMethod == 0) {
                uncompressed = compressed;
            } else if (compressionMethod == 8) {
                try (InflaterInputStream inflater = new InflaterInputStream(
                        new ByteArrayInputStream(compressed), new Inflater(true))) {
                    uncompressed = readBounded(inflater, maximumBytes);
                }
            } else {
                throw new IOException("The embedded product-id entry uses an unsupported ZIP compression method.");
            }
            if (uncompressed.length != uncompressedSize) {
                throw new IOException("The embedded product-id entry has an unexpected uncompressed length.");
            }
            return uncompressed;
        }
        return null;
    }

    private static byte[] readBounded(InputStream input, int maximumBytes) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream(Math.min(maximumBytes, 256));
        byte[] buffer = new byte[256];
        int total = 0;
        int count;
        while ((count = input.read(buffer)) != -1) {
            if (count == 0) continue;
            if (total + count > maximumBytes) {
                throw new IOException("The embedded ZIP entry exceeds its inspection size limit.");
            }
            output.write(buffer, 0, count);
            total += count;
        }
        return output.toByteArray();
    }

    static boolean containsEntry(RandomAccessSource source, String wantedEntry) throws IOException {
        if (source == null) throw new IOException("Missing random-access ZIP source.");
        String wanted = normalizeWantedName(wantedEntry);
        if (wanted.isEmpty() || wanted.indexOf('/') >= 0) return false;
        long fileSize = source.size();
        if (fileSize < EOCD_FIXED_BYTES) throw new IOException("The selected file is too small to be a ZIP/PK3 archive.");
        int tailLength = (int) Math.min(fileSize, EOCD_WINDOW_BYTES);
        byte[] tail = new byte[tailLength];
        readFully(source, fileSize - tailLength, tail, 0, tail.length);
        return containsEntryInTail(tail, fileSize - tailLength, fileSize, source, wanted);
    }

    static boolean containsEntry(InputStream input, String wantedEntry) throws IOException {
        if (input == null) throw new IOException("Missing ZIP input stream.");
        String wanted = normalizeWantedName(wantedEntry);
        if (wanted.isEmpty() || wanted.indexOf('/') >= 0) return false;
        TailBuffer tail = new TailBuffer(STREAM_TAIL_CAPACITY);
        byte[] buffer = new byte[128 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            if (count > 0) tail.append(buffer, 0, count);
        }
        byte[] bytes = tail.toByteArray();
        return containsEntryInTail(bytes, tail.totalBytes() - bytes.length,
                tail.totalBytes(), null, wanted);
    }

    private static boolean containsEntryInTail(byte[] tail, long tailStart, long fileSize,
                                               RandomAccessSource source, String wanted)
            throws IOException {
        int eocd = findEocd(tail);
        if (eocd < 0) throw new IOException("The PK3 archive has no valid ZIP end-of-central-directory record.");

        int diskNumber = u16(tail, eocd + 4);
        int directoryDisk = u16(tail, eocd + 6);
        int entriesOnDisk = u16(tail, eocd + 8);
        int totalEntries = u16(tail, eocd + 10);
        long directorySize = u32(tail, eocd + 12);
        long directoryOffset = u32(tail, eocd + 16);
        long eocdAbsolute = tailStart + eocd;

        if (diskNumber != 0 || directoryDisk != 0 || entriesOnDisk != totalEntries) {
            throw new IOException("Multi-disk ZIP/PK3 archives are not supported.");
        }
        if (totalEntries == 0xFFFF || directorySize == 0xFFFFFFFFL
                || directoryOffset == 0xFFFFFFFFL) {
            throw new IOException("ZIP64 PK3 indexes are not supported by this detector.");
        }
        if (totalEntries < 0 || totalEntries > MAX_CENTRAL_DIRECTORY_ENTRIES
                || directorySize < 0 || directorySize > MAX_CENTRAL_DIRECTORY_BYTES) {
            throw new IOException("The PK3 central directory exceeds the safe inspection limits.");
        }
        if (directorySize == 0 || totalEntries == 0) return false;
        if (directoryOffset + directorySize > eocdAbsolute || directoryOffset < 0) {
            throw new IOException("The PK3 central-directory bounds are invalid.");
        }
        if (source == null && directoryOffset < tailStart) {
            throw new IOException("The PK3 central directory is larger than the bounded streaming index window.");
        }

        long position = directoryOffset;
        long directoryEnd = directoryOffset + directorySize;
        for (int index = 0; index < totalEntries; index++) {
            if (position + 46 > directoryEnd) {
                throw new IOException("The PK3 central directory ended unexpectedly.");
            }
            byte[] header = readAt(source, tail, tailStart, position, 46);
            if (u32(header, 0) != CENTRAL_DIRECTORY_SIGNATURE) {
                throw new IOException("Invalid ZIP central-directory entry in the PK3 archive.");
            }

            int nameLength = u16(header, 28);
            int extraLength = u16(header, 30);
            int commentLength = u16(header, 32);
            long recordLength = 46L + nameLength + extraLength + commentLength;
            if (nameLength <= 0 || position + recordLength > directoryEnd) {
                throw new IOException("Invalid ZIP filename bounds in the PK3 archive.");
            }
            byte[] name = readAt(source, tail, tailStart, position + 46, nameLength);
            if (equalsAsciiIgnoreCase(name, wanted)) return true;
            position += recordLength;
        }
        return false;
    }

    private static int findEocd(byte[] tail) {
        for (int i = tail.length - EOCD_FIXED_BYTES; i >= 0; i--) {
            if (u32(tail, i) != EOCD_SIGNATURE) continue;
            int commentLength = u16(tail, i + 20);
            if (i + EOCD_FIXED_BYTES + commentLength <= tail.length) return i;
        }
        return -1;
    }

    private static byte[] readAt(RandomAccessSource source, byte[] tail, long tailStart,
                                 long position, int length) throws IOException {
        byte[] result = new byte[length];
        if (source != null) {
            readFully(source, position, result, 0, length);
            return result;
        }
        long relative = position - tailStart;
        if (relative < 0 || relative + length > tail.length) {
            throw new IOException("The ZIP central-directory entry is outside the retained stream tail.");
        }
        System.arraycopy(tail, (int) relative, result, 0, length);
        return result;
    }

    private static void readFully(RandomAccessSource source, long position, byte[] destination,
                                  int offset, int length) throws IOException {
        int copied = 0;
        while (copied < length) {
            int count = source.read(position + copied, destination, offset + copied, length - copied);
            if (count <= 0) throw new IOException("Unexpected end of PK3 while reading the ZIP index.");
            copied += count;
        }
    }

    private static int u16(byte[] bytes, int offset) {
        return (bytes[offset] & 0xFF) | ((bytes[offset + 1] & 0xFF) << 8);
    }

    private static long u32(byte[] bytes, int offset) {
        return ((long) bytes[offset] & 0xFF)
                | (((long) bytes[offset + 1] & 0xFF) << 8)
                | (((long) bytes[offset + 2] & 0xFF) << 16)
                | (((long) bytes[offset + 3] & 0xFF) << 24);
    }

    private static String normalizeWantedName(String value) {
        if (value == null) return "";
        return value.replace('\\', '/').toLowerCase(Locale.ROOT);
    }

    private static boolean equalsAsciiIgnoreCase(byte[] bytes, String wanted) {
        if (bytes.length != wanted.length()) return false;
        for (int i = 0; i < bytes.length; i++) {
            int value = bytes[i] & 0xFF;
            if (value > 0x7F) return false;
            char actual = Character.toLowerCase((char) value);
            if (actual != wanted.charAt(i)) return false;
        }
        return true;
    }

    private static final class TailBuffer {
        private final byte[] ring;
        private long written;

        TailBuffer(int capacity) {
            ring = new byte[capacity];
        }

        void append(byte[] source, int offset, int length) {
            if (length >= ring.length) {
                long nextWritten = written + length;
                int start = (int) ((nextWritten - ring.length) % ring.length);
                int tailOffset = offset + length - ring.length;
                int first = Math.min(ring.length, ring.length - start);
                System.arraycopy(source, tailOffset, ring, start, first);
                if (ring.length > first) {
                    System.arraycopy(source, tailOffset + first, ring, 0, ring.length - first);
                }
                written = nextWritten;
                return;
            }
            int position = (int) (written % ring.length);
            int first = Math.min(length, ring.length - position);
            System.arraycopy(source, offset, ring, position, first);
            if (length > first) {
                System.arraycopy(source, offset + first, ring, 0, length - first);
            }
            written += length;
        }

        long totalBytes() { return written; }

        byte[] toByteArray() {
            int size = (int) Math.min(written, ring.length);
            byte[] result = new byte[size];
            int start = (int) ((written - size) % ring.length);
            int first = Math.min(size, ring.length - start);
            System.arraycopy(ring, start, result, 0, first);
            if (size > first) System.arraycopy(ring, 0, result, first, size - first);
            return result;
        }
    }
}
