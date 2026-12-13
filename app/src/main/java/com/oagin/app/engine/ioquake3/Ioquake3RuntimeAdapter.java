package com.oagin.app.engine.ioquake3;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Fail-closed Android adapter for ioquake3, Team Arena and OpenArena. */
public final class Ioquake3RuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Ioquake3RuntimeStatus status() { return Ioquake3RuntimeStatus.inspect(applicationContext); }

    @Override public String id() { return Ioquake3RuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "ioquake3 (Quake III Arena / Team Arena / OpenArena)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Ioquake3RuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        Ioquake3RuntimeStatus runtime = Ioquake3RuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("ioquake3 Android runtime is not ready. " + reason);
        }
        try {
            Ioquake3LaunchPlan plan = Ioquake3LaunchPlan.create(request);
            Ioquake3RuntimeInstaller.prepare(context, plan);
            Intent intent = new Intent();
            intent.setClassName(context, Ioquake3RuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Ioquake3RuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch ioquake3: " + message, e);
        }
    }
}
