package com.oagin.app.engine.quake4;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Concrete, fail-closed Quake 4 adapter. */
public final class Quake4RuntimeAdapter implements EngineAdapter {
    private static final String TAG = "OAgin.Quake4";
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Quake4RuntimeStatus status() {
        return Quake4RuntimeStatus.inspect(applicationContext);
    }

    @Override public String id() { return Quake4RuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "openQ4 / Quake 4 (single-player)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() {
        return Collections.singletonList(Quake4RuntimeSpec.GAME_ID);
    }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override
    public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        Quake4RuntimeStatus runtime = Quake4RuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String cause = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("Quake 4 Android runtime is not ready. " + cause);
        }
        try {
            Quake4LaunchPlan plan = Quake4LaunchPlan.create(request);
            Intent intent = new Intent();
            intent.setClassName(context, Quake4RuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(Quake4RuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(Quake4RuntimeSpec.EXTRA_USER_ROOT, plan.userDirectory.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
            Log.i(TAG, "Activity hand-off accepted; native renderer/gameplay remains unconfirmed until device testing.");
        } catch (IOException | ActivityNotFoundException | SecurityException failure) {
            String message = failure.getMessage() == null ? "unknown launch error" : failure.getMessage().replace('
', ' ').replace('', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Quake 4: " + message, failure);
        }
    }
}
