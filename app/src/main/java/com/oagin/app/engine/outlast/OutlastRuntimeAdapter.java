package com.oagin.app.engine.outlast;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.File;
import java.io.IOException;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Fail-closed adapter for the offline, user-data-only Outlast ARM64 compatibility runtime. */
public final class OutlastRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public OutlastRuntimeStatus status() { return OutlastRuntimeStatus.inspect(applicationContext); }

    @Override public String id() { return OutlastRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Outlast / Outlast: Whistleblower"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() {
        return Collections.unmodifiableList(Arrays.asList(
                OutlastRuntimeSpec.GAME_ID, OutlastRuntimeSpec.WHISTLEBLOWER_GAME_ID));
    }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        if (request == null || !OutlastRuntimeSpec.ENGINE_ID.equals(request.engineId)) {
            throw new EngineNotAvailableException("The selected profile is not assigned to the Outlast runtime.");
        }
        if (!OutlastRuntimeSpec.GAME_ID.equals(request.gameId)) {
            throw new EngineNotAvailableException("Outlast: Whistleblower campaign activation is not verified. The DLC remains blocked.");
        }
        OutlastRuntimeStatus runtime = OutlastRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("Outlast Android runtime is not ready. " + reason);
        }
        try {
            OutlastGameDataInspector.validateBase(request.gameDirectory);
            File session = request.gameDirectory.getCanonicalFile().getParentFile();
            if (session == null) throw new IOException("Outlast profile session directory is missing.");
            File user = new File(session, "user").getCanonicalFile();
            String filesRoot = context.getFilesDir().getCanonicalPath() + File.separator;
            if (!user.getPath().startsWith(filesRoot)) {
                throw new SecurityException("Outlast user-data directory escaped OAgin private storage.");
            }
            if (!user.exists() && !user.mkdirs()) throw new IOException("Could not create Outlast private user directory.");
            if (!user.isDirectory()) throw new IOException("Outlast private user path is not a directory.");

            Intent intent = new Intent();
            intent.setClassName(context, OutlastRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(OutlastRuntimeSpec.EXTRA_GAME_DIRECTORY, request.gameDirectory.getCanonicalPath());
            intent.putExtra(OutlastRuntimeSpec.EXTRA_USER_DIRECTORY, user.getCanonicalPath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException error) {
            String message = error.getMessage() == null ? "unknown launch error"
                    : error.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Outlast: " + message, error);
        }
    }
}
