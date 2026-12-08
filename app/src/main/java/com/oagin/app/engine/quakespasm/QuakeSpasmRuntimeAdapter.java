package com.oagin.app.engine.quakespasm;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Fail-closed adapter for QuakeSpasm's Quake / Hipnotic / Rogue launch profiles. */
public final class QuakeSpasmRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public QuakeSpasmRuntimeStatus status() { return QuakeSpasmRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return QuakeSpasmRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "QuakeSpasm (Quake / Scourge of Armagon / Dissolution of Eternity)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return QuakeSpasmRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        QuakeSpasmRuntimeStatus runtime = QuakeSpasmRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("QuakeSpasm Android runtime is not ready. " + reason);
        }
        try {
            QuakeSpasmLaunchPlan plan = QuakeSpasmLaunchPlan.create(request);
            QuakeSpasmRuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, QuakeSpasmRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(QuakeSpasmRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch QuakeSpasm: " + message, e);
        }
    }
}
