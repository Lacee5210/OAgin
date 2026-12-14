package com.oagin.app.engine.doom3bfg;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Fail-closed Android ARM64 launcher for the isolated DOOM 3 BFG runtime. */
public final class Doom3BfgRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Doom3BfgRuntimeStatus status() { return Doom3BfgRuntimeStatus.inspect(applicationContext); }
    @Override public String id() { return Doom3BfgRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "DOOM 3 BFG Edition (RBDoom3BFG)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Collections.singletonList(Doom3BfgRuntimeSpec.GAME_ID); }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        Doom3BfgRuntimeStatus runtime = Doom3BfgRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("DOOM 3 BFG Android runtime is not ready. " + reason);
        }
        try {
            Doom3BfgLaunchPlan plan = Doom3BfgLaunchPlan.create(request);
            Doom3BfgRuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, Doom3BfgRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Doom3BfgRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(Doom3BfgRuntimeSpec.EXTRA_USER_ROOT, plan.userDirectory.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException error) {
            String message = error.getMessage() == null ? "unknown launch error" : error.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch DOOM 3 BFG: " + message, error);
        }
    }
}
