package com.oagin.app.engine.uhexen2;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Fail-closed Android adapter for Hexen II and Portal of Praevus. */
public final class UHexen2RuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public UHexen2RuntimeStatus status() { return UHexen2RuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return UHexen2RuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Hammer of Thyrion (uHexen2 · Hexen II / Portal of Praevus)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return UHexen2RuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        UHexen2RuntimeStatus runtimeStatus = UHexen2RuntimeStatus.inspect(context);
        if (!runtimeStatus.ready) {
            String blocker = runtimeStatus.blockers.isEmpty() ? runtimeStatus.summary() : runtimeStatus.blockers.get(0);
            throw new EngineNotAvailableException("uHexen2 Android runtime is not ready. " + blocker);
        }
        try {
            UHexen2LaunchPlan plan = UHexen2LaunchPlan.create(request);
            UHexen2RuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, UHexen2RuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(UHexen2RuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch uHexen2: " + message, e);
        }
    }
}
