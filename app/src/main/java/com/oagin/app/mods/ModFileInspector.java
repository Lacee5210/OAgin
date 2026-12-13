package com.oagin.app.mods;

import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;

import java.io.IOException;
import java.io.InputStream;
import java.util.List;
import java.util.Locale;

/**
 * Performs bounded header checks for common game package formats.
 * It never extracts or executes imported content.
 */
public final class ModFileInspector {
    public enum State { VERIFIED_HEADER, FORMAT_ONLY, INVALID, UNSUPPORTED }

    public static final class Inspection {
        public final String fileName;
        public final String extension;
        public final String format;
        public final State state;
        public final long sizeBytes;
        public final String message;

        Inspection(String fileName, String extension, String format, State state, long sizeBytes, String message) {
            this.fileName = fileName;
            this.extension = extension;
            this.format = format;
            this.state = state;
            this.sizeBytes = sizeBytes;
            this.message = message;
        }

        public boolean isAccepted() { return state == State.VERIFIED_HEADER || state == State.FORMAT_ONLY; }
        public boolean isHeaderVerified() { return state == State.VERIFIED_HEADER; }
    }

    private ModFileInspector() { }

    public static Inspection inspect(ContentResolver resolver, Uri uri, String name, List<String> supportedExtensions) {
        String safeName = name == null ? "" : name.trim();
        String ext = extensionOf(safeName);
        long size = querySize(resolver, uri);
        if (ext.isEmpty() || supportedExtensions == null || !containsIgnoreCase(supportedExtensions, ext)) {
            return result(safeName, ext, "Unknown", State.UNSUPPORTED, size,
                    "This file extension is not listed for the selected engine.");
        }
        if (size == 0) return result(safeName, ext, displayFormat(ext), State.INVALID, size, "The selected file is empty.");

        try (InputStream in = resolver.openInputStream(uri)) {
            if (in == null) return result(safeName, ext, displayFormat(ext), State.INVALID, size, "Android could not open this file.");
            byte[] header = new byte[16];
            int read = readAtMost(in, header);
            if (read <= 0) return result(safeName, ext, displayFormat(ext), State.INVALID, size, "The file has no readable content.");

            switch (ext) {
                case "wad":
                    if (read < 12 || !(ascii(header, 0, "IWAD") || ascii(header, 0, "PWAD"))) {
                        return result(safeName, ext, "WAD", State.INVALID, size, "WAD header is missing or invalid (expected IWAD/PWAD).");
                    }
                    long lumps = uint32le(header, 4);
                    long directoryOffset = uint32le(header, 8);
                    if (lumps == 0 || lumps > 250000 || directoryOffset < 12) {
                        return result(safeName, ext, "WAD", State.INVALID, size, "WAD directory metadata is outside reasonable bounds.");
                    }
                    long directoryEnd = directoryOffset + (lumps * 16L);
                    if (size > 0 && (directoryEnd < directoryOffset || directoryEnd > size)) {
                        return result(safeName, ext, "WAD", State.INVALID, size, "WAD directory points outside the file.");
                    }
                    return result(safeName, ext, "WAD", State.VERIFIED_HEADER, size,
                            ascii(header, 0, "IWAD") ? "Valid IWAD header; this is likely a game data file." : "Valid PWAD header; this is likely an add-on or map pack.");

                case "pak":
                    if (read < 12 || !ascii(header, 0, "PACK")) {
                        return result(safeName, ext, "Quake PAK", State.INVALID, size, "Quake PAK header is missing.");
                    }
                    long offset = uint32le(header, 4);
                    long directoryLength = uint32le(header, 8);
                    if (directoryLength == 0 || directoryLength % 64 != 0 || offset < 12 ||
                            (size > 0 && (offset + directoryLength < offset || offset + directoryLength > size))) {
                        return result(safeName, ext, "Quake PAK", State.INVALID, size, "Quake PAK directory metadata is invalid.");
                    }
                    return result(safeName, ext, "Quake PAK", State.VERIFIED_HEADER, size, "Valid PACK header and directory range.");

                case "pk3": case "pk4": case "pkz": case "zip":
                    if (isZipHeader(header, read)) {
                        return result(safeName, ext, "ZIP package", State.VERIFIED_HEADER, size,
                                "ZIP signature found. Archive entries are not extracted or fully audited at import time.");
                    }
                    return result(safeName, ext, "ZIP package", State.INVALID, size, "ZIP/PK3/PK4 package signature is missing.");

                case "pk7": case "7z":
                    if (isSevenZipHeader(header, read)) {
                        return result(safeName, ext, "7-Zip package", State.VERIFIED_HEADER, size, "7-Zip signature found.");
                    }
                    return result(safeName, ext, "7-Zip package", State.INVALID, size, "7-Zip/PK7 signature is missing.");

                case "grp":
                    if (isBuildGrpHeader(header, read, size)) {
                        return result(safeName, ext, "BUILD GRP package", State.VERIFIED_HEADER, size, "BUILD GRP signature and directory size found.");
                    }
                    return result(safeName, ext, "BUILD GRP package", State.INVALID, size, "BUILD GRP signature or directory metadata is invalid.");

                case "bsp":
                    if (isRecognizedBspHeader(header, read)) {
                        int version = ascii(header, 0, "IBSP") ? littleInt(header, 4) : littleInt(header, 0);
                        return result(safeName, ext, "BSP map", State.VERIFIED_HEADER, size,
                                "Recognized Quake-family BSP header (version " + version + ").");
                    }
                    return result(safeName, ext, "BSP map", State.INVALID, size, "Unrecognized Quake-family BSP header.");

                case "cfg": case "dat": case "deh": case "bex":
                    return result(safeName, ext, displayFormat(ext), State.FORMAT_ONLY, size,
                            "Extension is supported; file contents and script compatibility have not been validated.");

                default:
                    return result(safeName, ext, displayFormat(ext), State.FORMAT_ONLY, size,
                            "Extension is supported by the engine; content validation is not available for this format.");
            }
        } catch (SecurityException e) {
            return result(safeName, ext, displayFormat(ext), State.INVALID, size, "Permission to read this file is no longer available. Re-import it.");
        } catch (IOException e) {
            return result(safeName, ext, displayFormat(ext), State.INVALID, size, "Could not read the file header: " + safeMessage(e));
        } catch (RuntimeException e) {
            return result(safeName, ext, displayFormat(ext), State.INVALID, size, "The file provider returned invalid data.");
        }
    }

    public static String extensionOf(String name) { return FileNameUtils.extensionOf(name); }

    private static Inspection result(String name, String ext, String format, State state, long size, String message) {
        return new Inspection(name, ext, format, state, size, message);
    }

    private static long querySize(ContentResolver resolver, Uri uri) {
        try (Cursor cursor = resolver.query(uri, new String[]{OpenableColumns.SIZE}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && !cursor.isNull(0)) return cursor.getLong(0);
        } catch (Exception ignored) { }
        return -1L;
    }

    private static int readAtMost(InputStream in, byte[] buffer) throws IOException {
        int total = 0;
        while (total < buffer.length) {
            int count = in.read(buffer, total, buffer.length - total);
            if (count < 0) break;
            if (count == 0) continue;
            total += count;
        }
        return total;
    }

    static boolean isSevenZipHeader(byte[] data, int length) {
        return data != null && length >= 6 && length <= data.length && data[0] == '7' && data[1] == 'z' &&
                (data[2] & 0xff) == 0xbc && (data[3] & 0xff) == 0xaf && data[4] == 0x27 && data[5] == 0x1c;
    }

    static boolean isBuildGrpHeader(byte[] data, int length, long fileSize) {
        if (data == null || length < 16 || length > data.length || !ascii(data, 0, "KenSilverman")) return false;
        long count = uint32le(data, 12);
        if (count == 0 || count > 65535) return false;
        long directoryEnd = 16L + count * 16L;
        return fileSize <= 0 || (directoryEnd >= 16L && directoryEnd <= fileSize);
    }

    static boolean isRecognizedBspHeader(byte[] data, int length) {
        if (data == null || length < 4 || length > data.length) return false;
        if (ascii(data, 0, "BSP2") || ascii(data, 0, "2PSB")) return true;
        int version = littleInt(data, 0);
        // Quake 1/BSP29, Quake 1 BSP2RMQ/BSP30, and Quake II/BSP38.
        if (version == 29 || version == 30 || version == 38) return true;
        // Quake III-family files use the four-byte IBSP magic followed by version 46/47.
        return length >= 8 && ascii(data, 0, "IBSP") &&
                (littleInt(data, 4) == 46 || littleInt(data, 4) == 47);
    }

    private static boolean isZipHeader(byte[] data, int length) {
        if (length < 4) return false;
        return data[0] == 'P' && data[1] == 'K' &&
                ((data[2] == 3 && data[3] == 4) || (data[2] == 5 && data[3] == 6) || (data[2] == 7 && data[3] == 8));
    }

    private static boolean ascii(byte[] bytes, int offset, String text) {
        if (bytes.length < offset + text.length()) return false;
        for (int i = 0; i < text.length(); i++) if (bytes[offset + i] != (byte) text.charAt(i)) return false;
        return true;
    }

    private static long uint32le(byte[] data, int offset) {
        return ((long) data[offset] & 0xff) | (((long) data[offset + 1] & 0xff) << 8) |
                (((long) data[offset + 2] & 0xff) << 16) | (((long) data[offset + 3] & 0xff) << 24);
    }

    private static int littleInt(byte[] data, int offset) {
        return (int) uint32le(data, offset);
    }

    private static boolean containsIgnoreCase(List<String> values, String wanted) {
        for (String value : values) if (value != null && wanted.equalsIgnoreCase(value)) return true;
        return false;
    }

    private static String displayFormat(String extension) {
        switch (extension) {
            case "wad": return "WAD";
            case "pak": return "Quake PAK";
            case "pk3": case "pk4": case "pkz": case "zip": return "ZIP package";
            case "pk7": case "7z": return "7-Zip package";
            case "grp": return "BUILD GRP package";
            case "bsp": return "BSP map";
            case "cfg": return "Configuration script";
            case "deh": return "DeHackEd patch";
            case "bex": return "BEX patch";
            case "dat": return "Game data/script";
            default: return extension.toUpperCase(Locale.ROOT);
        }
    }

    private static String safeMessage(Exception e) {
        String message = e.getMessage();
        return message == null || message.trim().isEmpty() ? e.getClass().getSimpleName() : message;
    }
}
