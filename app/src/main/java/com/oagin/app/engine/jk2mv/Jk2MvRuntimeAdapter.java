package com.oagin.app.engine.jk2mv;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.List;

/** Dedicated engine adapter: Jedi Outcast MP is never routed through OpenJK's SP engine. */
public final class Jk2MvRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Jk2MvRuntimeStatus status() { return Jk2MvRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return Jk2MvRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "JK2MV (Jedi Outcast Multiplayer)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Jk2MvRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Jk2MvRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        Jk2MvRuntimeStatus runtimeStatus = Jk2MvRuntimeStatus.inspect(context);
        if (!runtimeStatus.ready) {
            String blocker = runtimeStatus.blockers.isEmpty() ? runtimeStatus.summary() : runtimeStatus.blockers.get(0);
            throw new EngineNotAvailableException("Jedi Outcast Multiplayer runtime is not ready. " + blocker);
        }
        try {
            Jk2MvLaunchPlan plan = Jk2MvLaunchPlan.create(context, request);
            Intent intent = new Intent();
            intent.setClassName(context, Jk2MvRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Jk2MvRuntimeSpec.EXTRA_GAME_ID, plan.gameId);
            intent.putExtra(Jk2MvRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(Jk2MvRuntimeSpec.EXTRA_BASE_DIRECTORY, plan.baseDirectory.getAbsolutePath());
            intent.putExtra(Jk2MvRuntimeSpec.EXTRA_HOME_DIRECTORY, plan.homeDirectory.getAbsolutePath());
            intent.putExtra(Jk2MvRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Jedi Outcast Multiplayer: " + message, e);
        }
    }
}
