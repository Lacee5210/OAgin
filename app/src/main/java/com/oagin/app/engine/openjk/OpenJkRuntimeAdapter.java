package com.oagin.app.engine.openjk;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;
import com.oagin.openjk.diagnostics.OpenJkProcessLog;

import java.io.File;
import java.io.IOException;
import java.util.List;

/** Fail-closed Android adapter for Jedi Outcast and Jedi Academy single-player. */
public final class OpenJkRuntimeAdapter implements EngineAdapter {
    private static final String TAG = "OAgin.Launch";
    private static volatile Context applicationContext;

    public static void initialize(Context context) {
        applicationContext = context == null ? null : context.getApplicationContext();
    }

    public OpenJkRuntimeStatus status() { return OpenJkRuntimeStatus.inspect(applicationContext); }
    public String runtimeStatus() { return status().summary(); }

    @Override public String id() { return OpenJkRuntimeSpec.ENGINE_ID; }
    @Override public String displayName() { return "OpenJK (Jedi Outcast / Jedi Academy Single Player + Jedi Academy Multiplayer)"; }
    @Override public boolean isRuntimeBundled() { return status().ready; }
    @Override public List<String> supportedGames() { return OpenJkRuntimeSpec.SUPPORTED_GAMES; }
    @Override public List<String> supportedModExtensions() { return OpenJkRuntimeSpec.SUPPORTED_MOD_EXTENSIONS; }

    @Override public void launch(EngineLaunchRequest request) throws EngineNotAvailableException {
        Context context = applicationContext;
        File processLog = OpenJkProcessLog.inGameRoot(request == null ? null : request.gameDirectory);
        OpenJkProcessLog.write(processLog, "INFO", "adapter.launch.begin",
                "gameId=" + (request == null ? "(missing)" : request.gameId)
                        + ", engineId=" + (request == null ? "(missing)" : request.engineId));
        OpenJkRuntimeStatus runtimeStatus = OpenJkRuntimeStatus.inspect(context);
        if (!runtimeStatus.ready) {
            String blocker = runtimeStatus.blockers.isEmpty() ? runtimeStatus.summary() : runtimeStatus.blockers.get(0);
            OpenJkProcessLog.write(processLog, "ERROR", "adapter.runtime.not_ready", blocker);
            throw new EngineNotAvailableException("OpenJK Android runtime is not ready. " + blocker);
        }
        try {
            OpenJkLaunchPlan plan = OpenJkLaunchPlan.create(request);
            File validatedLog = OpenJkProcessLog.inGameRoot(plan.gameRoot);
            OpenJkProcessLog.write(validatedLog, "INFO", "launch.plan.validated",
                    "variant=" + plan.engineVariant + ", gameRoot=" + plan.gameRoot.getAbsolutePath()
                            + ", baseDirectory=" + plan.baseDirectory.getAbsolutePath()
                            + ", homeDirectory=" + plan.homeDirectory.getAbsolutePath()
                            + ", nativeConsoleLog=" + new File(new File(plan.homeDirectory, "base"), "qconsole.log").getAbsolutePath()
                            + ", nativeLogfile=2");
            Intent intent = new Intent();
            intent.setClassName(context, OpenJkRuntimeSpec.GAME_ACTIVITY);
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_GAME_ID, plan.gameId);
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_GAME_ROOT, plan.gameRoot.getAbsolutePath());
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_BASE_DIRECTORY, plan.baseDirectory.getAbsolutePath());
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_HOME_DIRECTORY, plan.homeDirectory.getAbsolutePath());
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_ARGUMENTS, plan.arguments.toArray(new String[0]));
            intent.putExtra(OpenJkRuntimeSpec.EXTRA_LOG_FILE, validatedLog.getAbsolutePath());
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            OpenJkProcessLog.write(validatedLog, "INFO", "launch.activity.request",
                    "Starting " + OpenJkRuntimeSpec.GAME_ACTIVITY + " for " + plan.gameId);
            context.startActivity(intent);
            OpenJkProcessLog.write(validatedLog, "INFO", "launch.activity.request.returned",
                    "Android accepted the launch Activity request; native gameplay is not yet confirmed.");
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            String message = e.getMessage() == null ? "unknown launch error" : e.getMessage().replace('\n', ' ').replace('\r', ' ');
            if (message.length() > 220) message = message.substring(0, 220);
            OpenJkProcessLog.write(processLog, "ERROR", "adapter.launch.failed", message, e);
            Log.e(TAG, "OpenJK Activity hand-off failed: " + message, e);
            throw new EngineNotAvailableException("Could not launch OpenJK: " + message, e);
        } catch (RuntimeException e) {
            OpenJkProcessLog.write(processLog, "ERROR", "adapter.launch.runtime_exception",
                    e.getMessage(), e);
            Log.e(TAG, "OpenJK launch adapter failed.", e);
            throw e;
        }
    }
}
