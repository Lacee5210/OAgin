package com.oagin.app.engine.xash3d;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;

import java.io.IOException;
import java.util.Collections;
import java.util.List;

/** Adapter for the future embedded Xash3D FWGS Android Activity/JNI runtime. */
public final class Xash3dRuntimeAdapter implements EngineAdapter {
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public Xash3dRuntimeStatus status() { return Xash3dRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return Xash3dRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "Xash3D FWGS (GoldSrc / Half-Life)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return Xash3dRuntimeSpec.SUPPORTED_GAMES; }
    /** Archive-based add-ons are deliberately disabled until a GoldSrc mod directory model is implemented. */
    @Override public List<String> supportedModExtensions() { return Collections.emptyList(); }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        Xash3dRuntimeStatus status = Xash3dRuntimeStatus.inspect(context);
        if (!status.ready) {
            throw new EngineNotAvailableException("Xash3D runtime is not ready. " + status.summary());
        }
        try {
            Xash3dLaunchPlan plan = Xash3dLaunchPlan.create(request);
            Intent intent = new Intent();
            intent.setClassName(context, Xash3dRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra("basedir", plan.gameRoot.getAbsolutePath());
            intent.putExtra("gamedir", plan.baseGameDirectoryName);
            intent.putExtra("argv", plan.toArgumentString());
            intent.putExtra("usevolume", false);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            context.startActivity(intent);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 200) message = message.substring(0, 200);
            throw new EngineNotAvailableException("Could not launch Xash3D: " + message, e);
        }
    }
}
