package com.oagin.app.updates;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;

import com.oagin.app.storage.OAginLogger;

/** Handles Android PackageInstaller's confirmation and completion callbacks for an app update. */
public final class AppUpdateInstallReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        OAginLogger.initialize(context);
        if (intent == null) return;
        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS,
                PackageInstaller.STATUS_FAILURE);
        String message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);

        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirmation = intent.getParcelableExtra(Intent.EXTRA_INTENT);
            if (confirmation == null) {
                OAginLogger.error("APP_UPDATE_CONFIRMATION_MISSING",
                        "PackageInstaller did not provide its user-confirmation Intent.", null);
                return;
            }
            confirmation.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            try {
                context.startActivity(confirmation);
                OAginLogger.info("APP_UPDATE_CONFIRMATION_SHOWN",
                        "Android PackageInstaller is awaiting the user's approval.");
            } catch (RuntimeException failure) {
                OAginLogger.error("APP_UPDATE_CONFIRMATION_FAILED",
                        failure.getMessage(), failure);
            }
            return;
        }

        if (status == PackageInstaller.STATUS_SUCCESS) {
            OAginLogger.info("APP_UPDATE_INSTALL_SUCCESS",
                    "Android PackageInstaller completed the OAgin update.");
        } else {
            OAginLogger.error("APP_UPDATE_INSTALL_FAILED",
                    "status=" + status + " message=" + (message == null ? "" : message), null);
        }
    }
}
