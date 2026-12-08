package com.oagin.serioussam;

import android.app.AlertDialog;
import android.widget.EditText;
import android.widget.Toast;

import java.lang.ref.WeakReference;

/** Static Java callbacks resolved by Serious Engine's JNI_OnLoad implementation. */
public final class NativeEvents {
    private static volatile WeakReference<SeriousSamActivity> activityRef = new WeakReference<>(null);

    private NativeEvents() { }

    static void attach(SeriousSamActivity activity) {
        activityRef = new WeakReference<>(activity);
    }

    static void detach(SeriousSamActivity activity) {
        if (activityRef.get() == activity) activityRef.clear();
    }

    public static void reportError(boolean fatal, String message) {
        SeriousSamActivity activity = activityRef.get();
        if (activity == null) return;
        activity.runOnUiThread(() -> {
            Toast.makeText(activity, message == null ? "Serious Sam engine error" : message,
                    Toast.LENGTH_LONG).show();
            if (fatal) activity.finish();
        });
    }

    public static void reportStateChange(int state, int bombs) {
        SeriousSamActivity activity = activityRef.get();
        if (activity != null) activity.onNativeStateChanged(state, bombs);
    }

    public static void openSettings() {
        SeriousSamActivity activity = activityRef.get();
        if (activity == null) return;
        activity.runOnUiThread(() -> new AlertDialog.Builder(activity)
                .setTitle("Serious Sam")
                .setMessage("Use the in-game options menu to change engine settings.")
                .setPositiveButton(android.R.string.ok, null)
                .show());
    }

    public static void requestRestard() {
        SeriousSamActivity activity = activityRef.get();
        if (activity != null) activity.runOnUiThread(() -> activity.showRuntimeMessage(
                "The engine requested a restart. Exit and relaunch the game profile to apply it."));
    }

    public static void requestExit() {
        SeriousSamActivity activity = activityRef.get();
        if (activity != null) {
            // Mark this synchronously before scheduling finish, so onDestroy does
            // not enqueue a second Quit command after the native thread has exited.
            activity.markNativeEngineExited();
            activity.runOnUiThread(activity::finish);
        }
    }

    public static void editText(String defaultText) {
        SeriousSamActivity activity = activityRef.get();
        if (activity == null) return;
        activity.runOnUiThread(() -> {
            EditText input = new EditText(activity);
            input.setSingleLine(true);
            input.setText(defaultText == null ? "" : defaultText);
            new AlertDialog.Builder(activity)
                    .setTitle("Enter text")
                    .setView(input)
                    .setPositiveButton(android.R.string.ok,
                            (dialog, which) -> activity.confirmEditText(input.getText().toString()))
                    .setNegativeButton(android.R.string.cancel,
                            (dialog, which) -> activity.cancelEditText())
                    .setOnCancelListener(dialog -> activity.cancelEditText())
                    .show();
        });
    }
}
