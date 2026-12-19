package com.oagin.app.engine.doom3bfg;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;
import com.oagin.app.storage.OAginLogger;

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
        String gameId = request == null ? "" : request.gameId;
        OAginLogger.info("BFG_ADAPTER_LAUNCH_BEGIN", "gameId=" + gameId);
        Context context = applicationContext;
        Doom3BfgRuntimeStatus runtime = Doom3BfgRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            OAginLogger.error("BFG_ADAPTER_RUNTIME_BLOCKED", "gameId=" + gameId + " reason=" + reason, null);
            throw new EngineNotAvailableException("DOOM 3 BFG Android runtime is not ready. " + reason);
        }
        try {
            Doom3BfgLaunchPlan plan = Doom3BfgLaunchPlan.create(request);
            OAginLogger.info("BFG_ADAPTER_PLAN_READY", "gameId=" + gameId
                    + " filesRoot=" + plan.gameRoot.getAbsolutePath()
                    + " base=" + plan.baseDirectory.getAbsolutePath()
                    + " primaryBytes=" + plan.primaryResource.length());
            OAginLogger.info("BFG_RUNTIME_INSTALL_BEGIN", "gameId=" + gameId);
            Doom3BfgRuntimeInstaller.prepare(plan);
            OAginLogger.info("BFG_RUNTIME_INSTALL_COMPLETE", "gameId=" + gameId
                    + " gameRoot=" + plan.gameRoot.getAbsolutePath()
                    + " userRoot=" + plan.userDirectory.getAbsolutePath());
            Intent intent = new Intent();
            intent.setClassName(context, Doom3BfgRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Doom3BfgRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(Doom3BfgRuntimeSpec.EXTRA_USER_ROOT, plan.userDirectory.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            OAginLogger.info("BFG_ACTIVITY_START_REQUEST", "gameId=" + gameId
                    + " activity=" + Doom3BfgRuntimeSpec.GAME_ACTIVITY);
            context.startActivity(intent);
            OAginLogger.info("BFG_ACTIVITY_START_RETURNED", "gameId=" + gameId
                    + " nativeStartup=unconfirmed");
        } catch (IOException | ActivityNotFoundException | SecurityException error) {
            String message = error.getMessage() == null ? "unknown launch error" : error.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            OAginLogger.error("BFG_ADAPTER_LAUNCH_FAILED", "gameId=" + gameId + " message=" + message, error);
            throw new EngineNotAvailableException("Could not launch DOOM 3 BFG: " + message, error);
        }
    }
}
