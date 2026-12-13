package com.oagin.app.storage;

import android.content.Context;
import android.os.Build;
import android.os.Environment;

import java.io.File;
import java.io.IOException;

/** Android permission gate and entry point for OAgin's user-visible shared-storage folders. */
public final class OAginPublicStorage {
    private OAginPublicStorage() { }

    /** All-files access is a special app permission on Android 11 and later. */
    public static boolean hasAccess(Context context) {
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.R && Environment.isExternalStorageManager();
    }

    public static File rootDirectory(Context context) {
        return new File(Environment.getExternalStorageDirectory(), OAginStorageLayout.ROOT_NAME);
    }

    public static File ensureCreated(Context context) throws IOException {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
            throw new IOException("Automatic shared-root setup requires Android 11 or later; use the game-folder picker on Android 10.");
        }
        if (!hasAccess(context)) {
            throw new IOException("OAgin needs the Android 'Allow access to manage all files' setting to create its shared game folder.");
        }
        if (!Environment.MEDIA_MOUNTED.equals(Environment.getExternalStorageState())) {
            throw new IOException("Android shared storage is not mounted for reading and writing.");
        }
        try {
            return OAginStorageLayout.ensureStructure(Environment.getExternalStorageDirectory());
        } catch (SecurityException failure) {
            throw new IOException("Android denied access to the shared OAgin folder.", failure);
        }
    }
}
