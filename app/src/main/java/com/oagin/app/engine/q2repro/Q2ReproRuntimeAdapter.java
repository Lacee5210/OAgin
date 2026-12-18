package com.oagin.app.engine.q2repro;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;
import com.oagin.app.storage.OAginLogger;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Collections;
import java.util.List;

/** Fail-closed launch adapter for Quake II Enhanced / KEX rerelease. */
public final class Q2ReproRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Q2ReproRuntimeStatus status() {
        return Q2ReproRuntimeStatus.inspect(applicationContext);
    }

    @Override public String id() { return "q2repro"; }
    @Override public String displayName() { return "Q2REPRO (Quake II Enhanced)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Collections.singletonList("quake2-enhanced"); }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        String gameId = request == null ? "" : request.gameId;
        OAginLogger.info("Q2REPRO_ADAPTER_LAUNCH_BEGIN", "gameId=" + gameId);
        Context context = applicationContext;
        Q2ReproRuntimeStatus runtime = Q2ReproRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            OAginLogger.warn("Q2REPRO_ADAPTER_NOT_READY", "reason=" + reason);
            throw new EngineNotAvailableException("Q2REPRO Enhanced runtime is not ready. " + reason);
        }

        try {
            if (request == null || !"q2repro".equals(request.engineId)
                    || !"quake2-enhanced".equals(request.gameId)) {
                throw new IOException("The launch request is not assigned to the Quake II Enhanced Q2REPRO runtime.");
            }
            if (request.enabledMods != null && !request.enabledMods.isEmpty()) {
                throw new IOException("External Q2REPRO mods are disabled until Android mod loading is verified.");
            }
            if (request.gameDirectory == null || !request.gameDirectory.isDirectory()) {
                throw new IOException("The private Quake II Enhanced staging directory is missing.");
            }
            File incoming = request.gameDirectory.getCanonicalFile();
            File session = incoming.getParentFile();
            if (session == null || !"game-incoming".equals(incoming.getName())) {
                throw new IOException("Q2REPRO requires a private game-incoming staging directory.");
            }
            File data = new File(incoming, "rerelease").getCanonicalFile();
            requireInside(incoming, data, "rerelease data");
            File base = new File(data, "baseq2").getCanonicalFile();
            requireInside(data, base, "baseq2 directory");
            File pak0 = new File(base, "pak0.pak").getCanonicalFile();
            requireInside(base, pak0, "Enhanced pak0.pak");
            if (!base.isDirectory() || !pak0.isFile() || Files.isSymbolicLink(pak0.toPath())
                    || pak0.length() <= 0L) {
                throw new IOException("Quake II Enhanced requires the original rerelease/baseq2/pak0.pak file.");
            }
            File suppliedPrimary = request.primaryDataFile == null ? null : request.primaryDataFile.getCanonicalFile();
            if (suppliedPrimary == null || !pak0.equals(suppliedPrimary)) {
                throw new IOException("The primary Quake II Enhanced PAK path does not match the staged pak0.pak.");
            }

            File user = new File(session, "user-data").getCanonicalFile();
            requireInside(session, user, "profile user-data");
            requireDirectory(user);
            requireDirectory(new File(user, "baseq2"));
            requireDirectory(new File(user, "logs"));

            Intent intent = new Intent();
            intent.setClassName(context, "com.oagin.q2repro.Q2ReproActivity");
            intent.putExtra("com.oagin.q2repro.extra.DATA_DIRECTORY", data.getAbsolutePath());
            intent.putExtra("com.oagin.q2repro.extra.USER_DIRECTORY", user.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            OAginLogger.info("Q2REPRO_ACTIVITY_START_REQUEST",
                    "activity=com.oagin.q2repro.Q2ReproActivity process=:q2repro coreBuild="
                            + runtime.coreVersion + " gameData=" + pak0.getAbsolutePath());
            context.startActivity(intent);
            OAginLogger.info("Q2REPRO_ACTIVITY_START_RETURNED",
                    "gameId=" + gameId + " nativeStartup=unconfirmed");
        } catch (IOException | ActivityNotFoundException | SecurityException error) {
            String message = safe(error.getMessage());
            OAginLogger.error("Q2REPRO_ADAPTER_LAUNCH_FAILED",
                    "gameId=" + gameId + " message=" + message, error);
            throw new EngineNotAvailableException("Could not launch Quake II Enhanced: " + message, error);
        }
    }

    private static void requireDirectory(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create Q2REPRO profile directory: " + directory.getName());
        }
    }

    private static void requireInside(File root, File candidate, String label) throws IOException {
        String parent = root.getCanonicalPath();
        String child = candidate.getCanonicalPath();
        if (!child.startsWith(parent + File.separator)) {
            throw new IOException("The " + label + " path escapes the private Q2REPRO profile.");
        }
    }

    private static String safe(String value) {
        if (value == null || value.trim().isEmpty()) return "unknown launch error";
        String clean = value.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}
