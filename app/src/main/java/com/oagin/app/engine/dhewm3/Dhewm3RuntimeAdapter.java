package com.oagin.app.engine.dhewm3;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Fail-closed, single-player-only adapter for dhewm3. Android networking is compiled out. */
public final class Dhewm3RuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Dhewm3RuntimeStatus status() { return Dhewm3RuntimeStatus.inspect(applicationContext); }
    @Override public String id() { return Dhewm3RuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "dhewm3 (DOOM 3 / Resurrection of Evil)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Dhewm3RuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        Dhewm3RuntimeStatus runtime = Dhewm3RuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("dhewm3 Android runtime is not ready. " + reason);
        }
        try {
            Dhewm3LaunchPlan plan = Dhewm3LaunchPlan.create(request);
            Dhewm3RuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, Dhewm3RuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Dhewm3RuntimeSpec.EXTRA_GAME_ID, plan.gameId);
            intent.putExtra(Dhewm3RuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch dhewm3: " + message, e);
        }
    }
}
