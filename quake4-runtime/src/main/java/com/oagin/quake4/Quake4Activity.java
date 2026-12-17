package com.oagin.quake4;

import android.os.Bundle;
import android.system.ErrnoException;
import android.system.Os;

import com.oagin.quake4.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;

/** OAgin's isolated SDL3 host; native Quake 4 input also supplies the first-party touch HUD. */
public final class Quake4Activity extends SDLActivity {
    @Override protected String[] getLibraries() {
        // Keep the NDK r30 C++ ABI private to the :quake4 process.
        return new String[]{"OQ4Cxx", "SDL3", "quake4"};
    }

    /** No saved touch preference exists yet; let the engine apply its native defaults. */
    public float[] getTouchSetup() { return null; }
    public String getTouchLayout() { return null; }
    public String getInterfaceSetup() { return null; }

    @Override protected String[] getArguments() {
        if (getIntent() == null) return new String[0];
        String dataPath = getIntent().getStringExtra(Quake4RuntimeSpec.EXTRA_DATA_DIRECTORY);
        String userPath = getIntent().getStringExtra(Quake4RuntimeSpec.EXTRA_USER_DIRECTORY);
        boolean multiplayer = getIntent().getBooleanExtra(Quake4RuntimeSpec.EXTRA_MULTIPLAYER, false);
        try {
            File data = requirePrivateDirectory(dataPath, "game-incoming");
            File user = requirePrivateDirectory(userPath, "user-data");
            File q4base = new File(data, "q4base").getCanonicalFile();
            if (!q4base.isDirectory() || !q4base.getPath().startsWith(data.getCanonicalPath() + File.separator)) {
                throw new IOException("The staged q4base directory is unavailable.");
            }
            File save = new File(user, "saves");
            File logs = new File(user, "logs");
            File cache = new File(getCacheDir(), "quake4");
            requireDirectory(save); requireDirectory(logs); requireDirectory(cache);
            // The redistributable overlay is read from the installed Quake 4 Core; no APK asset copy remains.
            File contentRoot = Quake4PackageStorage.verifyInstalledCoreContent(getFilesDir());
            setEnvironmentVariable("OPENQ4_SAVE_ROOT", user.getAbsolutePath());
            setEnvironmentVariable("OPENQ4_NATIVE_LIBS", getApplicationInfo().nativeLibraryDir);
            setEnvironmentVariable("OPENQ4_CONTENT_ROOT", contentRoot.getAbsolutePath());
            return new String[]{
                    "+set", "fs_basepath", data.getAbsolutePath(),
                    "+set", "fs_savepath", user.getAbsolutePath(),
                    "+set", "fs_cachepath", cache.getAbsolutePath(),
                    "+set", "fs_game", "baseoq4",
                    "+set", "si_gameType", multiplayer ? "DM" : "singleplayer",
                    "+set", "ui_autoJoin", "0",
                    "+set", "r_renderApi", "gles",
                    "+set", "r_renderer", "glesd3",
                    "+set", "r_fullscreen", "1",
                    "+set", "in_tty", "0",
                    "+set", "logFile", "2",
                    "+set", "logFileName", "logs/openq4.log"
            };
        } catch (IOException failure) {
            throw new IllegalStateException("Could not prepare Quake 4 profile storage.", failure);
        }
    }

    private static void setEnvironmentVariable(String name, String value) throws IOException {
        try {
            Os.setenv(name, value, true);
        } catch (ErrnoException failure) {
            throw new IOException("Could not set Quake 4 environment variable: " + name, failure);
        }
    }

    private File requirePrivateDirectory(String path, String expectedName) throws IOException {
        if (path == null || path.isEmpty()) throw new IOException("The private Quake 4 " + expectedName + " path is missing.");
        File candidate = new File(path).getCanonicalFile();
        File allowed = new File(getFilesDir(), "oagin/runtime-staging/quake4_quake4").getCanonicalFile();
        if (!candidate.getName().equals(expectedName) ||
                !candidate.getPath().startsWith(allowed.getPath() + File.separator) || !candidate.isDirectory()) {
            throw new IOException("The Quake 4 " + expectedName + " path is outside the OAgin profile.");
        }
        return candidate;
    }

    private static void requireDirectory(File directory) throws IOException {
        if (!directory.isDirectory() && !directory.mkdirs() && !directory.isDirectory()) {
            throw new IOException("Could not create Quake 4 directory: " + directory.getName());
        }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().getDecorView().setSystemUiVisibility(5894 | 512 | 1024);
    }
}
