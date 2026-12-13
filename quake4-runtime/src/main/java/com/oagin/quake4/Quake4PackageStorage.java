package com.oagin.quake4;

import android.content.res.AssetManager;
import android.system.ErrnoException;
import android.system.Os;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Hash-verified, repairable extraction of the redistributable openQ4 overlay packs. */
final class Quake4PackageStorage {
    private static final long MAX_PACKAGE_BYTES = 4L * 1024 * 1024 * 1024;
    private static final int MAX_MANIFEST_BYTES = 1024 * 1024;
    private static final int MAX_FILES = 4096;

    private static final class Entry {
        final String hash, name;
        final long size;
        Entry(String hash, long size, String name) { this.hash = hash; this.size = size; this.name = name; }
    }

    private static String hex(byte[] value) {
        StringBuilder text = new StringBuilder(value.length * 2);
        for (byte b : value) text.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        return text.toString();
    }

    private static MessageDigest digest() throws IOException {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (Exception e) { throw new IOException("SHA-256 is unavailable.", e); }
    }

    private static byte[] readAsset(AssetManager assets, String name, int maximum) throws IOException {
        try (InputStream input = assets.open(name); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > maximum - output.size()) throw new IOException("Quake 4 package metadata exceeds its limit.");
                output.write(buffer, 0, count);
            }
            return output.toByteArray();
        }
    }

    private static List<Entry> parse(byte[] manifest) throws IOException {
        for (byte value : manifest) if (value < 0 || value == 0 || value == '\r') throw new IOException("Invalid Quake 4 package manifest encoding.");
        String[] lines = new String(manifest, StandardCharsets.US_ASCII).split("\n", -1);
        if (lines.length < 5 || lines.length > MAX_FILES + 2 || !"openQ4-package-v1".equals(lines[0])
                || !lines[lines.length - 1].isEmpty()) throw new IOException("Invalid Quake 4 package manifest.");
        List<Entry> result = new ArrayList<>();
        Set<String> names = new HashSet<>();
        String previous = "";
        long total = 0;
        for (int i = 1; i < lines.length - 1; i++) {
            String[] fields = lines[i].split("\t", -1);
            if (fields.length != 3 || !fields[0].matches("[0-9a-f]{64}") || !fields[1].matches("0|[1-9][0-9]{0,9}")) {
                throw new IOException("Malformed Quake 4 package manifest entry.");
            }
            String name = fields[2];
            if (name.length() > 240 || !name.matches("[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*") || name.compareTo(previous) <= 0) {
                throw new IOException("Unsafe or unsorted Quake 4 package path.");
            }
            String[] components = name.split("/");
            if (components.length > 16) throw new IOException("Quake 4 package path is too deep.");
            for (String part : components) if (".".equals(part) || "..".equals(part)) throw new IOException("Unsafe Quake 4 package path.");
            long size = Long.parseLong(fields[1]);
            total += size;
            if (size > 2L * 1024 * 1024 * 1024 || total > MAX_PACKAGE_BYTES) throw new IOException("Quake 4 package content exceeds its limit.");
            result.add(new Entry(fields[0], size, name));
            names.add(name);
            previous = name;
        }
        for (String required : new String[]{"mod.json", "pak0.pk4", "pak1.pk4", "pak2.pk4"}) {
            if (!names.contains(required)) throw new IOException("Quake 4 openQ4 content is missing " + required);
        }
        return result;
    }

    private static void checkNoLink(File path) throws IOException {
        if (!path.getAbsoluteFile().equals(path.getCanonicalFile())) throw new IOException("Quake 4 package path contains a symbolic link.");
    }

    private static boolean matches(File file, Entry entry) throws IOException {
        checkNoLink(file);
        if (!file.isFile() || file.length() != entry.size) return false;
        MessageDigest sha = digest();
        long count = 0;
        try (InputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[65536];
            int read;
            while ((read = input.read(buffer)) != -1) { count += read; if (count > entry.size) return false; sha.update(buffer, 0, read); }
        }
        return count == entry.size && hex(sha.digest()).equals(entry.hash);
    }

    private static void requireDirectory(File directory) throws IOException {
        checkNoLink(directory);
        if (!directory.isDirectory() && !directory.mkdirs()) throw new IOException("Could not create Quake 4 package directory.");
        checkNoLink(directory);
    }

    static synchronized File extract(AssetManager assets, File files) throws IOException, ErrnoException {
        String version = new String(readAsset(assets, "openq4-package-version.txt", 64), StandardCharsets.US_ASCII);
        if (!version.matches("[0-9a-f]{64}")) throw new IOException("Invalid Quake 4 package revision.");
        byte[] manifest = readAsset(assets, "openq4-package-manifest.txt", MAX_MANIFEST_BYTES);
        if (!hex(digest().digest(manifest)).equals(version)) throw new IOException("Quake 4 package revision does not match its manifest.");
        List<Entry> entries = parse(manifest);

        File packages = new File(files.getCanonicalFile(), "quake4-packages");
        requireDirectory(packages);
        File root = new File(packages, version);
        requireDirectory(root);
        File base = new File(root, "baseoq4");
        requireDirectory(base);
        long total = 0;
        int index = 0;
        for (Entry entry : entries) {
            File destination = new File(base, entry.name);
            File canonical = destination.getCanonicalFile();
            if (!canonical.getPath().startsWith(base.getCanonicalPath() + File.separator)) throw new IOException("Quake 4 content path escapes its package root.");
            if (!matches(destination, entry)) {
                File parent = destination.getParentFile();
                requireDirectory(parent);
                long available = root.getUsableSpace();
                if (available < entry.size) throw new IOException("Insufficient storage to prepare Quake 4 overlay content.");
                File temporary = new File(root, ".repair-" + index + ".tmp");
                checkNoLink(temporary);
                MessageDigest sha = digest();
                long count = 0;
                try (InputStream input = assets.open("baseoq4/" + entry.name);
                     FileOutputStream output = new FileOutputStream(temporary)) {
                    byte[] buffer = new byte[65536];
                    int read;
                    while ((read = input.read(buffer)) != -1) {
                        count += read;
                        if (count > entry.size) throw new IOException("Packaged Quake 4 asset exceeds its declared size.");
                        sha.update(buffer, 0, read);
                        output.write(buffer, 0, read);
                    }
                    if (count != entry.size || !hex(sha.digest()).equals(entry.hash)) throw new IOException("Packaged Quake 4 asset failed SHA-256 verification.");
                    output.getFD().sync();
                }
                checkNoLink(destination);
                Os.rename(temporary.getAbsolutePath(), destination.getAbsolutePath());
            }
            total += entry.size;
            index++;
        }
        File ready = new File(root, ".ready");
        byte[] readyBytes = version.getBytes(StandardCharsets.US_ASCII);
        if (!matches(ready, new Entry(hex(digest().digest(readyBytes)), readyBytes.length, ".ready"))) {
            File temporary = new File(root, ".ready.tmp");
            try (FileOutputStream output = new FileOutputStream(temporary)) { output.write(readyBytes); output.getFD().sync(); }
            Os.rename(temporary.getAbsolutePath(), ready.getAbsolutePath());
        }
        return root;
    }
}
