package com.oagin.app.engine.yamagi;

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

/** Fail-closed Android adapter for Yamagi Quake II and its two official mission packs. */
public final class YamagiRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public YamagiRuntimeStatus status() { return YamagiRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return YamagiRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Yamagi Quake II (Quake II / The Reckoning / Ground Zero)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return YamagiRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        String gameId = request == null ? "" : request.gameId;
        OAginLogger.info("YAMAGI_ADAPTER_LAUNCH_BEGIN", "gameId=" + gameId);
        Context context = applicationContext;
        YamagiRuntimeStatus runtime = YamagiRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            OAginLogger.warn("YAMAGI_ADAPTER_NOT_READY", "gameId=" + gameId + " reason=" + reason);
            throw new EngineNotAvailableException("Yamagi Quake II Android runtime is not ready. " + reason);
        }
        try {
            YamagiLaunchPlan plan = YamagiLaunchPlan.create(request);
            OAginLogger.info("YAMAGI_LAUNCH_PLAN_READY",
                    "gameId=" + plan.gameId + " arguments=" + plan.arguments.size()
                            + " basePackages=" + plan.basePackages.size());
            YamagiRuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, YamagiRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(YamagiRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.putExtra(YamagiRuntimeSpec.EXTRA_DATA_DIRECTORY, plan.dataDirectory.getAbsolutePath());
            intent.putExtra(YamagiRuntimeSpec.EXTRA_USER_DIRECTORY, plan.userDirectory.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            OAginLogger.info("YAMAGI_ACTIVITY_START_REQUEST",
                    "activity=" + YamagiRuntimeSpec.GAME_ACTIVITY + " process=:yamagi"
                            + " coreBuild=" + runtime.coreVersion);
            context.startActivity(intent);
            OAginLogger.info("YAMAGI_ACTIVITY_START_RETURNED",
                    "gameId=" + plan.gameId + " activity=" + YamagiRuntimeSpec.GAME_ACTIVITY);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            OAginLogger.error("YAMAGI_ADAPTER_LAUNCH_FAILED",
                    "gameId=" + gameId + " message=" + message, e);
            throw new EngineNotAvailableException("Could not launch Yamagi Quake II: " + message, e);
        }
    }
}
