package com.oagin.app.engine.rtcw;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.List;

/** Legacy Activity/JNI adapter for the SDL2-based iortcw Android single-player runtime. */
public final class RtcwRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public RtcwRuntimeStatus status() { return RtcwRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return RtcwRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Return to Castle Wolfenstein (Single Player)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return RtcwRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return RtcwRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        RtcwRuntimeStatus runtime = RtcwRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String blocker = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("RTCW Android runtime is not ready. " + blocker);
        }
        try {
            RtcwLaunchPlan plan = RtcwLaunchPlan.create(request);
            Intent intent = new Intent();
            intent.setClassName(context, RtcwRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(RtcwRuntimeSpec.EXTRA_GAME_ID, plan.gameId);
            intent.putExtra(RtcwRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(RtcwRuntimeSpec.EXTRA_HOME_DIRECTORY, plan.homeDirectory.getAbsolutePath());
            intent.putExtra(RtcwRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch RTCW: " + message, e);
        }
    }
}
