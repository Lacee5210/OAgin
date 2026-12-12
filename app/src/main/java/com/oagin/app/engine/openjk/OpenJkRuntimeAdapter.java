package com.oagin.app.engine.openjk;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.List;

/** Fail-closed Android adapter for Jedi Outcast and Jedi Academy single-player. */
public final class OpenJkRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public OpenJkRuntimeStatus status() { return OpenJkRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    public boolean isRuntimeReadyForGame(String gameId) {
        return "jko-mp".equals(gameId)
                ? Jk2mvRuntimeStatus.inspect(applicationContext).ready
                : status().ready;
    }

    public String runtimeStatusForGame(String gameId) {
        return "jko-mp".equals(gameId)
                ? Jk2mvRuntimeStatus.inspect(applicationContext).summary()
                : runtimeStatus();
    }

    @Override public String id() { return OpenJkRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "OpenJK / JK2MV (Jedi Outcast + Jedi Academy Single Player, both Jedi multiplayer clients)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return OpenJkRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return OpenJkRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        boolean jk2mv = request != null && "jko-mp".equals(request.gameId);
        if (jk2mv) {
            Jk2mvRuntimeStatus runtimeStatus = Jk2mvRuntimeStatus.inspect(context);
            if (!runtimeStatus.ready) {
                String blocker = runtimeStatus.blockers.isEmpty() ? runtimeStatus.summary() : runtimeStatus.blockers.get(0);
                throw new EngineNotAvailableException("JK2MV Android runtime is not ready. " + blocker);
            }
        } else {
            OpenJkRuntimeStatus runtimeStatus = OpenJkRuntimeStatus.inspect(context);
            if (!runtimeStatus.ready) {
                String blocker = runtimeStatus.blockers.isEmpty() ? runtimeStatus.summary() : runtimeStatus.blockers.get(0);
                throw new EngineNotAvailableException("OpenJK Android runtime is not ready. " + blocker);
            }
        }
        try {
            OpenJkLaunchPlan plan = OpenJkLaunchPlan.create(request);
            if (jk2mv) Jk2mvRuntimeStatus.stageRuntimeAssets(context, plan);
            Intent intent = new Intent();
            intent.setClassName(context, OpenJkRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_GAME_ID, plan.gameId);
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_BASE_DIRECTORY, plan.baseDirectory.getAbsolutePath());
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_HOME_DIRECTORY, plan.homeDirectory.getAbsolutePath());
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch OpenJK: " + message, e);
        }
    }
}
