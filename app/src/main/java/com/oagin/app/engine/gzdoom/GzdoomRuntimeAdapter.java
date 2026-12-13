package com.oagin.app.engine.gzdoom;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;
import com.oagin.app.storage.OAginLogger;

import java.io.IOException;
import java.util.List;

/** Android activity/JNI adapter for the UZDoom (GZDoom-family) native runtime module. */
public final class GzdoomRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public GzdoomRuntimeStatus status() { return GzdoomRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return GzdoomRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "UZDoom / GZDoom (Android SDL)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return GzdoomRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return GzdoomRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        GzdoomRuntimeStatus status = GzdoomRuntimeStatus.inspect(context);
        if (!status.ready) {
            OAginLogger.warn("GZDOOM_RUNTIME_BLOCKED",
                    "blockers=" + String.join("; ", status.blockers));
            String first = status.blockers.isEmpty() ? "Runtime prerequisites are not satisfied." : status.blockers.get(0);
            throw new EngineNotAvailableException("GZDoom runtime is not ready. " + first);
        }
        OAginLogger.info("GZDOOM_ACTIVITY_PREFLIGHT",
                "gameActivity=" + GzdoomRuntimeSpec.GAME_ACTIVITY
                        + " expectedDirectSuperclass=" + GzdoomRuntimeSpec.SDL_ACTIVITY_CLASS
                        + " verified=true");
        try {
            GzdoomLaunchPlan plan = GzdoomLaunchPlan.create(request);
            GzdoomRuntimeInstaller.prepareGameDirectory(context, plan.gameDirectory);
            Intent intent = new Intent();
            intent.setClassName(context, GzdoomRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(GzdoomRuntimeSpec.EXTRA_ARGS, plan.toCommandLine());
            intent.putExtra(GzdoomRuntimeSpec.EXTRA_GAME_PATH, plan.gameDirectory.getAbsolutePath());
            intent.putExtra(GzdoomRuntimeSpec.EXTRA_RES_DIV, GzdoomRuntimeSpec.DEFAULT_RESOLUTION_DIVIDER);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            throw new EngineNotAvailableException("Could not launch GZDoom: " + safe(e.getMessage()), e);
        }
    }

    private static String safe(String message) {
        if (message == null || message.trim().isEmpty()) return "unknown launch error";
        String clean = message.replace('\n', ' ').replace('\r', ' ').trim();
        return clean.length() > 200 ? clean.substring(0, 200) : clean;
    }
}
