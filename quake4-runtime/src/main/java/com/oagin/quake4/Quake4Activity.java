package com.oagin.quake4;

import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.Os;

import com.oagin.quake4.sdl.SDLActivity;

import java.io.File;
import java.io.IOException;
import java.util.Arrays;

/** OAgin's isolated SDL3 host; Android finger events are routed by openQ4's native SDL3 input path. */
public final class Quake4Activity extends SDLActivity {
    @Override protected String[] getLibraries() {
        // Keep the NDK r30 C++ ABI private to the :quake4 process.
        return new String[]{"OQ4Cxx", "SDL3", "quake4"};
    }

    @Override public void loadLibraries() {
        long loadStartedAt = SystemClock.elapsedRealtime();
        String[] libraries = getLibraries();
        Quake4ProcessDiagnostics.info("QUAKE4_NATIVE_LIBRARY_LOAD_START",
                "libraries=" + Arrays.toString(libraries)
                        + " nativeLibraryDir=" + getApplicationInfo().nativeLibraryDir);
        try {
            super.loadLibraries();
            Quake4ProcessDiagnostics.info("QUAKE4_NATIVE_LIBRARY_LOAD_OK",
                    "libraries=" + Arrays.toString(libraries)
                            + " elapsedMs=" + (SystemClock.elapsedRealtime() - loadStartedAt));
        } catch (RuntimeException | Error failure) {
            Quake4ProcessDiagnostics.error("QUAKE4_NATIVE_LIBRARY_LOAD_FAILED",
                    "libraries=" + Arrays.toString(libraries), failure);
            throw failure;
        }
    }

    /** No saved touch preference exists yet; let the engine apply its native defaults. */
    public float[] getTouchSetup() { return null; }
    public String getTouchLayout() { return null; }
    public String getInterfaceSetup() { return null; }

    /**
     * SDL creates its Android window as resizable. Its default orientation callback
     * can request FULL_USER when no orientation hint is supplied, overriding the
     * Activity's sensor-landscape manifest. Keep the renderer Surface in landscape.
     */
    @Override public void setOrientationBis(int w, int h, boolean resizable, String hint) {
        Quake4ProcessDiagnostics.info("QUAKE4_SDL_ORIENTATION_REQUEST",
                "window=" + w + "x" + h + " resizable=" + resizable
                        + " hint=" + String.valueOf(hint)
                        + " enforced=SCREEN_ORIENTATION_SENSOR_LANDSCAPE");
        runOnUiThread(this::applyLandscapeOrientation);
    }

    private void applyLandscapeOrientation() {
        int requested = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE;
        if (getRequestedOrientation() != requested) {
            setRequestedOrientation(requested);
        }
    }
    @Override protected String[] getArguments() {
        if (getIntent() == null) {
            Quake4ProcessDiagnostics.warn("QUAKE4_ARGUMENTS_MISSING", "Activity intent is null");
            return new String[0];
        }
        String dataPath = getIntent().getStringExtra(Quake4RuntimeSpec.EXTRA_DATA_DIRECTORY);
        String userPath = getIntent().getStringExtra(Quake4RuntimeSpec.EXTRA_USER_DIRECTORY);
        boolean multiplayer = getIntent().getBooleanExtra(Quake4RuntimeSpec.EXTRA_MULTIPLAYER, false);
        long preparationStartedAt = SystemClock.elapsedRealtime();
        Quake4ProcessDiagnostics.info("QUAKE4_ARGUMENT_PREPARATION_START",
                "mode=" + (multiplayer ? "multiplayer" : "singleplayer")
                        + " hasDataPath=" + (dataPath != null)
                        + " hasUserPath=" + (userPath != null));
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
            Quake4ProcessDiagnostics.setEngineLogDirectory(logs);

            // openQ4 keeps a failed display transaction for diagnosis. If the previous
            // engine log proves that exact recovery failed, quarantine only that journal
            // so openQ4 can start from its last saved settings on this launch.
            File recoveryBackup = Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user);
            if (recoveryBackup != null) {
                Quake4ProcessDiagnostics.warn("QUAKE4_SETTINGS_RECOVERY_ARCHIVED",
                        "reason=previous_display_recovery_failed backup=" + recoveryBackup.getAbsolutePath()
                                + " preservedBytes=" + recoveryBackup.length());
            }

            // The openQ4 runtime overlay is in the installed Core, not in fs_basepath.
            // openQ4 resolves this content through its standard fs_cdpath search root.
            // The pinned Android engine resolves its default retail path from Posix_Cwd().
            // Match that native host contract: cwd and fs_basepath both point to the folder
            // that contains q4base/, never to q4base/ itself.
            setWorkingDirectory(data);
            // The pinned Android Sys_DefaultCDPath() reads OPENQ4_CONTENT_ROOT. This is
            // the installed Core assets root containing baseoq4/, not the retail path.
            long coreVerificationStartedAt = SystemClock.elapsedRealtime();
            File appFilesDirectory = getFilesDir();
            Quake4ProcessDiagnostics.info("QUAKE4_PRIVATE_FILES_ROOT",
                    "path=" + appFilesDirectory.getAbsolutePath()
                            + " canonical=" + appFilesDirectory.getCanonicalPath());
            Quake4ProcessDiagnostics.info("QUAKE4_CORE_CONTENT_VERIFY_START",
                    "coreRoot=oagin/engine-cores/quake4");
            File contentRoot = Quake4PackageStorage.verifyInstalledCoreContent(appFilesDirectory);
            Quake4ProcessDiagnostics.info("QUAKE4_CORE_CONTENT_VERIFY_OK",
                    "elapsedMs=" + (SystemClock.elapsedRealtime() - coreVerificationStartedAt)
                            + " contentRoot=" + contentRoot.getAbsolutePath());
            String nativeLibraryDirectory = getApplicationInfo().nativeLibraryDir;
            setEnvironmentVariable("OPENQ4_SAVE_ROOT", user.getAbsolutePath());
            setEnvironmentVariable("OPENQ4_NATIVE_LIBS", nativeLibraryDirectory);
            setEnvironmentVariable("OPENQ4_CONTENT_ROOT", contentRoot.getAbsolutePath());
            // openQ4 handles native SDL_EVENT_FINGER_* events itself. Disable SDL's
            // synthesized touch/mouse and reverse mouse/touch streams so one finger
            // cannot generate two competing menu pointers or clicks.
            setEnvironmentVariable("SDL_TOUCH_MOUSE_EVENTS", "0");
            setEnvironmentVariable("SDL_MOUSE_TOUCH_EVENTS", "0");
            setEnvironmentVariable("SDL_EVENT_LOGGING", "2");

            // Pin Android playback to the platform backend. The Core build requires
            // OpenSL, preventing a silent fallback to WaveFile or Null output.
            setEnvironmentVariable("ALSOFT_DRIVERS", "opensl");
            setEnvironmentVariable("ALSOFT_LOGLEVEL", "3");
            setEnvironmentVariable("ALSOFT_LOGFILE", new File(logs, "openal-soft.log").getAbsolutePath());
            logAndroidAudioDevices();
            Quake4ProcessDiagnostics.info("QUAKE4_INPUT_AUDIO_POLICY",
                    "SDL_TOUCH_MOUSE_EVENTS=0 SDL_MOUSE_TOUCH_EVENTS=0 SDL_EVENT_LOGGING=2"
                            + " ALSOFT_DRIVERS=opensl"
                            + " ALSOFT_LOGLEVEL=3"
                            + " ALSOFT_LOGFILE=" + new File(logs, "openal-soft.log").getAbsolutePath());

            String[] arguments = new String[]{
                    "+set", "fs_basepath", data.getAbsolutePath(),
                    "+set", "fs_savepath", user.getAbsolutePath(),
                    "+set", "fs_cachepath", cache.getAbsolutePath(),
                    "+set", "fs_game", "baseoq4",
                    "+set", "si_gameType", multiplayer ? "DM" : "singleplayer",
                    "+set", "ui_autoJoin", "0",
                    // Keep the native SDL3 finger-to-menu path enabled even if an old
                    // per-profile openQ4 config contains an earlier input preference.
                    "+set", "in_touchscreen", "1",
                    // An old per-profile config may still contain a no-sound setting
                    // or a muted master level. The requested Android runtime must be audible.
                    "+set", "s_noSound", "0",
                    "+set", "s_volume", "0.5",
                    "+set", "s_useOpenAL", "1",
                    // Android foreground/background is controlled by the Activity lifecycle,
                    // not SDL's desktop INPUT_FOCUS flag. Avoid nulling the sound world when
                    // Android does not report that desktop-style window flag.
                    "+set", "s_muteUnfocused", "0",
                    "+set", "r_renderApi", "gles",
                    "+set", "r_renderer", "glesd3",
                    // Android already owns an immersive fullscreen Surface. Keep SDL's
                    // renderer windowed so it does not switch display modes or recreate
                    // the native surface independently of the Activity orientation.
                    "+set", "r_fullscreen", "0",
                    "+set", "in_tty", "0",
                    "+set", "logFile", "2",
                    "+set", "logFileName", "logs/openq4.log"
            };
            Quake4ProcessDiagnostics.info("QUAKE4_ARGUMENTS_READY",
                    "mode=" + (multiplayer ? "multiplayer" : "singleplayer")
                            + " processWorkingDirectory=" + data.getAbsolutePath()
                            + " fs_basepath=" + data.getAbsolutePath()
                            + " fs_cdpathEnv=" + contentRoot.getAbsolutePath()
                            + " fs_savepath=" + user.getAbsolutePath()
                            + " fs_cachepath=" + cache.getAbsolutePath()
                            + " nativeLibraryDir=" + nativeLibraryDirectory
                            + " stagedQ4base=" + q4base.isDirectory()
                            + " rendererFullscreen=false"
                            + " surfaceOwner=AndroidActivity"
                            + " commandArgumentCount=" + arguments.length
                            + " preparationElapsedMs=" + (SystemClock.elapsedRealtime() - preparationStartedAt));
            return arguments;
        } catch (IOException | RuntimeException failure) {
            Quake4ProcessDiagnostics.error("QUAKE4_ARGUMENT_PREPARATION_FAILED",
                    "mode=" + (multiplayer ? "multiplayer" : "singleplayer")
                            + " elapsedMs=" + (SystemClock.elapsedRealtime() - preparationStartedAt), failure);
            throw new IllegalStateException("Could not prepare Quake 4 profile storage.", failure);
        }
    }

    /** SDL invokes this on its dedicated thread after the Surface becomes ready. */
    @Override protected void main() {
        Quake4ProcessDiagnostics.info("QUAKE4_SDL_MAIN_ENTER", "thread=" + Thread.currentThread().getName());
        try {
            super.main();
            Quake4ProcessDiagnostics.info("QUAKE4_SDL_MAIN_RETURNED",
                    "nativeRunMainReturned=true; inspect the engine log for its exit reason");
        } catch (RuntimeException | Error failure) {
            Quake4ProcessDiagnostics.error("QUAKE4_SDL_MAIN_FAILED",
                    "thread=" + Thread.currentThread().getName(), failure);
            throw failure;
        }
    }

    private static native int nativeChdir(String path);

    private static void setWorkingDirectory(File directory) throws IOException {
        String path = directory.getAbsolutePath();
        try {
            // android.system.Os has no public chdir() API. Reuse the APK-owned JNI host,
            // already built and packaged by the app module, to call libc chdir() in this process.
            System.loadLibrary("oagin_core_host");
            int errorNumber = nativeChdir(path);
            if (errorNumber != 0) {
                throw new IOException("Could not set Quake 4 process working directory: "
                        + path + " (errno=" + errorNumber + ")");
            }
            Quake4ProcessDiagnostics.info("QUAKE4_WORKING_DIRECTORY_SET", "path=" + path);
        } catch (UnsatisfiedLinkError failure) {
            throw new IOException("Could not load the OAgin native working-directory helper.", failure);
        }
    }

    private void logAndroidAudioDevices() {
        try {
            android.media.AudioManager audioManager =
                    (android.media.AudioManager) getSystemService(AUDIO_SERVICE);
            if (audioManager == null) {
                Quake4ProcessDiagnostics.warn("QUAKE4_ANDROID_AUDIO_DEVICES",
                        "AudioManager unavailable");
                return;
            }
            StringBuilder details = new StringBuilder();
            int musicStreamVolume = audioManager.getStreamVolume(android.media.AudioManager.STREAM_MUSIC);
            int musicStreamMax = audioManager.getStreamMaxVolume(android.media.AudioManager.STREAM_MUSIC);
            details.append("outputSampleRate=")
                    .append(audioManager.getProperty(android.media.AudioManager.PROPERTY_OUTPUT_SAMPLE_RATE))
                    .append(" outputFramesPerBuffer=")
                    .append(audioManager.getProperty(android.media.AudioManager.PROPERTY_OUTPUT_FRAMES_PER_BUFFER))
                    .append(" musicStreamVolume=")
                    .append(musicStreamVolume)
                    .append(" musicStreamMax=")
                    .append(musicStreamMax)
                    .append(" musicActive=")
                    .append(audioManager.isMusicActive())
                    .append(" audioMode=")
                    .append(audioManager.getMode());
            for (android.media.AudioDeviceInfo device :
                    audioManager.getDevices(android.media.AudioManager.GET_DEVICES_OUTPUTS)) {
                details.append(" [id=").append(device.getId())
                        .append(" type=").append(device.getType())
                        .append(" sink=").append(device.isSink())
                        .append(" name=").append(device.getProductName())
                        .append(" rates=").append(Arrays.toString(device.getSampleRates()))
                        .append(" channels=").append(Arrays.toString(device.getChannelCounts()))
                        .append("]");
            }
            Quake4ProcessDiagnostics.info("QUAKE4_ANDROID_AUDIO_DEVICES", details.toString());
            if (musicStreamVolume == 0) {
                Quake4ProcessDiagnostics.warn("QUAKE4_ANDROID_MEDIA_MUTED",
                        "Android STREAM_MUSIC volume is 0/" + musicStreamMax
                                + "; press Volume Up while Quake 4 is foregrounded.");
            }
        } catch (RuntimeException failure) {
            Quake4ProcessDiagnostics.error("QUAKE4_ANDROID_AUDIO_DEVICES",
                    "Could not enumerate Android output devices", failure);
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

    private void logOaginApplicationVersion() {
        try {
            PackageInfo app = getPackageManager().getPackageInfo(getPackageName(), 0);
            Quake4ProcessDiagnostics.info("QUAKE4_APP_VERSION",
                    "package=" + getPackageName()
                            + " versionName=" + app.versionName
                            + " versionCode=" + app.getLongVersionCode());
        } catch (PackageManager.NameNotFoundException failure) {
            Quake4ProcessDiagnostics.error("QUAKE4_APP_VERSION_UNAVAILABLE",
                    "package=" + getPackageName(), failure);
        }
    }

    @Override protected void onCreate(Bundle state) {
        Quake4ProcessDiagnostics.initialize(this);
        logOaginApplicationVersion();
        Quake4ProcessDiagnostics.info("QUAKE4_ACTIVITY_CREATE_BEGIN",
                "device=" + android.os.Build.MANUFACTURER + "/" + android.os.Build.MODEL
                        + " sdk=" + android.os.Build.VERSION.SDK_INT
                        + " process=" + android.os.Process.myPid()
                        + " nativeLibraryDir=" + getApplicationInfo().nativeLibraryDir);
        super.onCreate(state);
        // Keep Android's hardware volume keys on the media stream while the game is active.
        setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);
        Quake4ProcessDiagnostics.info("QUAKE4_MEDIA_VOLUME_CONTROL_STREAM", "stream=STREAM_MUSIC");
        applyLandscapeOrientation();
        getWindow().getDecorView().setSystemUiVisibility(5894 | 512 | 1024);
        Quake4ProcessDiagnostics.info("QUAKE4_ACTIVITY_CREATE_RETURNED", "sdlActivitySetupReturned=true");
    }

    @Override protected void onResume() {
        super.onResume();
        applyLandscapeOrientation();
        Quake4ProcessDiagnostics.info("QUAKE4_ACTIVITY_RESUMED", "surfaceLifecycleAwaiting=true");
    }

    @Override public void onConfigurationChanged(Configuration configuration) {
        super.onConfigurationChanged(configuration);
        Quake4ProcessDiagnostics.info("QUAKE4_CONFIGURATION_CHANGED",
                "orientation=" + configuration.orientation
                        + " widthDp=" + configuration.screenWidthDp
                        + " heightDp=" + configuration.screenHeightDp
                        + " densityDpi=" + configuration.densityDpi);
        applyLandscapeOrientation();
    }

    @Override protected void onPause() {
        Quake4ProcessDiagnostics.info("QUAKE4_ACTIVITY_PAUSING", "finishing=" + isFinishing());
        super.onPause();
        Quake4ProcessDiagnostics.captureLiveEngineLogs("activity-paused");
    }

    @Override protected void onDestroy() {
        Quake4ProcessDiagnostics.info("QUAKE4_ACTIVITY_DESTROYING", "finishing=" + isFinishing());
        try {
            super.onDestroy();
        } finally {
            Quake4ProcessDiagnostics.captureLiveEngineLogs("activity-destroyed");
        }
    }
}
