package com.oagin.app.engine.quake4;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;
import com.oagin.quake4.Quake4LaunchPlan;
import com.oagin.quake4.Quake4RuntimeInstaller;
import com.oagin.quake4.Quake4RuntimeSpec;
import com.oagin.app.engine.quake4.Quake4RuntimeStatus;

import java.io.IOException;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Isolated SDL3 host for openQ4; SP and MP use separate native entry points. */
public final class Quake4RuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Quake4RuntimeStatus status() { return Quake4RuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return Quake4RuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Quake 4 · openQ4 (SP / MP)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Collections.singletonList("quake4"); }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        launch(request, false);
    }

    public void launch(EngineLaunchRequest request, boolean multiplayer) throws EngineNotAvailableException {
        Context context = applicationContext;
        Quake4RuntimeStatus runtime = Quake4RuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("Quake 4 Android runtime is not ready. " + reason);
        }
        try {
            Quake4LaunchPlan plan = Quake4LaunchPlan.create(request);
            Quake4RuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, Quake4RuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Quake4RuntimeSpec.EXTRA_DATA_DIRECTORY, plan.dataDirectory.getAbsolutePath());
            intent.putExtra(Quake4RuntimeSpec.EXTRA_USER_DIRECTORY, plan.userDirectory.getAbsolutePath());
            intent.putExtra(Quake4RuntimeSpec.EXTRA_MULTIPLAYER, multiplayer);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException failure) {
            String message = failure.getMessage() == null ? "unknown launch error"
                    : failure.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Quake 4: " + message, failure);
        }
    }
}
