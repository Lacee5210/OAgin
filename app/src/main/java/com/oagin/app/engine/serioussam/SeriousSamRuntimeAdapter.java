package com.oagin.app.engine.serioussam;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Android adapter for Serious Sam Classic: The Second Encounter; blocks until a verified ARM64 build exists. */
public final class SeriousSamRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) { applicationContext = context == null ? null : context.getApplicationContext(); }
    public SeriousSamRuntimeStatus status() { return SeriousSamRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return SeriousSamRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Serious Sam Classic: The Second Encounter (Serious Engine 1)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Collections.singletonList(SeriousSamRuntimeSpec.GAME_SE2); }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        SeriousSamRuntimeStatus runtimeStatus = SeriousSamRuntimeStatus.inspect(context);
        if (!runtimeStatus.ready) {
            String blocker = runtimeStatus.blockers.isEmpty() ? runtimeStatus.summary() : runtimeStatus.blockers.get(0);
            throw new EngineNotAvailableException("Serious Sam Android runtime is not ready. " + blocker);
        }
        try {
            SeriousSamLaunchPlan plan = SeriousSamLaunchPlan.create(request);
            SeriousSamRuntimeInstaller.prepare(context, plan);
            Intent intent = new Intent();
            intent.setClassName(context, SeriousSamRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(SeriousSamRuntimeSpec.EXTRA_HOME_DIRECTORY, plan.homeDirectory.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Serious Sam: " + message, e);
        }
    }
}
