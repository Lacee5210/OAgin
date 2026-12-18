package com.oagin.app.engine.outlast;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Launches Outlast's Linux game installation through the separately installed ARM64 Core. */
public final class OutlastRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public OutlastRuntimeStatus status() {
        return OutlastRuntimeStatus.inspect(applicationContext);
    }

    @Override public String id() { return OutlastRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Outlast (Linux port)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Collections.singletonList(OutlastRuntimeSpec.GAME_ID); }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        OutlastRuntimeStatus runtime = OutlastRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            throw new EngineNotAvailableException("Outlast Android Core is not ready. " + runtime.summary());
        }
        try {
            OutlastLaunchPlan plan = OutlastLaunchPlan.create(context, request);
            Intent intent = new Intent();
            intent.setClassName(context, OutlastRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(OutlastRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(OutlastRuntimeSpec.EXTRA_USER_ROOT, plan.userDirectory.getAbsolutePath());
            intent.putExtra(OutlastRuntimeSpec.EXTRA_RESOLUTION, 0);
            intent.putExtra(OutlastRuntimeSpec.EXTRA_SKIP_MOVIES, false);
            intent.putExtra(OutlastRuntimeSpec.EXTRA_TOUCH_OVERLAY, true);
            intent.putExtra(OutlastRuntimeSpec.EXTRA_ASPECT_MODE, "auto");
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException failure) {
            String message = failure.getMessage() == null ? "unknown launch error"
                    : failure.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Outlast: " + message, failure);
        }
    }
}
