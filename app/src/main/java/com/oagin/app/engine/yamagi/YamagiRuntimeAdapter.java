package com.oagin.app.engine.yamagi;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Fail-closed Android adapter for Yamagi Quake II and its two official mission packs. */
public final class YamagiRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public YamagiRuntimeStatus status() { return YamagiRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return YamagiRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Yamagi Quake II (Quake II / The Reckoning / Ground Zero)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return YamagiRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        YamagiRuntimeStatus runtime = YamagiRuntimeStatus.inspect(context);
        if (!runtime.ready) {
            String reason = runtime.blockers.isEmpty() ? runtime.summary() : runtime.blockers.get(0);
            throw new EngineNotAvailableException("Yamagi Quake II Android runtime is not ready. " + reason);
        }
        try {
            YamagiLaunchPlan plan = YamagiLaunchPlan.create(request);
            YamagiRuntimeInstaller.prepare(plan);
            Intent intent = new Intent();
            intent.setClassName(context, YamagiRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(YamagiRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.putExtra(YamagiRuntimeSpec.EXTRA_DATA_DIRECTORY, plan.dataDirectory.getAbsolutePath());
            intent.putExtra(YamagiRuntimeSpec.EXTRA_USER_DIRECTORY, plan.userDirectory.getAbsolutePath());
            intent.putExtra(YamagiRuntimeSpec.EXTRA_NATIVE_LIBRARY_DIRECTORY, runtime.nativeLibraryDirectory);
            intent.putExtra(YamagiRuntimeSpec.EXTRA_NATIVE_LIBRARY_ORDER, runtime.libraryLoadOrder);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            throw new EngineNotAvailableException("Could not launch Yamagi Quake II: " + message, e);
        }
    }
}
