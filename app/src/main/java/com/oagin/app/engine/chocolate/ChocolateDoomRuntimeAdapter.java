package com.oagin.app.engine.chocolate;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.List;

/** OAgin Activity adapter for the four Chocolate Doom 3.1.1 native game frontends. */
public final class ChocolateDoomRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public ChocolateDoomRuntimeStatus status() { return ChocolateDoomRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return ChocolateDoomRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Chocolate Doom / Heretic / Hexen / Strife"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return ChocolateDoomRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return ChocolateDoomRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        ChocolateDoomRuntimeStatus status = ChocolateDoomRuntimeStatus.inspect(context);
        if (!status.ready) {
            String blocker = status.blockers.isEmpty() ? "Runtime verification is incomplete." : status.blockers.get(0);
            throw new EngineNotAvailableException("Chocolate Doom runtime is not ready. " + blocker);
        }
        try {
            ChocolateDoomLaunchPlan plan = ChocolateDoomLaunchPlan.create(request);
            ChocolateDoomRuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, ChocolateDoomRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(ChocolateDoomRuntimeSpec.EXTRA_ENGINE, plan.nativeEngineLibrary);
            intent.putExtra(ChocolateDoomRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').trim();
            if (message.length() > 200) message = message.substring(0, 200);
            throw new EngineNotAvailableException("Could not launch Chocolate Doom: " + message, e);
        }
    }
}
