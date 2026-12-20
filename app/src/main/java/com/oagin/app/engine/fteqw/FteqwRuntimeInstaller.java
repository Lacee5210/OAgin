package com.oagin.app.engine.fteqw;

import android.content.Context;

import com.oagin.app.engine.EngineLaunchRequest;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Installs FTE's Android support assets and imports selected game files into a private persistent data root. */
public final class FteqwRuntimeInstaller {
    private static final int BUFFER_SIZE = 64 * 1024;
    private static final int MAX_DEPTH = 24;
    private static final int MAX_FILES = 50000;
    private static final long MAX_SINGLE_ASSET_BYTES = 16L * 1024L * 1024L;
    private static final long MAX_TOTAL_ASSET_BYTES = 64L * 1024L * 1024L;

    private FteqwRuntimeInstaller() { }

    public static File prepareGameDirectory(Context context, EngineLaunchRequest request,
                                            FteqwLaunchPlan plan) throws IOException {
        if (context == null || request == null || plan == null) {
            throw new IOException("FTEQW runtime installation context is incomplete.");
        }
        File session = request.gameDirectory.getCanonicalFile();
        File persistentRoot = new File(context.getFilesDir(), "oagin/runtime-staging").getCanonicalFile();
        File cacheRoot = new File(context.getCacheDir(), "oagin/runtime-staging").getCanonicalFile();
        if (!session.isDirectory() || !(isInside(session, persistentRoot) || isInside(session, cacheRoot))) {
            throw new IOException("FTEQW session must remain inside OAgin's private runtime staging area.");
        }

        File runtimeRoot = new File(session, "fteqw-data");
        ensureDirectoryInside(runtimeRoot, session);
        installSupportAssets(context, runtimeRoot);

        File incoming = new File(session, "game-incoming").getCanonicalFile();
        if (!incoming.isDirectory() || !isInside(incoming, session)) {
            throw new IOException("The selected game data has not been staged for FTEQW.");
        }
        copyGameData(incoming, runtimeRoot, plan);
        installMods(request, runtimeRoot, plan);
        enforceLandscapeRendererSettings(runtimeRoot);
        writeManifest(runtimeRoot, plan.toManifest());
        return runtimeRoot.getCanonicalFile();
    }

    private static void installSupportAssets(Context context, File runtimeRoot) throws IOException {
        long copied = 0;
        for (String asset : FteqwRuntimeSpec.REQUIRED_ENGINE_ASSETS) {
            String relative = asset.substring(FteqwRuntimeSpec.RUNTIME_ASSET_ROOT.length());
            File target = new File(runtimeRoot, relative);
            long size = copyBundledAsset(context, runtimeRoot, asset, target, expectedAssetSha256(context, asset),
                    MAX_SINGLE_ASSET_BYTES, MAX_TOTAL_ASSET_BYTES - copied);
            copied += size;
        }
        // fte.cfg executes touch.cfg from the basedir; the config is also retained in its upstream subfolder.
        File rootTouchConfig = new File(runtimeRoot, "touch.cfg");
        copyBundledAsset(context, runtimeRoot, "fte/configs/touch.cfg", rootTouchConfig,
                expectedAssetSha256(context, "fte/configs/touch.cfg"), MAX_SINGLE_ASSET_BYTES,
                MAX_TOTAL_ASSET_BYTES - copied);
    }

    private static long copyBundledAsset(Context context, File runtimeRoot, String assetName, File destination,
                                         String expectedSha256, long maxFileBytes,
                                         long remainingTotalBytes) throws IOException {
        File parent = destination.getParentFile();
        if (parent == null) throw new IOException("Invalid FTEQW support asset destination.");
        ensureDirectoryInside(parent, runtimeRoot);
        File canonicalDestination = destination.getCanonicalFile();
        if (!isInside(canonicalDestination, runtimeRoot)) {
            throw new IOException("FTEQW support asset destination escapes its runtime directory.");
        }
        boolean userEditableConfig = "fte/fte.cfg".equals(assetName)
                || "fte/configs/touch.cfg".equals(assetName);
        if (destination.isFile() && destination.length() > 0) {
            // Preserve user-edited config files, but always repair tampered touch-control images.
            if (userEditableConfig || toHex(sha256(destination)).equalsIgnoreCase(expectedSha256)) return 0;
        }

        File temporary = new File(parent, destination.getName() + ".part");
        MessageDigest digest = newSha256();
        long copied = 0;
        try (InputStream input = context.getAssets().open(assetName);
             FileOutputStream output = new FileOutputStream(temporary, false)) {
            byte[] buffer = new byte[BUFFER_SIZE];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                copied += count;
                if (copied > maxFileBytes || copied > remainingTotalBytes) {
                    throw new IOException("FTEQW support asset size limit exceeded: " + assetName);
                }
                output.write(buffer, 0, count);
                digest.update(buffer, 0, count);
            }
            output.flush();
            output.getFD().sync();
        } catch (IOException | RuntimeException failure) {
            temporary.delete();
            if (failure instanceof IOException) throw (IOException) failure;
            throw new IOException("Could not install FTEQW support asset " + assetName, failure);
        }
        if (copied == 0 || !toHex(digest.digest()).equalsIgnoreCase(expectedSha256)) {
            temporary.delete();
            throw new IOException("FTEQW support asset is empty or its imported-source checksum is invalid: " + assetName);
        }
        replaceAtomically(temporary, destination);
        return copied;
    }

    private static String expectedAssetSha256(Context context, String assetName) throws IOException {
        try (InputStream input = context.getAssets().open(FteqwRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[2048];
            int count;
            int total = 0;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > 64 * 1024) throw new IOException("FTEQW provenance manifest is too large.");
                output.write(buffer, 0, count);
            }
            JSONObject manifest = new JSONObject(output.toString("UTF-8"));
            JSONObject hashes = manifest.optJSONObject("engineAssetSha256");
            String hash = hashes == null ? "" : hashes.optString(assetName, "");
            if (!hash.matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("FTEQW provenance has no valid SHA-256 for " + assetName);
            }
            return hash.toLowerCase(Locale.ROOT);
        } catch (JSONException e) {
            throw new IOException("FTEQW provenance manifest is invalid.", e);
        }
    }

    private static void copyGameData(File incoming, File runtimeRoot, FteqwLaunchPlan plan) throws IOException {
        List<File> files = new ArrayList<>();
        collectFiles(incoming, incoming, files, 0);
        if (files.isEmpty()) throw new IOException("No game files were staged for FTEQW.");
        for (File source : files) {
            String relative = relativePath(incoming, source);
            String first = relative.contains("/") ? relative.substring(0, relative.indexOf('/')) : relative;
            boolean allowedRootFile = !relative.contains("/") && plan.additionalRootFiles.contains(relative);
            if (!allowedRootFile && !containsDirectory(plan, first)) {
                throw new IOException("Staged game data contains an unexpected directory or basedir file: " + first);
            }
            File destination = new File(runtimeRoot, relative).getCanonicalFile();
            if (!isInside(destination, runtimeRoot)) throw new IOException("Staged game data path escapes the FTEQW data directory.");
            if (!destination.exists() || isGamePackage(destination)) {
                copyFileAtomically(source, destination, 8L * 1024L * 1024L * 1024L);
            }
        }
        for (String rootFileName : plan.additionalRootFiles) {
            File rootFile = new File(runtimeRoot, rootFileName).getCanonicalFile();
            if (!isInside(rootFile, runtimeRoot) || !rootFile.isFile() || rootFile.length() <= 0) {
                throw new IOException("Required FTEQW basedir support file was not installed: " + rootFileName);
            }
        }
        File primary = new File(runtimeRoot, plan.primaryPackageRelativePath).getCanonicalFile();
        if (!primary.isFile()) throw new IOException("The FTEQW primary game package could not be installed.");
        FteqwLaunchPlan.validatePackage(primary);
        if (plan.requiresBaseGame) {
            String baseDir = plan.baseGameDirectories.get(0);
            File base = new File(runtimeRoot, baseDir + "/pak0.pak").getCanonicalFile();
            if (!base.isFile()) throw new IOException("The original base game package is required for this mission pack.");
            FteqwLaunchPlan.validatePackage(base);
        }
    }

    private static void collectFiles(File root, File directory, List<File> result, int depth) throws IOException {
        if (depth > MAX_DEPTH || result.size() > MAX_FILES) throw new IOException("FTEQW game data contains too many files or directory levels.");
        File[] children = directory.listFiles();
        if (children == null) throw new IOException("Could not enumerate staged FTEQW game data.");
        for (File child : children) {
            File canonical = child.getCanonicalFile();
            if (!isInside(canonical, root)) throw new IOException("A staged game-data entry escapes its private import directory.");
            if (child.isDirectory()) collectFiles(root, child, result, depth + 1);
            else if (child.isFile()) {
                result.add(canonical);
                if (result.size() > MAX_FILES) throw new IOException("FTEQW game data exceeds the file-count limit.");
            }
        }
    }

    private static void installMods(EngineLaunchRequest request, File runtimeRoot,
                                    FteqwLaunchPlan plan) throws IOException {
        File modDirectory = new File(runtimeRoot, plan.primaryGameDirectory).getCanonicalFile();
        ensureDirectoryInside(modDirectory, runtimeRoot);
        File[] previous = modDirectory.listFiles();
        if (previous != null) {
            for (File item : previous) {
                if (item.isFile() && item.getName().matches("(?i)oagin_mod_[0-9]{3}\\.(pak|pk3)")) {
                    if (!item.delete()) throw new IOException("Could not remove a previously enabled OAgin mod: " + item.getName());
                }
            }
        }
        int index = 0;
        for (File mod : request.enabledMods) {
            if (mod == null || !mod.isFile()) throw new IOException("An enabled FTEQW mod is missing.");
            FteqwLaunchPlan.validatePackage(mod);
            String extension = mod.getName().toLowerCase(Locale.ROOT).endsWith(".pk3") ? "pk3" : "pak";
            File target = new File(modDirectory, String.format(Locale.ROOT, "oagin_mod_%03d.%s", index++, extension));
            copyFileAtomically(mod, target, 8L * 1024L * 1024L * 1024L);
        }
    }

    /**
     * fte.cfg is deliberately user-editable and may survive app upgrades.
     * Remove stale orientation/render-angle commands while keeping unrelated
     * user settings, then append the canonical values last.
     */
    private static void enforceLandscapeRendererSettings(File runtimeRoot) throws IOException {
        File root = runtimeRoot.getCanonicalFile();
        File config = new File(root, "fte.cfg").getCanonicalFile();
        if (!isInside(config, root) || !config.isFile() || config.length() > MAX_SINGLE_ASSET_BYTES) {
            throw new IOException("FTEQW landscape configuration is missing, unsafe or too large.");
        }

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (InputStream input = new FileInputStream(config)) {
            byte[] buffer = new byte[4096];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                bytes.write(buffer, 0, count);
                if (bytes.size() > MAX_SINGLE_ASSET_BYTES) {
                    throw new IOException("FTEQW configuration exceeds the support-asset size limit.");
                }
            }
        }

        String current = new String(bytes.toByteArray(), java.nio.charset.StandardCharsets.UTF_8);
        String[] lines = current.split("\\r?\\n", -1);
        StringBuilder normalized = new StringBuilder(current.length() + 160);
        int removed = 0;
        for (String line : lines) {
            String trimmed = line.trim();
            if (trimmed.isEmpty()) continue;
            boolean comment = trimmed.startsWith("//") || trimmed.startsWith("#");
            if (!comment) {
                String[] tokens = trimmed.split("\\s+", 3);
                int keyIndex = 0;
                String first = tokens[0].toLowerCase(Locale.ROOT);
                if ("set".equals(first) || "seta".equals(first)
                        || "setu".equals(first) || "sets".equals(first)) {
                    keyIndex = 1;
                }
                if (keyIndex < tokens.length) {
                    String key = tokens[keyIndex].toLowerCase(Locale.ROOT);
                    if ("sys_orientation".equals(key) || "gl_screenangle".equals(key)) {
                        removed++;
                        continue;
                    }
                }
            }
            normalized.append(line).append('\n');
        }
        normalized.append("\nsys_orientation \"landscape\" // OAgin enforced Android orientation\n");
        normalized.append("gl_screenangle 0 // OAgin enforced upright framebuffer\n");

        File temporary = new File(root, "fte.cfg.oagin-part");
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            output.write(normalized.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            output.flush();
            output.getFD().sync();
        } catch (IOException failure) {
            //noinspection ResultOfMethodCallIgnored
            temporary.delete();
            throw failure;
        }
        replaceAtomically(temporary, config);
        android.util.Log.i("OAgin-FTEQW",
                "FTEQW_RENDER_CONFIG_ENFORCED removedOrientationOverrides=" + removed
                        + " sys_orientation=landscape gl_screenangle=0");
    }

    private static void writeManifest(File runtimeRoot, String manifestContents) throws IOException {
        File target = new File(runtimeRoot, "default.fmf");
        File temporary = new File(runtimeRoot, "default.fmf.part");
        byte[] data = manifestContents.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            output.write(data);
            output.flush();
            output.getFD().sync();
        }
        replaceAtomically(temporary, target);
    }

    private static void copyFileAtomically(File source, File destination, long maxBytes) throws IOException {
        if (!source.isFile() || source.length() <= 0 || source.length() > maxBytes) {
            throw new IOException("A staged FTEQW file is empty or exceeds the configured size limit: " + source.getName());
        }
        File parent = destination.getParentFile();
        if (parent == null || (!parent.exists() && !parent.mkdirs())) throw new IOException("Could not create FTEQW game-data directory.");
        File canonicalParent = parent.getCanonicalFile();
        File canonicalDestination = destination.getCanonicalFile();
        if (!canonicalDestination.getPath().startsWith(canonicalParent.getPath() + File.separator)) {
            throw new IOException("Unsafe FTEQW file destination rejected.");
        }
        File temporary = new File(parent, destination.getName() + ".part");
        try (InputStream input = new FileInputStream(source); FileOutputStream output = new FileOutputStream(temporary, false)) {
            byte[] buffer = new byte[BUFFER_SIZE];
            long copied = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                copied += count;
                if (copied > maxBytes) throw new IOException("FTEQW staged file exceeds the import limit.");
                output.write(buffer, 0, count);
            }
            output.flush();
            output.getFD().sync();
        } catch (IOException failure) {
            temporary.delete();
            throw failure;
        }
        replaceAtomically(temporary, destination);
    }

    private static void replaceAtomically(File temporary, File destination) throws IOException {
        try {
            java.nio.file.Files.move(temporary.toPath(), destination.toPath(),
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE,
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } catch (java.nio.file.AtomicMoveNotSupportedException e) {
            java.nio.file.Files.move(temporary.toPath(), destination.toPath(),
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) {
            temporary.delete();
            throw new IOException("Could not atomically install FTEQW data: " + destination.getName(), e);
        }
    }

    private static void ensureDirectoryInside(File directory, File parentRoot) throws IOException {
        File parent = parentRoot.getCanonicalFile();
        if (!directory.exists() && !directory.mkdirs()) throw new IOException("Could not create FTEQW data directory.");
        File canonical = directory.getCanonicalFile();
        if (!canonical.equals(parent) && !isInside(canonical, parent)) {
            throw new IOException("FTEQW directory escaped OAgin's private runtime storage.");
        }
    }

    private static boolean isInside(File candidate, File root) throws IOException {
        String prefix = root.getCanonicalPath() + File.separator;
        return candidate.getCanonicalPath().startsWith(prefix);
    }

    private static String relativePath(File root, File child) throws IOException {
        String rootPath = root.getCanonicalPath() + File.separator;
        String childPath = child.getCanonicalPath();
        if (!childPath.startsWith(rootPath)) throw new IOException("File is outside the expected FTEQW data directory.");
        return childPath.substring(rootPath.length()).replace(File.separatorChar, '/');
    }

    private static boolean containsDirectory(FteqwLaunchPlan plan, String name) {
        for (String directory : plan.baseGameDirectories) if (directory.equals(name)) return true;
        return false;
    }

    private static boolean isGamePackage(File file) {
        String name = file.getName().toLowerCase(Locale.ROOT);
        return name.endsWith(".pak") || name.endsWith(".pk3") || name.endsWith(".kpf");
    }

    private static byte[] sha256(File file) throws IOException {
        MessageDigest digest = newSha256();
        try (InputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[BUFFER_SIZE];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
        }
        return digest.digest();
    }

    private static MessageDigest newSha256() throws IOException {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException("SHA-256 is not available.", e); }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) out.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return out.toString();
    }
}
