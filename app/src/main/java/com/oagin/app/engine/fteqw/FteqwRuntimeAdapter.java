package com.oagin.app.engine.fteqw;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.List;

/** Android Activity/JNI bridge for FTEQW's existing FTEDroid native port. */
public final class FteqwRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public FteqwRuntimeStatus status() { return FteqwRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return FteqwRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "FTEQW (Quake / Quake II / Quake III / Hexen II)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return FteqwRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return FteqwRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        FteqwRuntimeStatus runtimeStatus = FteqwRuntimeStatus.inspect(context);
        if (!runtimeStatus.ready) {
            String first = runtimeStatus.blockers.isEmpty() ? "Runtime prerequisites are not satisfied." : runtimeStatus.blockers.get(0);
            throw new EngineNotAvailableException("FTEQW runtime is not ready. " + first);
        }
        try {
            FteqwLaunchPlan plan = FteqwLaunchPlan.validateRequest(request);
            java.io.File runtimeDirectory = FteqwRuntimeInstaller.prepareGameDirectory(context, request, plan);
            Intent intent = new Intent();
            intent.setClassName(context, FteqwRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(FteqwRuntimeSpec.EXTRA_RUNTIME_DIRECTORY, runtimeDirectory.getAbsolutePath());
            intent.putExtra(FteqwRuntimeSpec.EXTRA_GAME_ID, request.gameId);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            throw new EngineNotAvailableException("Could not launch FTEQW: " + safe(e.getMessage()), e);
        }
    }

    private static String safe(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown launch error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 220 ? clean.substring(0, 220) : clean;
    }
}
