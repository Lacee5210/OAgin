package com.oagin.app.engine.jk2mv;

import android.content.Context;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;

/** Installs only the redistributable JK2MV support PK3s into the private game profile. */
final class Jk2MvRuntimeInstaller {
    private Jk2MvRuntimeInstaller() { }

    static void install(Context context, File baseDirectory, Map<String, String> expectedHashes) throws IOException {
        if (context == null || baseDirectory == null || !baseDirectory.isDirectory()) {
            throw new IOException("The private Jedi Outcast base directory is missing.");
        }
        File base = baseDirectory.getCanonicalFile();
        for (String name : Jk2MvRuntimeSpec.REQUIRED_RUNTIME_ASSETS) {
            String expected = expectedHashes == null ? null : expectedHashes.get(name);
            if (expected == null || !expected.matches("(?i)[0-9a-f]{64}")) {
                throw new IOException("Verified JK2MV support asset hash is unavailable: " + name);
            }
            File destination = new File(base, name).getCanonicalFile();
            if (!destination.getParentFile().equals(base)) {
                throw new IOException("JK2MV support asset destination escapes the private base directory.");
            }
            if (destination.isFile()
                    && expected.equalsIgnoreCase(Jk2MvRuntimeStatus.hashAssetFile(destination))) {
                continue;
            }
            File temporary = new File(base, name + ".oagin-part");
            if (temporary.exists() && !temporary.delete()) {
                throw new IOException("Could not remove stale temporary runtime asset: " + name);
            }
            try (InputStream input = context.getAssets().open(Jk2MvRuntimeSpec.RUNTIME_ASSET_ROOT + name);
                 FileOutputStream output = new FileOutputStream(temporary)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count > 0) output.write(buffer, 0, count);
                }
                output.flush();
                output.getFD().sync();
            } catch (IOException e) {
                temporary.delete();
                throw e;
            }
            if (!expected.equalsIgnoreCase(Jk2MvRuntimeStatus.hashAssetFile(temporary))) {
                temporary.delete();
                throw new IOException("Copied JK2MV support asset failed its SHA-256 check: " + name);
            }
            if (destination.exists() && !destination.delete()) {
                temporary.delete();
                throw new IOException("Could not replace an outdated JK2MV support asset: " + name);
            }
            if (!temporary.renameTo(destination)) {
                temporary.delete();
                throw new IOException("Could not atomically install JK2MV support asset: " + name);
            }
        }
    }
}
