package com.oagin.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.view.WindowInsets;
import android.os.Build;
import android.provider.Settings;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import com.oagin.app.catalog.GameCatalog;
import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.catalog.JediGameDataInspector;
import com.oagin.app.catalog.GameDetectionResult;
import com.oagin.app.engine.EngineAdapter;
import com.oagin.app.engine.EngineDescriptor;
import com.oagin.app.engine.EngineLaunchRequest;
import com.oagin.app.engine.EngineNotAvailableException;
import com.oagin.app.engine.EngineRegistry;
import com.oagin.app.engine.CorePluginEngineAdapter;
import com.oagin.app.engine.CorePluginRegistry;
import com.oagin.app.engine.gzdoom.GzdoomRuntimeAdapter;
import com.oagin.app.engine.gzdoom.GzdoomRuntimeStatus;
import com.oagin.app.engine.fteqw.FteqwLaunchPlan;
import com.oagin.app.engine.fteqw.FteqwRuntimeAdapter;
import com.oagin.app.engine.xash3d.Xash3dLaunchPlan;
import com.oagin.app.engine.xash3d.Xash3dRuntimeAdapter;
import com.oagin.app.engine.openjk.OpenJkLaunchPlan;
import com.oagin.app.engine.openjk.OpenJkGameDataStager;
import com.oagin.app.engine.openjk.OpenJkProfileDataStore;
import com.oagin.app.engine.openjk.OpenJkRuntimeAdapter;
import com.oagin.app.engine.openjk.OpenJkRuntimeStatus;
import com.oagin.app.engine.chocolate.ChocolateDoomRuntimeAdapter;
import com.oagin.app.engine.chocolate.ChocolateDoomRuntimeStatus;
import com.oagin.app.engine.uhexen2.UHexen2RuntimeAdapter;
import com.oagin.app.engine.uhexen2.UHexen2RuntimeStatus;
import com.oagin.app.engine.serioussam.SeriousSamRuntimeAdapter;
import com.oagin.app.engine.serioussam.SeriousSamRuntimeStatus;
import com.oagin.app.engine.quakespasm.QuakeSpasmRuntimeAdapter;
import com.oagin.app.engine.quakespasm.QuakeSpasmRuntimeStatus;
import com.oagin.app.engine.quakespasm.QuakeSpasmRuntimeSpec;
import com.oagin.app.engine.ioquake3.Ioquake3RuntimeAdapter;
import com.oagin.app.engine.ioquake3.Ioquake3RuntimeSpec;
import com.oagin.app.engine.ioquake3.Ioquake3RuntimeStatus;
import com.oagin.app.engine.dhewm3.Dhewm3RuntimeAdapter;
import com.oagin.app.engine.dhewm3.Dhewm3RuntimeStatus;
import com.oagin.app.engine.yamagi.YamagiRuntimeAdapter;
import com.oagin.app.engine.q2repro.Q2ReproRuntimeAdapter;
import com.oagin.app.engine.q2repro.Q2ReproRuntimeStatus;
import com.oagin.app.engine.yamagi.YamagiRuntimeStatus;
import com.oagin.app.engine.quake4.Quake4RuntimeAdapter;
import com.oagin.app.engine.quake4.Quake4ProcessExitReporter;
import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeAdapter;
import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeStatus;
import com.oagin.app.engine.doom3bfg.BfgProcessExitReporter;
import com.oagin.app.engine.outlast.OutlastRuntimeAdapter;
import com.oagin.app.engine.rtcw.RtcwRuntimeAdapter;
import com.oagin.app.engine.rtcw.RtcwGameDataStager;
import com.oagin.app.engine.rtcw.RtcwRuntimeStatus;
import com.oagin.app.engine.outlast.OutlastRuntimeStatus;
import com.oagin.app.engine.outlast.OutlastDataCompatibility;
import com.oagin.app.engine.outlast.OutlastGameDataInspector;
import com.oagin.app.engine.quake4.Quake4RuntimeStatus;
import com.oagin.quake4.Quake4RuntimeSpec;
import com.oagin.app.engine.xash3d.Xash3dRuntimeStatus;
import com.oagin.app.engine.fteqw.FteqwRuntimeStatus;
import com.oagin.app.mods.ModRepository;
import com.oagin.app.mods.ModFileInspector;
import com.oagin.app.mods.LaunchReadinessAnalyzer;
import com.oagin.app.storage.StorageRepository;
import com.oagin.app.storage.GameLibraryCache;
import com.oagin.app.cores.CoreRelease;
import com.oagin.app.cores.CoreGameDirectoryProvisioner;
import com.oagin.app.cores.CorePluginDescriptor;
import com.oagin.app.cores.EngineCoreInstaller;
import com.oagin.app.cores.EngineCoreLoader;
import com.oagin.app.cores.GitHubCoreRepository;
import com.oagin.app.storage.OAginLogger;
import com.oagin.app.storage.OAginPublicStorage;
import com.oagin.app.updates.AppUpdateRelease;
import com.oagin.app.updates.AppUpdateRepository;
import com.oagin.app.updates.AppUpdateInstallReceiver;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final int REQ_GAME_TREE = 1001;
    private static final int REQ_DATA_FILES = 1002;
    private static final int REQ_MOD_FILES = 1003;
    private static final int REQ_PROFILE_EXPORT = 1004;
    private static final int REQ_PROFILE_IMPORT = 1005;
    private static final int REQ_MOD_RELINK = 1006;
    private static final int MAX_PROFILE_FILE_BYTES = 1_000_000;

    // OASYS Terminal visual system: near-black surfaces, amber structure, cyan uplink accents.
    private static final int BG = 0xFF030303;
    private static final int PANEL = 0xFF0A0908;
    private static final int PANEL_ALT = 0xFF12100D;
    private static final int TEXT = 0xFFFF9A22;
    private static final int MUTED = 0xFF8A642F;
    private static final int ORANGE = 0xFFFF9100;
    private static final int CYAN = 0xFF00EAF5;
    private static final int MAGENTA = 0xFFFF4FD8;
    private static final int GREEN = 0xFF55D98C;
    private static final int RED = 0xFFFF2638;
    private static final int PANEL_EDGE = 0xFF604016;
    private static final int ORANGE_EDGE = 0xFFFFB33C;

    private LinearLayout root;
    private LinearLayout content;
    private String currentTab = "library";
    private String selectedGameId = "doom2";
    private String selectedEngineId = "gzdoom";
    private String selectedProfileId;
    private String pendingProfileId;
    private String pendingExportProfileJson;
    private String pendingRelinkProfileId;
    private String pendingRelinkModId;
    private Map<String, String> detectedGames = Collections.emptyMap();
    private Map<String, GameDetectionResult> detectionResults = Collections.emptyMap();
    private List<StorageRepository.FileEntry> scannedFiles = new ArrayList<>();
    private String libraryScanError;
    private String libraryDetectionWarning;
    private int scannedRegularFileCount;
    private int scannedDirectoryCount;
    private int manualFileCount;
    private long libraryScannedAt;
    private String librarySourceKey;
    private boolean libraryScanInProgress;
    private boolean libraryCacheLoaded;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final ExecutorService coreExecutor = Executors.newSingleThreadExecutor();
    private final java.util.concurrent.atomic.AtomicBoolean coreDirectoryProvisioningInProgress =
            new java.util.concurrent.atomic.AtomicBoolean(false);
    private volatile String lastCoreDirectoryAccessFingerprint = "";
    private final ExecutorService runtimeStatusExecutor = Executors.newSingleThreadExecutor();
    private final Map<String, RuntimeUiStatus> engineRuntimeStatusCache = new java.util.concurrent.ConcurrentHashMap<>();
    private volatile boolean runtimeStatusScanInProgress;
    private volatile boolean runtimeStatusesLoaded;
    // Incremented after Core activation so a pre-install background scan cannot overwrite fresh readiness.
    private volatile long runtimeStatusGeneration;

    private static final class RuntimeUiStatus {
        final boolean ready;
        final String summary;
        RuntimeUiStatus(boolean ready, String summary) {
            this.ready = ready;
            this.summary = summary == null ? "No runtime summary is available." : summary;
        }
    }
    private List<CoreRelease> coreReleases = new ArrayList<>();
    private boolean coreCatalogLoading;
    private boolean coreCatalogChecked;
    private String coreStoreMessage = "Connect to the configured GitHub repository to check for Core updates.";
    private final Map<String, String> coreInstallMessages = new java.util.concurrent.ConcurrentHashMap<>();
    private final ExecutorService appUpdateExecutor = Executors.newSingleThreadExecutor();
    private AppUpdateRelease appUpdateRelease;
    private java.io.File downloadedAppUpdate;
    private boolean appUpdateChecking;
    private boolean appUpdateAvailable;
    private boolean appUpdateDownloading;
    private boolean appUpdateDownloadReady;
    private boolean appUpdateAwaitingInstallPermission;
    private boolean appUpdateInstallInProgress;
    private int appUpdateProgressPercent;
    private long lastAppUpdateProgressUiUpdate;
    private String appUpdateMessage = "OAgin checks the official GitHub release for APK updates automatically.";
    private volatile long lastCoreProgressUiUpdate;
    // Prevent a second tap from clearing the same profile's game-incoming tree while the first launch is being handed to the isolated BFG process.
    private boolean doom3BfgLaunchInProgress;
    private boolean outlastLaunchInProgress;
    private boolean gameLaunchInProgress;
    private Dialog launchLoadingDialog;
    private TextView launchLoadingDetail;
    private volatile long lastLaunchProgressUiUpdate;
    private StorageRepository storage;
    private ModRepository mods;
    private boolean sharedStorageReady;
    private boolean sharedStoragePromptShown;

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        OAginLogger.initialize(this);
        scheduleStorageCleanup();
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            getWindow().getDecorView().setSystemUiVisibility(0);
        } else {
            // setDecorFitsSystemWindows() is API 30+. Use the equivalent legacy layout flags on Android 10.
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_LAYOUT_STABLE |
                    View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN |
                    View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
        GzdoomRuntimeAdapter.initialize(getApplicationContext());
        FteqwRuntimeAdapter.initialize(getApplicationContext());
        Xash3dRuntimeAdapter.initialize(getApplicationContext());
        OpenJkRuntimeAdapter.initialize(getApplicationContext());
        ChocolateDoomRuntimeAdapter.initialize(getApplicationContext());
        UHexen2RuntimeAdapter.initialize(getApplicationContext());
        SeriousSamRuntimeAdapter.initialize(getApplicationContext());
        QuakeSpasmRuntimeAdapter.initialize(getApplicationContext());
        Ioquake3RuntimeAdapter.initialize(getApplicationContext());
        Dhewm3RuntimeAdapter.initialize(getApplicationContext());
        YamagiRuntimeAdapter.initialize(getApplicationContext());
        Q2ReproRuntimeAdapter.initialize(getApplicationContext());
        Quake4RuntimeAdapter.initialize(getApplicationContext());
        Doom3BfgRuntimeAdapter.initialize(getApplicationContext());
        OutlastRuntimeAdapter.initialize(getApplicationContext());
        RtcwRuntimeAdapter.initialize(getApplicationContext());
        // Installed Core Host ABI v1 plugins register without adding Java/Gradle modules to this APK.
        CorePluginRegistry.refresh(getApplicationContext());
        storage = new StorageRepository(this);
        mods = new ModRepository(this);
        provisionInstalledCoreGameDirectories();
        buildShell();
        promptForOaginSharedStorageAccess();
        loadCachedLibraryOrScan(false, false);
        requestRuntimeStatusRefresh(false);
        checkForAppUpdates(false);
    }

    private void scheduleStorageCleanup() {
        coreExecutor.execute(() -> {
            int removed = EngineCoreInstaller.cleanupObsoleteInstallations(getApplicationContext());
            if (removed > 0) {
                OAginLogger.info("ENGINE_CORE_STORAGE_CLEANUP",
                        "removedObsoleteDirectories=" + removed);
            }
        });
        // Run before the automatic release check on the same single-thread executor.
        appUpdateExecutor.execute(() -> {
            try {
                int removed = AppUpdateRepository.cleanupDownloadedApks(getApplicationContext());
                if (removed > 0) {
                    OAginLogger.info("APP_UPDATE_STORAGE_CLEANUP",
                            "removedObsoleteApkDownloads=" + removed);
                }
            } catch (IOException failure) {
                OAginLogger.warn("APP_UPDATE_STORAGE_CLEANUP_FAILED", safeError(failure.getMessage()));
            }
        });
    }

    @Override protected void onResume() {
        super.onResume();
        // The isolated native BFG process can die while the launcher process remains alive.
        BfgProcessExitReporter.capture(this);
        // Quake 4 also runs in a separate process; capture its Android exit trace and openQ4 log.
        Quake4ProcessExitReporter.capture(this);
        if (!OAginPublicStorage.hasAccess(this)) {
            if (sharedStorageReady) {
                OAginLogger.warn("SHARED_STORAGE_PERMISSION_REVOKED",
                        "Shared OAgin folder access is no longer available.");
            }
            sharedStorageReady = false;
        } else {
            try {
                java.io.File sharedRoot = OAginPublicStorage.ensureCreated(this);
                if (!sharedStorageReady) {
                    sharedStorageReady = true;
                    OAginLogger.onSharedStorageReady(this);
                    OAginLogger.info("SHARED_STORAGE_INITIALIZED",
                            "path=" + sharedRoot.getAbsolutePath());
                    if ("settings".equals(currentTab) && content != null) renderTab();
                }
            } catch (IOException failure) {
                sharedStorageReady = false;
                OAginLogger.error("SHARED_STORAGE_SETUP_FAILED", failure.getMessage(), failure);
            }
        }
        // Retry deferred Core folder provisioning when the storage permission or SAF destination changes.
        provisionInstalledCoreGameDirectories();
        handleAppUpdatePermissionReturn();
        // Reuse the saved index. A full disk/SAF traversal is started only when
        // the source permissions or selected folders changed; external file copies
        // can be picked up with the explicit SCAN LIBRARY action.
        ensureLibraryCacheCurrent();
    }

    private void promptForOaginSharedStorageAccess() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R
                || OAginPublicStorage.hasAccess(this) || sharedStoragePromptShown) return;
        android.content.SharedPreferences prefs = getSharedPreferences("oagin_shared_storage", MODE_PRIVATE);
        if (prefs.getBoolean("permission_prompted", false)) return;
        prefs.edit().putBoolean("permission_prompted", true).apply();
        sharedStoragePromptShown = true;
        root.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            new AlertDialog.Builder(this)
                    .setTitle("Set up shared OAgin folder")
                    .setMessage("Android requires one-time 'Allow access to manage all files' approval so OAgin can create /storage/emulated/0/OAgin, scan Games and save Logs/oagin.log. Game data is still copied into private profiles before an engine starts. You can continue using the existing folder picker if you skip this.")
                    .setPositiveButton("OPEN SETTINGS", (dialog, which) -> openSharedStorageSettings())
                    .setNegativeButton("NOT NOW", (dialog, which) ->
                            OAginLogger.warn("SHARED_STORAGE_PERMISSION_DEFERRED",
                                    "The user chose not to grant all-files access yet."))
                    .show();
        });
    }

    private void openSharedStorageSettings() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
            chooseGameFolder();
            return;
        }
        try {
            Intent intent = new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:" + getPackageName()));
            startActivity(intent);
        } catch (Exception firstFailure) {
            OAginLogger.warn("SHARED_STORAGE_SETTINGS_FALLBACK",
                    safeError(firstFailure.getMessage()));
            try {
                startActivity(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
            } catch (Exception fallbackFailure) {
                OAginLogger.error("SHARED_STORAGE_SETTINGS_FAILED",
                        fallbackFailure.getMessage(), fallbackFailure);
                toast("Android could not open the storage permission screen. You can still import a folder manually.");
            }
        }
    }

    private void buildShell() {
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        root.setPadding(dp(18), dp(16), dp(18), dp(8));
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            int topInset;
            int bottomInset;
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars());
                topInset = bars.top;
                bottomInset = bars.bottom;
            } else {
                topInset = insets.getSystemWindowInsetTop();
                bottomInset = insets.getSystemWindowInsetBottom();
            }
            root.setPadding(dp(18), dp(16) + topInset, dp(18), dp(8) + bottomInset);
            return insets;
        });

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setOrientation(LinearLayout.HORIZONTAL);
        TextView brand = text("OAgin", 20, ORANGE, true);
        brand.setLetterSpacing(0.055f);
        header.addView(brand, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        TextView version = text("v" + BuildConfig.VERSION_NAME, 10, CYAN, true);
        version.setLetterSpacing(0.06f);
        header.addView(version);
        root.addView(header);
        View accentRule = new View(this);
        accentRule.setBackground(round(ORANGE, 1));
        LinearLayout.LayoutParams accentLp = new LinearLayout.LayoutParams(-1, dp(2));
        accentLp.topMargin = dp(12);
        root.addView(accentRule, accentLp);

        content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setClipToPadding(false);
        scroll.addView(content);
        LinearLayout.LayoutParams scrollLp = new LinearLayout.LayoutParams(-1, 0, 1);
        scrollLp.topMargin = dp(16);
        root.addView(scroll, scrollLp);

        LinearLayout nav = new LinearLayout(this);
        nav.setOrientation(LinearLayout.HORIZONTAL);
        nav.setGravity(Gravity.CENTER);
        nav.setPadding(0, dp(8), 0, dp(4));
        nav.addView(navButton("LIBRARY", "library"), new LinearLayout.LayoutParams(0, dp(48), 1));
        nav.addView(navButton("CORES", "cores"), new LinearLayout.LayoutParams(0, dp(48), 1));
        nav.addView(navButton("MODS", "mods"), new LinearLayout.LayoutParams(0, dp(48), 1));
        nav.addView(navButton("SETTINGS", "settings"), new LinearLayout.LayoutParams(0, dp(48), 1));
        root.addView(nav);
        setContentView(root);
        renderTab();
    }

    private Button navButton(String label, String tab) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(10);
        b.setAllCaps(true);
        b.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        b.setLetterSpacing(0.035f);
        boolean selected = currentTab.equals(tab);
        b.setTextColor(selected ? BG : CYAN);
        b.setBackground(angularBackground(selected ? ORANGE : PANEL,
                selected ? ORANGE_EDGE : PANEL_EDGE, 1.0f, 9.0f));
        b.setElevation(0f);
        b.setOnClickListener(v -> { currentTab = tab; renderTab(); });
        return b;
    }

    private void renderTab() {
        if (content == null) return;
        content.removeAllViews();
        if (!"settings".equals(currentTab)
                && (appUpdateAvailable || appUpdateDownloading || appUpdateDownloadReady)) {
            renderAppUpdateBanner();
        }
        if ("mods".equals(currentTab)) renderMods();
        else if ("cores".equals(currentTab)) renderCores();
        else if ("settings".equals(currentTab)) renderSettings();
        else renderLibrary();
        refreshNavColors();
    }


    private void renderAppUpdateBanner() {
        LinearLayout banner = card();
        banner.addView(text(appUpdateDownloadReady ? "OAGIN UPDATE READY"
                : (appUpdateDownloading ? "DOWNLOADING OAGIN UPDATE" : "NEW OAGIN VERSION AVAILABLE"),
                11, ORANGE, true));
        String version = appUpdateRelease == null ? "" : appUpdateRelease.versionName;
        String details = appUpdateDownloadReady
                ? "OAgin " + version + " was downloaded and verified. Android will ask you to confirm installation."
                : (appUpdateDownloading
                ? "Downloading OAgin " + version + " · " + appUpdateProgressPercent + "%"
                : "OAgin " + version + " is available. Download and verify the APK inside OAgin.");
        banner.addView(text(details, 12, TEXT, false));
        Button action = button(appUpdateDownloadReady
                ? (appUpdateInstallInProgress ? "OPENING ANDROID INSTALLER…" : "INSTALL OAGIN " + version)
                : (appUpdateDownloading ? "DOWNLOADING…" : "DOWNLOAD OAGIN " + version), true);
        action.setEnabled(!appUpdateDownloading && !appUpdateInstallInProgress);
        action.setOnClickListener(v -> {
            if (appUpdateDownloadReady) installDownloadedAppUpdate();
            else downloadOAginUpdate();
        });
        LinearLayout.LayoutParams actionLp = new LinearLayout.LayoutParams(-1, dp(42));
        actionLp.topMargin = dp(8);
        banner.addView(action, actionLp);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.bottomMargin = dp(8);
        content.addView(banner, 0, lp);
    }

    private void renderAppUpdateSettingsCard() {
        LinearLayout update = card();
        update.addView(text("OAGIN APPLICATION UPDATES", 11, ORANGE, true));
        update.addView(text("Installed version: " + BuildConfig.VERSION_NAME
                + " · Source: public GitHub Latest Release", 11, MUTED, false));
        update.addView(text(appUpdateMessage, 12,
                appUpdateAvailable || appUpdateDownloadReady ? GREEN
                        : (appUpdateChecking || appUpdateDownloading ? ORANGE : MUTED), false));

        Button check = button(appUpdateChecking ? "CHECKING OAGIN RELEASES…" : "CHECK FOR OAGIN UPDATES", false);
        check.setEnabled(!appUpdateChecking && !appUpdateDownloading && !appUpdateInstallInProgress);
        check.setOnClickListener(v -> checkForAppUpdates(true));
        LinearLayout.LayoutParams checkLp = new LinearLayout.LayoutParams(-1, dp(42));
        checkLp.topMargin = dp(8);
        update.addView(check, checkLp);

        if (appUpdateAvailable || appUpdateDownloading || appUpdateDownloadReady) {
            String version = appUpdateRelease == null ? "" : appUpdateRelease.versionName;
            Button action = button(appUpdateDownloadReady
                    ? (appUpdateInstallInProgress ? "OPENING ANDROID INSTALLER…" : "INSTALL OAGIN " + version)
                    : (appUpdateDownloading ? "DOWNLOADING " + appUpdateProgressPercent + "%" : "DOWNLOAD OAGIN " + version), true);
            action.setEnabled(!appUpdateDownloading && !appUpdateInstallInProgress);
            action.setOnClickListener(v -> {
                if (appUpdateDownloadReady) installDownloadedAppUpdate();
                else downloadOAginUpdate();
            });
            LinearLayout.LayoutParams actionLp = new LinearLayout.LayoutParams(-1, dp(42));
            actionLp.topMargin = dp(7);
            update.addView(action, actionLp);
        }
        update.addView(text("The APK is SHA-256 checked and must match this installed app's package ID and signing certificate. Installation is started only after you tap INSTALL; Android displays its own confirmation screen.", 10, MUTED, false));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(8);
        content.addView(update, lp);
    }

    private void checkForAppUpdates(boolean userRequested) {
        if (appUpdateChecking || appUpdateDownloading) return;
        appUpdateChecking = true;
        if (userRequested) {
            appUpdateMessage = "Checking the official OAgin GitHub release…";
            renderTab();
        }
        appUpdateExecutor.execute(() -> {
            try {
                AppUpdateRelease latest = AppUpdateRepository.fetchLatestRelease(
                        AppUpdateRepository.DEFAULT_REPOSITORY);
                String installedVersion = AppUpdateRepository.installedVersionName(getApplicationContext());
                boolean newer = AppUpdateRepository.isNewerThanInstalled(installedVersion, latest);
                runOnUiThread(() -> {
                    appUpdateChecking = false;
                    if (newer) {
                        appUpdateRelease = latest;
                        appUpdateAvailable = true;
                        appUpdateDownloadReady = false;
                        downloadedAppUpdate = null;
                        appUpdateMessage = "OAgin " + latest.versionName + " is available (installed: "
                                + installedVersion + ").";
                        OAginLogger.info("APP_UPDATE_AVAILABLE",
                                "installed=" + installedVersion + " latest=" + latest.versionName
                                        + " tag=" + latest.tagName);
                    } else {
                        appUpdateRelease = null;
                        appUpdateAvailable = false;
                        appUpdateDownloadReady = false;
                        downloadedAppUpdate = null;
                        appUpdateMessage = latest == null
                                ? "No stable OAgin APK release is currently available."
                                : "OAgin is up to date (" + installedVersion + ").";
                        OAginLogger.info("APP_UPDATE_CHECK_COMPLETE",
                                "installed=" + installedVersion + " updateAvailable=false");
                    }
                    if (content != null) renderTab();
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    appUpdateChecking = false;
                    appUpdateMessage = "Could not check OAgin releases: " + safeError(failure.getMessage());
                    OAginLogger.warn("APP_UPDATE_CHECK_FAILED", safeError(failure.getMessage()));
                    if (content != null) renderTab();
                });
            }
        });
    }

    private void downloadOAginUpdate() {
        AppUpdateRelease release = appUpdateRelease;
        if (release == null || appUpdateDownloading || appUpdateDownloadReady) return;
        appUpdateDownloading = true;
        appUpdateProgressPercent = 0;
        appUpdateMessage = "Downloading OAgin " + release.versionName + "…";
        renderTab();
        appUpdateExecutor.execute(() -> {
            try {
                java.io.File verified = AppUpdateRepository.downloadAndVerify(
                        getApplicationContext(), release, (done, total) -> {
                            int percent = total > 0 ? Math.min(100, (int) (done * 100L / total)) : 0;
                            appUpdateProgressPercent = percent;
                            long now = android.os.SystemClock.elapsedRealtime();
                            if (now - lastAppUpdateProgressUiUpdate > 350L || percent >= 100) {
                                lastAppUpdateProgressUiUpdate = now;
                                appUpdateMessage = "Downloading and verifying OAgin " + release.versionName
                                        + " · " + percent + "%";
                                runOnUiThread(() -> {
                                    if (!isFinishing() && content != null) renderTab();
                                });
                            }
                        });
                runOnUiThread(() -> {
                    appUpdateDownloading = false;
                    appUpdateAvailable = false;
                    appUpdateDownloadReady = true;
                    downloadedAppUpdate = verified;
                    appUpdateMessage = "OAgin " + release.versionName
                            + " downloaded successfully. SHA-256, package identity and signing certificate verified.";
                    OAginLogger.info("APP_UPDATE_DOWNLOAD_VERIFIED",
                            "version=" + release.versionName + " fileBytes=" + verified.length());
                    renderTab();
                    toast("OAgin update downloaded and verified. Review the Android installer to continue.");
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    appUpdateDownloading = false;
                    appUpdateDownloadReady = false;
                    appUpdateAvailable = true;
                    appUpdateMessage = "OAgin APK download/verification failed: " + safeError(failure.getMessage());
                    OAginLogger.error("APP_UPDATE_DOWNLOAD_FAILED", safeError(failure.getMessage()), failure);
                    renderTab();
                    toast("OAgin update failed verification. The installed version was not changed.");
                });
            }
        });
    }

    private void installDownloadedAppUpdate() {
        if (!appUpdateDownloadReady || downloadedAppUpdate == null
                || !downloadedAppUpdate.isFile() || appUpdateInstallInProgress) return;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                && !getPackageManager().canRequestPackageInstalls()) {
            appUpdateAwaitingInstallPermission = true;
            appUpdateMessage = "Allow OAgin to request this update in Android settings, then return to OAgin.";
            renderTab();
            try {
                Intent settings = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + getPackageName()));
                startActivity(settings);
            } catch (Exception failure) {
                appUpdateAwaitingInstallPermission = false;
                appUpdateMessage = "Android could not open the install-permission screen: "
                        + safeError(failure.getMessage());
                renderTab();
            }
            return;
        }

        appUpdateInstallInProgress = true;
        appUpdateMessage = "Preparing the verified APK for Android PackageInstaller…";
        renderTab();
        appUpdateExecutor.execute(() -> {
            PackageInstaller installer = getPackageManager().getPackageInstaller();
            int sessionId = -1;
            try {
                PackageInstaller.SessionParams params =
                        new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    params.setAppPackageName(getPackageName());
                }
                params.setSize(downloadedAppUpdate.length());
                sessionId = installer.createSession(params);
                PackageInstaller.Session session = installer.openSession(sessionId);
                try {
                    try (InputStream input = new java.io.FileInputStream(downloadedAppUpdate);
                         OutputStream output = session.openWrite("base.apk", 0, downloadedAppUpdate.length())) {
                        byte[] buffer = new byte[128 * 1024];
                        int count;
                        while ((count = input.read(buffer)) != -1) {
                            if (count > 0) output.write(buffer, 0, count);
                        }
                        session.fsync(output);
                    }
                    Intent statusIntent = new Intent(this, AppUpdateInstallReceiver.class);
                    statusIntent.setAction(getPackageName() + ".APP_UPDATE_INSTALL_STATUS");
                    int pendingFlags = PendingIntent.FLAG_UPDATE_CURRENT;
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                        pendingFlags |= PendingIntent.FLAG_MUTABLE;
                    }
                    PendingIntent callback = PendingIntent.getBroadcast(
                            getApplicationContext(), sessionId, statusIntent, pendingFlags);
                    session.commit(callback.getIntentSender());
                } finally {
                    session.close();
                }
                runOnUiThread(() -> {
                    appUpdateInstallInProgress = false;
                    appUpdateMessage = "Android PackageInstaller is ready. Confirm the OAgin update in the system installer.";
                    OAginLogger.info("APP_UPDATE_INSTALL_REQUESTED",
                            "version=" + (appUpdateRelease == null ? "unknown" : appUpdateRelease.versionName));
                    renderTab();
                });
            } catch (Exception failure) {
                if (sessionId >= 0) {
                    try { installer.abandonSession(sessionId); } catch (RuntimeException ignored) { }
                }
                runOnUiThread(() -> {
                    appUpdateInstallInProgress = false;
                    appUpdateMessage = "Could not start Android's installer: " + safeError(failure.getMessage());
                    OAginLogger.error("APP_UPDATE_INSTALL_REQUEST_FAILED",
                            safeError(failure.getMessage()), failure);
                    renderTab();
                });
            }
        });
    }

    private void handleAppUpdatePermissionReturn() {
        if (!appUpdateAwaitingInstallPermission) return;
        appUpdateAwaitingInstallPermission = false;
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O
                || getPackageManager().canRequestPackageInstalls()) {
            installDownloadedAppUpdate();
        } else {
            appUpdateMessage = "Install permission was not granted. The verified APK is still available in OAgin.";
            if (content != null) renderTab();
        }
    }

    private void refreshNavColors() {
        // Navigation buttons are rebuilt with the active state when the page changes.
        View nav = root.getChildAt(root.getChildCount() - 1);
        if (nav instanceof LinearLayout) {
            LinearLayout row = (LinearLayout) nav;
            for (int i = 0; i < row.getChildCount(); i++) {
                Button b = (Button) row.getChildAt(i);
                String[] tabs = {"library", "cores", "mods", "settings"};
                String tab = tabs[Math.min(i, tabs.length - 1)];
                boolean selected = currentTab.equals(tab);
                b.setTextColor(selected ? BG : CYAN);
                b.setBackground(angularBackground(selected ? ORANGE : PANEL,
                        selected ? ORANGE_EDGE : PANEL_EDGE, 1.0f, 9.0f));
            }
        }
    }

    private void renderLibrary() {
        addTitle("Game library", "Import a game folder or selected data files. OAgin never bundles commercial game assets.");
        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        Button folder = button("IMPORT GAME FOLDER", true);
        folder.setOnClickListener(v -> chooseGameFolder());
        Button files = button("IMPORT FILES", false);
        files.setOnClickListener(v -> chooseDataFiles());
        actions.addView(folder, new LinearLayout.LayoutParams(0, dp(48), 1));
        LinearLayout.LayoutParams filesLp = new LinearLayout.LayoutParams(0, dp(48), 1);
        filesLp.leftMargin = dp(8);
        actions.addView(files, filesLp);
        content.addView(actions);

        LinearLayout status = card();
        Uri tree = storage.getTree();
        boolean sharedGamesAccess = OAginPublicStorage.hasAccess(this);
        boolean sharedGamesScanFailed = libraryScanError != null
                && libraryScanError.contains("OAgin/Games:");
        String folderHeadline;
        int folderColor;
        if (sharedGamesAccess) {
            folderHeadline = sharedGamesScanFailed ? "OAGIN/GAMES ACCESS ERROR"
                    : (tree == null ? "OAGIN/GAMES CONNECTED" : "OAGIN/GAMES + SAF CONNECTED");
            folderColor = sharedGamesScanFailed ? RED : GREEN;
        } else if (tree == null) {
            folderHeadline = "NO GAME DATA FOLDER SELECTED";
            folderColor = MUTED;
        } else {
            folderHeadline = libraryScanError != null ? "FOLDER ACCESS ERROR" : "DATA FOLDER CONNECTED";
            folderColor = libraryScanError != null ? RED : GREEN;
        }
        status.addView(text(folderHeadline, 11, folderColor, true));
        String folderDetails;
        if (sharedGamesAccess) {
            StringBuilder details = new StringBuilder(
                    "Automatic game library: /storage/emulated/0/OAgin/Games");
            if (sharedGamesScanFailed) {
                details.append(" · could not scan this folder: ")
                        .append(libraryScanError);
            } else if (scannedRegularFileCount > 0) {
                details.append(" · ").append(scannedRegularFileCount).append(" files in ")
                        .append(scannedDirectoryCount).append(" folders");
            } else {
                details.append(" · no game files detected yet; copy your legally obtained files here.");
            }
            if (tree != null) details.append(" · an additional SAF folder is connected");
            if (manualFileCount > 0) {
                details.append(" · ").append(manualFileCount).append(" manual file reference(s)");
            }
            if (libraryScanError != null && !sharedGamesScanFailed) {
                details.append(" · additional SAF scan warning: ").append(libraryScanError);
            }
            folderDetails = details.toString();
        } else if (tree == null) {
            folderDetails = manualFileCount > 0
                    ? "No folder selected · " + manualFileCount + " manually selected file(s) retained."
                    : "Choose a game folder, or enable automatic OAgin/Games scanning in Settings.";
        } else if (libraryScanError != null) {
            folderDetails = "Could not read the selected folder: " + libraryScanError
                    + ". Re-select the game folder to restore Android access.";
        } else if (scannedRegularFileCount == 0) {
            folderDetails = "Scan completed but found no files. Select the game folder itself or its parent, not only an empty subfolder.";
        } else {
            folderDetails = "Last scan: " + scannedRegularFileCount + " files in " + scannedDirectoryCount
                    + " folders" + (manualFileCount > 0 ? " · " + manualFileCount + " manual file reference(s)" : "") + ".";
        }
        int folderDetailsColor = sharedGamesScanFailed || (!sharedGamesAccess && libraryScanError != null)
                ? RED : MUTED;
        if (libraryScanInProgress) {
            folderDetails += " · OAgin is indexing in the background; the interface remains available.";
        } else if (libraryScannedAt > 0) {
            folderDetails += " · cached index; use SCAN LIBRARY after adding files externally.";
        }
        status.addView(text(folderDetails, 12, folderDetailsColor, false));
        if (libraryDetectionWarning != null && !libraryDetectionWarning.isEmpty()) {
            TextView detectionWarning = text(libraryDetectionWarning, 10, ORANGE, false);
            LinearLayout.LayoutParams warningLp = new LinearLayout.LayoutParams(-1, -2);
            warningLp.topMargin = dp(5);
            status.addView(detectionWarning, warningLp);
        }
        Button scan = button(libraryScanInProgress ? "SCANNING IN BACKGROUND…" : "SCAN LIBRARY", false);
        scan.setEnabled(!libraryScanInProgress);
        scan.setOnClickListener(v -> refreshLibrary(true));
        LinearLayout.LayoutParams scanLp = new LinearLayout.LayoutParams(-1, dp(42));
        scanLp.topMargin = dp(10);
        status.addView(scan, scanLp);
        LinearLayout.LayoutParams statusLp = new LinearLayout.LayoutParams(-1, -2);
        statusLp.topMargin = dp(12);
        content.addView(status, statusLp);

        addSectionLabel("SUPPORTED GAMES & DATA PACKS");
        // Only positively detected game data belongs in the installed-game library.
        // A provisioned Core folder is an empty destination, never proof of installation.
        for (GameDefinition game : GameCatalog.all()) {
            GameDetectionResult detection = detectionResults.get(game.id);
            if (!detectedGames.containsKey(game.id) || detection == null
                    || !detection.isDetected() || detection.matchedFiles.isEmpty()) continue;
            boolean found = detectedGames.containsKey(game.id);
            boolean ambiguous = detection != null && detection.status == GameDetectionResult.Status.AMBIGUOUS;
            EngineAdapter engine = EngineRegistry.get(game.engineId);
            LinearLayout item = card();
            LinearLayout row = new LinearLayout(this);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setOrientation(LinearLayout.HORIZONTAL);
            LinearLayout left = new LinearLayout(this);
            left.setOrientation(LinearLayout.VERTICAL);
            left.addView(text(game.title, 16, TEXT, true));
            left.addView(text(game.family + "  ·  " + (engine == null ? game.engineId : engine.displayName())
                    + (game.engineIds.size() > 1 ? " + " + (game.engineIds.size() - 1) + " engine option(s)" : ""), 11, MUTED, false));
            row.addView(left, new LinearLayout.LayoutParams(0, -2, 1));
            TextView badge = text(found ? "DATA FOUND" : (ambiguous ? "AMBIGUOUS" : "NOT IMPORTED"), 9,
                    found ? GREEN : (ambiguous ? ORANGE : MUTED), true);
            row.addView(badge);
            item.addView(row);
            boolean engineSupportsGame = engine != null && engine.supportsGame(game.id);
            RuntimeUiStatus runtimeUiStatus = engine == null ? null : cachedRuntimeStatus(engine);
            String runtimeLabel = !engineSupportsGame
                    ? "Catalogued only · this game mode has no integrated Android launch target"
                    : (runtimeUiStatus == null
                    ? "Checking Android runtime in the background…"
                    : (runtimeUiStatus.ready
                    ? "Native package verified · first device launch test not yet confirmed"
                    : (engine instanceof EngineDescriptor
                    ? "Catalogued only · Android runtime not integrated"
                    : "Runtime not ready · " + runtimeUiStatus.summary)));
            TextView runtime = text(runtimeLabel, 11, MUTED, false);
            LinearLayout.LayoutParams runtimeLp = new LinearLayout.LayoutParams(-1, -2);
            runtimeLp.topMargin = dp(7);
            item.addView(runtime, runtimeLp);
            if (ambiguous && detection != null) {
                TextView note = text(detection.note, 10, ORANGE, false);
                LinearLayout.LayoutParams noteLp = new LinearLayout.LayoutParams(-1, -2);
                noteLp.topMargin = dp(4);
                item.addView(note, noteLp);
            }
            item.setOnClickListener(v -> showGameDetails(game));
            LinearLayout.LayoutParams itemLp = new LinearLayout.LayoutParams(-1, -2);
            itemLp.topMargin = dp(8);
            content.addView(item, itemLp);
        }
        if (detectedGames.isEmpty()) {
            TextView hint = text("No supported game data detected yet. Import a game folder to begin.", 12, MUTED, false);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
            lp.topMargin = dp(10);
            content.addView(hint, lp);
        }
    }

    private void renderMods() {
        addTitle("Mod manager", "Choose an engine per profile, then import compatible add-ons and manage their load order.");
        List<GameDefinition> games = GameCatalog.all();
        List<String> labels = new ArrayList<>();
        for (GameDefinition game : games) labels.add(game.title);
        Spinner gameSpinner = new Spinner(this);
        ArrayAdapter<String> adapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, labels);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        gameSpinner.setAdapter(adapter);
        int selected = 0;
        for (int i = 0; i < games.size(); i++) if (games.get(i).id.equals(selectedGameId)) selected = i;
        gameSpinner.setSelection(selected);
        content.addView(gameSpinner, new LinearLayout.LayoutParams(-1, dp(48)));
        gameSpinner.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(android.widget.AdapterView<?> parent, View view, int position, long id) {
                String next = games.get(position).id;
                if (!next.equals(selectedGameId)) { selectedGameId = next; selectedEngineId = null; selectedProfileId = null; renderTab(); }
            }
            @Override public void onNothingSelected(android.widget.AdapterView<?> parent) { }
        });

        JSONArray profiles = mods.profilesForGame(selectedGameId);
        JSONObject selectedProfile = selectedProfileId == null ? null : mods.profile(selectedProfileId);
        if (selectedProfile == null || !selectedGameId.equals(selectedProfile.optString("gameId"))) {
            selectedProfile = profiles.optJSONObject(0);
            selectedProfileId = selectedProfile == null ? null : selectedProfile.optString("id");
        }

        GameDefinition activeGame = GameCatalog.byId(selectedGameId);
        selectedEngineId = selectedProfile == null
                ? (selectedEngineId == null ? activeGame.engineId : selectedEngineId)
                : selectedProfile.optString("engineId", activeGame.engineId);
        if (!activeGame.supportsEngine(selectedEngineId)) selectedEngineId = activeGame.engineId;

        addSectionLabel("ENGINE FOR THIS PROFILE");
        List<String> engineLabels = new ArrayList<>();
        for (String engineId : activeGame.engineIds) {
            EngineAdapter option = EngineRegistry.get(engineId);
            engineLabels.add(option == null ? engineId : option.displayName());
        }
        Spinner engineSpinner = new Spinner(this);
        ArrayAdapter<String> engineAdapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, engineLabels);
        engineAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        engineSpinner.setAdapter(engineAdapter);
        int selectedEngineIndex = activeGame.engineIds.indexOf(selectedEngineId);
        engineSpinner.setSelection(Math.max(0, selectedEngineIndex));
        content.addView(engineSpinner, new LinearLayout.LayoutParams(-1, dp(48)));
        engineSpinner.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(android.widget.AdapterView<?> parent, View view, int position, long id) {
                String nextEngine = activeGame.engineIds.get(position);
                if (!nextEngine.equals(selectedEngineId)) {
                    selectedEngineId = nextEngine;
                    if (selectedProfileId != null) {
                        try { mods.setProfileEngine(selectedProfileId, selectedEngineId); }
                        catch (JSONException e) { toast("Could not save the selected engine."); }
                    }
                    renderTab();
                }
            }
            @Override public void onNothingSelected(android.widget.AdapterView<?> parent) { }
        });

        addEngineCompatibilityCard(activeGame, EngineRegistry.get(selectedEngineId), selectedProfile);

        LinearLayout controls = new LinearLayout(this);
        controls.setOrientation(LinearLayout.HORIZONTAL);
        Button newProfile = button("NEW PROFILE", true);
        newProfile.setOnClickListener(v -> createProfileDialog());
        controls.addView(newProfile, new LinearLayout.LayoutParams(0, dp(44), 1));
        Button choose = button("CHOOSE PROFILE", false);
        choose.setOnClickListener(v -> chooseProfileDialog());
        LinearLayout.LayoutParams chooseLp = new LinearLayout.LayoutParams(0, dp(44), 1);
        chooseLp.leftMargin = dp(8);
        controls.addView(choose, chooseLp);
        LinearLayout.LayoutParams controlsLp = new LinearLayout.LayoutParams(-1, -2);
        controlsLp.topMargin = dp(10);
        content.addView(controls, controlsLp);
        Button importProfile = button("IMPORT PROFILE BACKUP", false);
        importProfile.setOnClickListener(v -> chooseProfileImport());
        LinearLayout.LayoutParams importProfileLp = new LinearLayout.LayoutParams(-1, dp(42));
        importProfileLp.topMargin = dp(8);
        content.addView(importProfile, importProfileLp);

        if (selectedProfile == null) {
            LinearLayout empty = card();
            empty.addView(text("No mod profile for this game", 16, TEXT, true));
            empty.addView(text("Create a profile to build a reusable mod setup. Original mod files stay in their selected locations.", 12, MUTED, false));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2); lp.topMargin = dp(12); content.addView(empty, lp);
            return;
        }

        LinearLayout profileCard = card();
        profileCard.addView(text(selectedProfile.optString("name", "Default profile"), 17, ORANGE, true));
        JSONArray profileMods = selectedProfile.optJSONArray("mods");
        EngineAdapter profileEngine = EngineRegistry.get(selectedEngineId);
        profileCard.addView(text(activeGame.title + "  ·  " + (profileEngine == null ? selectedEngineId : profileEngine.displayName())
                + "  ·  " + (profileMods == null ? 0 : profileMods.length()) + " mod(s)", 11, MUTED, false));
        if (!(profileEngine instanceof Q2ReproRuntimeAdapter) && !(profileEngine instanceof RtcwRuntimeAdapter)) {
            Button addMods = button("ADD MOD FILES", true);
            addMods.setOnClickListener(v -> chooseModFiles(selectedProfileId));
            LinearLayout.LayoutParams addLp = new LinearLayout.LayoutParams(-1, dp(44));
            addLp.topMargin = dp(10);
            profileCard.addView(addMods, addLp);
        }
        if (profileEngine instanceof YamagiRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchYamagiProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("Yamagi Quake II ARM64 GLES3 runtime passed native checks. Quake II PAK files are staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Yamagi Quake II runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("Quake II, The Reckoning and Ground Zero are supported. External mods and multiplayer are disabled in this Android profile.", 10, MUTED, false));
        } else if (profileEngine instanceof Q2ReproRuntimeAdapter) {
            RuntimeUiStatus q2Runtime = cachedRuntimeStatus(profileEngine);
            if (q2Runtime == null || !q2Runtime.ready) {
                profileCard.addView(text("Q2REPRO runtime not ready: "
                        + (q2Runtime == null ? "Checking runtime in the background." : q2Runtime.summary),
                        10, ORANGE, false));
                profileCard.addView(text("Install the separate Q2REPRO Core from CORES. The Enhanced edition needs only baseq2/pak0.pak.", 10, MUTED, false));
            } else {
                Button launchGame = button("LAUNCH QUAKE II ENHANCED", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchQ2ReproProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text(q2Runtime.summary
                        + ". The original Enhanced baseq2/pak0.pak is staged privately.", 10, GREEN, false));
            }
            profileCard.addView(text("Quake II Enhanced uses the KEX rerelease game code. Classic Yamagi and its three-PAK contract are kept separate. Android gameplay still requires a device launch test.", 10, MUTED, false));
        } else if (profileEngine instanceof Ioquake3RuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchIoquake3Profile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("ioquake3 ARM64 GLES2 runtime passed native checks. Quake III PK3 archives and QVMs are staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("ioquake3 runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("External profile mods are disabled until ioquake3 search paths and pure-server handling are verified.", 10, MUTED, false));
        } else if (profileEngine instanceof Quake4RuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                Button singlePlayer = button("SINGLE PLAYER", true);
                singlePlayer.setOnClickListener(v -> launchQuake4Profile(launchGameId, launchProfileId, false));
                LinearLayout.LayoutParams singleLp = new LinearLayout.LayoutParams(-1, dp(48));
                singleLp.topMargin = dp(8);
                profileCard.addView(singlePlayer, singleLp);
                Button multiplayer = button("MULTIPLAYER", true);
                multiplayer.setOnClickListener(v -> launchQuake4Profile(launchGameId, launchProfileId, true));
                LinearLayout.LayoutParams multiLp = new LinearLayout.LayoutParams(-1, dp(48));
                multiLp.topMargin = dp(8);
                profileCard.addView(multiplayer, multiLp);
                profileCard.addView(text("openQ4 ARM64 GLES3 runtime. The complete 22-archive retail q4base set is staged privately; SP and MP use separate game modes.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Quake 4 runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("External profile mods are disabled until openQ4 Android search-path and multiplayer compatibility are device-verified.", 10, MUTED, false));
        } else if (profileEngine instanceof RtcwRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus != null && runtimeStatus.ready) {
                Button launchGame = button("LAUNCH RTCW SINGLE PLAYER", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchRtcwProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("iortcw Android single-player runtime is installed and structurally verified. The five original campaign PK3 archives are staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("RTCW runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("Single-player only. Requires your own main/pak0.pk3 and sp_pak1.pk3 through sp_pak4.pk3. Multiplayer, music and external mods are not included in this port.", 10, MUTED, false));
        } else if (profileEngine instanceof OutlastRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus != null && runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchOutlastProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("Outlast Linux ARM64 Lazy JIT Core is installed. The original Linux x86-64 GOG game runs from its local folder.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Outlast runtime not ready: " + (runtimeStatus == null ? "Checking Core status in the background. Open CORES to install it." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("Requires Binaries/Linux/OLGame.x86_64, Engine/ and OLGame/. Windows OLGame.exe is not supported. Game files stay on this device and are never included in the Core download.", 10, MUTED, false));
        } else if (profileEngine instanceof Doom3BfgRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchDoom3BfgProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("RBDoom3BFG 1.4.0 ARM64 GLES3 runtime is packaged. The complete BFG base/ directory is staged into the private game profile.", 10, GREEN, false));
            } else {
                profileCard.addView(text("DOOM 3 BFG runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("Single-player/offline only. Original DOOM 3 PK4 files are not compatible; provide a complete BFG Edition installation.", 10, MUTED, false));
        } else if (profileEngine instanceof Dhewm3RuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchDhewm3Profile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("dhewm3 offline ARM64 runtime passed native checks. The complete PK4 set is staged privately; multiplayer and external mods are disabled.", 10, GREEN, false));
            } else {
                profileCard.addView(text("dhewm3 runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("This build is single-player/offline only. Network transport is compiled out due to upstream multiplayer security concerns.", 10, MUTED, false));
        } else if (profileEngine instanceof QuakeSpasmRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchQuakeSpasmProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("QuakeSpasm ARM64 and GL4ES runtime passed native checks. Quake PAK files are staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("QuakeSpasm runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
            profileCard.addView(text("External profile mods are disabled until QuakeSpasm's Android mod search-path handling is verified.", 10, MUTED, false));
        } else if (profileEngine instanceof GzdoomRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchGzdoomProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("GZDoom ARM64 runtime passed the package checks. The game will start in a separate SDL process.", 10, GREEN, false));
            } else {
                profileCard.addView(text("GZDoom runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, RED, false));
            }
        } else if (profileEngine instanceof FteqwRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchFteqwProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("FTEQW ARM64 runtime passed package checks. Original game archives are staged privately before the native Activity starts.", 10, GREEN, false));
            } else {
                profileCard.addView(text("FTEQW runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, RED, false));
            }
        } else if (profileEngine instanceof Xash3dRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchXash3dProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("Xash3D ARM64 runtime passed package checks. GoldSrc game folders are staged privately before the SDL Activity starts.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Xash3D runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, RED, false));
            }
        } else if (profileEngine instanceof OpenJkRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchOpenJkProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("OpenJK ARM64 runtime passed its native, provenance and package checks. Game data is staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("OpenJK runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, RED, false));
            }
        } else if (profileEngine instanceof ChocolateDoomRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchChocolateDoomProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("Chocolate Doom ARM64 runtime passed its provenance and native-library checks. The selected IWAD and add-ons are staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Chocolate Doom runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, RED, false));
            }
        } else if (profileEngine instanceof UHexen2RuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchUHexen2Profile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("uHexen2 ARM64 runtime passed its native package checks. Hexen II PAKs are validated and copied to the profile data directory.", 10, GREEN, false));
            } else {
                profileCard.addView(text("uHexen2 runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, RED, false));
            }
        } else if (profileEngine instanceof CorePluginEngineAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus != null && runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchCorePluginProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("Automatically registered through OAgin Core Host ABI v1. Surface, touch, keyboard, controller and Activity lifecycle events use the shared APK host.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Core Host runtime not ready: "
                        + (runtimeStatus == null ? "Checking the installed Core in the background." : runtimeStatus.summary),
                        10, ORANGE, false));
            }
        } else if (profileEngine instanceof SeriousSamRuntimeAdapter) {
            RuntimeUiStatus runtimeStatus = cachedRuntimeStatus(profileEngine);
            if (runtimeStatus == null || !runtimeStatus.ready) {
                Button launchGame = button("LAUNCH GAME", true);
                String launchProfileId = selectedProfileId;
                String launchGameId = activeGame.id;
                launchGame.setOnClickListener(v -> launchSeriousSamProfile(launchGameId, launchProfileId));
                LinearLayout.LayoutParams launchLp = new LinearLayout.LayoutParams(-1, dp(48));
                launchLp.topMargin = dp(8);
                profileCard.addView(launchGame, launchLp);
                profileCard.addView(text("Serious Sam ARM64 runtime passed its native checks. All eight GRO packages are validated and staged privately.", 10, GREEN, false));
            } else {
                profileCard.addView(text("Serious Sam runtime not ready: " + (runtimeStatus == null ? "Checking runtime in the background." : runtimeStatus.summary), 10, ORANGE, false));
            }
        }
        Button exportProfile = button("EXPORT PORTABLE PROFILE", false);
        exportProfile.setOnClickListener(v -> beginProfileExport(selectedProfileId));
        LinearLayout.LayoutParams exportLp = new LinearLayout.LayoutParams(-1, dp(42)); exportLp.topMargin = dp(7); profileCard.addView(exportProfile, exportLp);
        profileCard.addView(text("Profile backup stores engine choice, add-on order and enabled state. Mod files are not copied; they must be relinked after transfer.", 10, MUTED, false));
        LinearLayout.LayoutParams profileLp = new LinearLayout.LayoutParams(-1, -2); profileLp.topMargin = dp(12); content.addView(profileCard, profileLp);

        addSectionLabel("LOAD ORDER · TOP TO BOTTOM");
        JSONArray modList = selectedProfile.optJSONArray("mods");
        if (modList == null || modList.length() == 0) {
            content.addView(text("No mods added. Add WAD, PK3, PAK, PK4 or other engine-specific files.", 12, MUTED, false));
        } else {
            for (int i = 0; i < modList.length(); i++) {
                JSONObject mod = modList.optJSONObject(i);
                if (mod == null) continue;
                final String modId = mod.optString("id");
                LinearLayout row = card();
                LinearLayout top = new LinearLayout(this); top.setGravity(Gravity.CENTER_VERTICAL);
                CheckBox enabled = new CheckBox(this);
                enabled.setButtonTintList(new ColorStateList(new int[][]{new int[]{android.R.attr.state_checked}, new int[]{}}, new int[]{ORANGE, MUTED}));
                enabled.setChecked(mod.optBoolean("enabled", true));
                enabled.setText(mod.optString("name")); enabled.setTextColor(TEXT); enabled.setTextSize(13);
                enabled.setOnCheckedChangeListener((button, checked) -> {
                    try { mods.setEnabled(selectedProfileId, modId, checked); } catch (JSONException ignored) { }
                });
                top.addView(enabled, new LinearLayout.LayoutParams(0, -2, 1));
                Button up = tinyButton("↑"); up.setOnClickListener(v -> changeModOrder(modId, -1));
                Button down = tinyButton("↓"); down.setOnClickListener(v -> changeModOrder(modId, 1));
                Button remove = tinyButton("×"); remove.setTextColor(RED); remove.setOnClickListener(v -> removeMod(modId));
                top.addView(up); top.addView(down); top.addView(remove);
                row.addView(top);
                String ext = mod.optString("extension", "file");
                String validation = mod.optString("validation", "NOT_CHECKED");
                String format = mod.optString("format", ext.toUpperCase(java.util.Locale.ROOT));
                String validationMessage = mod.optString("validationMessage", "");
                int validationColor = "VERIFIED_HEADER".equals(validation) ? GREEN
                        : ("FORMAT_ONLY".equals(validation) ? ORANGE : MUTED);
                row.addView(text(format + "  ·  " + (mod.optBoolean("enabled", true) ? "Enabled" : "Disabled")
                        + "  ·  " + validation.replace('_', ' '), 10, validationColor, false));
                if (!validationMessage.isEmpty()) {
                    LinearLayout.LayoutParams detailLp = new LinearLayout.LayoutParams(-1, -2);
                    detailLp.topMargin = dp(3);
                    row.addView(text(validationMessage, 10, MUTED, false), detailLp);
                }
                if (mod.optString("uri", "").isEmpty()) {
                    Button linkSource = button("LINK SOURCE FILE", false);
                    linkSource.setOnClickListener(v -> chooseModRelink(selectedProfileId, modId));
                    LinearLayout.LayoutParams linkLp = new LinearLayout.LayoutParams(-1, dp(38));
                    linkLp.topMargin = dp(7);
                    row.addView(linkSource, linkLp);
                }
                LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(-1, -2); rowLp.topMargin = dp(7); content.addView(row, rowLp);
            }
        }
        Button delete = button("DELETE THIS PROFILE", false);
        delete.setTextColor(RED);
        delete.setOnClickListener(v -> deleteProfileDialog());
        LinearLayout.LayoutParams deleteLp = new LinearLayout.LayoutParams(-1, dp(42)); deleteLp.topMargin = dp(14); content.addView(delete, deleteLp);
        content.addView(text("Note: load order and file metadata are stored. Runtime loading requires an installed and verified Android native engine. Engine families without a bundled runtime remain unavailable.", 11, MUTED, false));
    }

    private void addEngineCompatibilityCard(GameDefinition game, EngineAdapter engine, JSONObject profile) {
        LinearLayout status = card();
        status.addView(text("ENGINE & PRE-LAUNCH AUDIT", 11, ORANGE, true));

        List<LaunchReadinessAnalyzer.ModItem> items = new ArrayList<>();
        JSONArray profileMods = profile == null ? null : profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod == null) continue;
                String name = mod.optString("name", "");
                items.add(new LaunchReadinessAnalyzer.ModItem(
                        mod.optString("id", ""),
                        name,
                        mod.optString("extension", ModFileInspector.extensionOf(name)),
                        mod.optBoolean("enabled", true),
                        mod.optString("validation", "NOT_CHECKED"),
                        mod.optString("uri", ""),
                        mod.optInt("loadOrder", i)));
            }
        }

        GameDetectionResult gameData = detectionResults.get(game.id);
        RuntimeUiStatus runtimeUiStatus = engine == null ? null : cachedRuntimeStatus(engine);
        boolean runtimeAvailable = engine != null && runtimeUiStatus != null && runtimeUiStatus.ready;
        LaunchReadinessAnalyzer.Report report = LaunchReadinessAnalyzer.analyze(
                game, engine, gameData, items, runtimeAvailable);
        int headlineColor = report.canLaunch() ? GREEN : RED;
        status.addView(text(report.headline(), 13, headlineColor, true));
        status.addView(text("Game data signature: " + (gameData == null ? "not scanned" : gameData.status.name())
                + "  ·  Enabled add-ons: " + report.enabledMods
                + "  ·  Extension-compatible: " + report.extensionCompatibleMods, 11, TEXT, false));
        status.addView(text("Blockers: " + report.count(LaunchReadinessAnalyzer.Severity.BLOCKER)
                + "  ·  Warnings: " + report.count(LaunchReadinessAnalyzer.Severity.WARNING)
                + "  ·  Info: " + report.count(LaunchReadinessAnalyzer.Severity.INFO), 10, MUTED, false));

        int shown = 0;
        for (LaunchReadinessAnalyzer.Issue issue : report.issues) {
            if (issue.severity == LaunchReadinessAnalyzer.Severity.INFO || shown >= 3) continue;
            int color = issue.severity == LaunchReadinessAnalyzer.Severity.BLOCKER ? RED : ORANGE;
            LinearLayout.LayoutParams issueLp = new LinearLayout.LayoutParams(-1, -2);
            issueLp.topMargin = dp(5);
            status.addView(text("• " + issue.message, 10, color, false), issueLp);
            shown++;
        }
        Button details = button("VIEW ALL CHECKS", false);
        details.setOnClickListener(v -> showReadinessReport(game, engine, report));
        LinearLayout.LayoutParams detailsLp = new LinearLayout.LayoutParams(-1, dp(40));
        detailsLp.topMargin = dp(9);
        status.addView(details, detailsLp);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(10);
        content.addView(status, lp);
    }

    private void showReadinessReport(GameDefinition game, EngineAdapter engine,
                                     LaunchReadinessAnalyzer.Report report) {
        StringBuilder message = new StringBuilder();
        message.append(report.headline()).append("\n\n");
        message.append("Game: ").append(game == null ? "Unknown" : game.title).append('\n');
        message.append("Engine: ").append(engine == null ? "Not registered" : engine.displayName()).append('\n');
        message.append("Enabled add-ons: ").append(report.enabledMods).append('\n');
        message.append("Extension-compatible: ").append(report.extensionCompatibleMods).append("\n\n");
        for (LaunchReadinessAnalyzer.Issue issue : report.issues) {
            String label = issue.severity == LaunchReadinessAnalyzer.Severity.BLOCKER ? "[BLOCKER] "
                    : issue.severity == LaunchReadinessAnalyzer.Severity.WARNING ? "[WARNING] " : "[INFO] ";
            message.append(label).append(issue.message).append("\n\n");
        }
        message.append("This is a metadata and file-header preflight only. It does not launch the game or guarantee mod compatibility.");
        new AlertDialog.Builder(this).setTitle("OAgin · Launch readiness")
                .setMessage(message.toString()).setPositiveButton("CLOSE", null).show();
    }


    private void launchGzdoomProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected game profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof GzdoomRuntimeAdapter)) {
            toast("This profile is not assigned to the GZDoom runtime.");
            return;
        }
        GzdoomRuntimeStatus runtimeStatus = ((GzdoomRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("GZDoom runtime is not installed. See Settings for the missing components.");
            return;
        }
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No unambiguous IWAD signature was detected. Import the game data and scan again.");
            return;
        }
        StorageRepository.FileEntry gameSource = findMatchedGameFile(detection);
        if (gameSource == null || gameSource.uri == null) {
            toast("The detected IWAD source cannot be opened. Re-import the game data file.");
            return;
        }

        JSONArray profileMods = profile.optJSONArray("mods");
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        stageEntries.add(new StorageRepository.FileEntry(gameSource.name, "game/iwad.wad", gameSource.uri, false));
        List<String> stagedModPaths = new ArrayList<>();
        if (profileMods != null) {
            int modIndex = 0;
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod == null || !mod.optBoolean("enabled", true)) continue;
                String uriValue = mod.optString("uri", "");
                String name = mod.optString("name", "");
                String extension = mod.optString("extension", ModFileInspector.extensionOf(name)).toLowerCase(java.util.Locale.ROOT);
                if (uriValue.isEmpty() || name.isEmpty() || !adapter.supportsModExtension(extension)) {
                    toast("An active mod is missing its source or uses an unsupported file type: " + name);
                    return;
                }
                String relative = String.format(java.util.Locale.ROOT, "mods/mod_%03d.%s", modIndex++, extension);
                try {
                    Uri sourceUri = Uri.parse(uriValue);
                    stageEntries.add(new StorageRepository.FileEntry(name, relative, sourceUri, false));
                    stagedModPaths.add(relative);
                } catch (RuntimeException e) {
                    toast("An active mod has an invalid Android file reference: " + name);
                    return;
                }
            }
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                // Reuse a profile-specific path so GZDoom saves/configuration in user_files survive launches.
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "gzdoom", game.id, profileId);


                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File primaryWad = new java.io.File(session, "game/iwad.wad");
                List<java.io.File> stagedMods = new ArrayList<>();
                for (String relative : stagedModPaths) stagedMods.add(new java.io.File(session, relative));
                EngineLaunchRequest request = new EngineLaunchRequest("gzdoom", game.id, session, primaryWad,
                        stagedMods, profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game");
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "mods");
                    } catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "GZDoom Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("GZDoom launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("GZDoom", launchFailure);
            });
        });
    }


    private void launchChocolateDoomProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected game profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof ChocolateDoomRuntimeAdapter)) {
            toast("This profile is not assigned to the Chocolate Doom runtime.");
            return;
        }
        ChocolateDoomRuntimeStatus runtimeStatus = ((ChocolateDoomRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("Chocolate Doom runtime is not built and verified. See Settings for the missing components.");
            return;
        }
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No matching Doom-family IWAD was detected. Import the game data and scan again.");
            return;
        }
        StorageRepository.FileEntry gameSource = findMatchedGameFile(detection);
        if (gameSource == null || gameSource.uri == null) {
            toast("The detected IWAD source cannot be opened. Re-import the game data file.");
            return;
        }

        JSONArray profileMods = profile.optJSONArray("mods");
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        stageEntries.add(new StorageRepository.FileEntry(gameSource.name, "game/iwad.wad", gameSource.uri, false));
        List<String> stagedModPaths = new ArrayList<>();
        if (profileMods != null) {
            int modIndex = 0;
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod == null || !mod.optBoolean("enabled", true)) continue;
                String uriValue = mod.optString("uri", "");
                String name = mod.optString("name", "");
                String extension = mod.optString("extension", ModFileInspector.extensionOf(name)).toLowerCase(java.util.Locale.ROOT);
                if (uriValue.isEmpty() || name.isEmpty() || !adapter.supportsModExtension(extension)) {
                    toast("An active Chocolate Doom add-on is missing its source or uses an unsupported file type: " + name);
                    return;
                }
                String relative = String.format(java.util.Locale.ROOT, "mods/mod_%03d.%s", modIndex++, extension);
                try {
                    stageEntries.add(new StorageRepository.FileEntry(name, relative, Uri.parse(uriValue), false));
                    stagedModPaths.add(relative);
                } catch (RuntimeException e) {
                    toast("An active add-on has an invalid Android file reference: " + name);
                    return;
                }
            }
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "chocolate-doom", game.id, profileId);


                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File primaryWad = new java.io.File(session, "game/iwad.wad");
                List<java.io.File> stagedMods = new ArrayList<>();
                for (String relative : stagedModPaths) stagedMods.add(new java.io.File(session, relative));
                EngineLaunchRequest request = new EngineLaunchRequest("chocolate-doom", game.id, session, primaryWad,
                        stagedMods, profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game");
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "mods");
                    } catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "Chocolate Doom Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("Chocolate Doom launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("Chocolate Doom", launchFailure);
            });
        });
    }

    private void launchUHexen2Profile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Hexen II profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof UHexen2RuntimeAdapter)) {
            toast("This profile is not assigned to the uHexen2 runtime.");
            return;
        }
        UHexen2RuntimeStatus runtimeStatus = ((UHexen2RuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("uHexen2 ARM64 runtime is not built and verified: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("uHexen2 archive add-ons are disabled until directory-based mod support is verified.");
                    return;
                }
            }
        }
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No Hexen II package signature was detected. Import the complete game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            toast("The detected Hexen II package cannot be opened. Re-import the game data folder.");
            return;
        }

        boolean portals = "hexen2-portals".equals(game.id);
        String selectedDirectory = portals ? "portals" : "data1";
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, selectedDirectory);
        if (sourcePrefix == null) {
            toast("The Hexen II package must remain beneath a named installation root with data1/ and portals/ folders.");
            return;
        }
        String prefixLower = sourcePrefix.toLowerCase(java.util.Locale.ROOT);
        java.util.Map<String, StorageRepository.FileEntry> staged = new java.util.LinkedHashMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null) continue;
            String lower = relative.toLowerCase(java.util.Locale.ROOT);
            if (!lower.startsWith(prefixLower)) continue;
            String suffix = lower.substring(prefixLower.length());
            String target = null;
            if ("data1/pak0.pak".equals(suffix)) target = "game-incoming/data1/pak0.pak";
            else if ("data1/pak1.pak".equals(suffix)) target = "game-incoming/data1/pak1.pak";
            else if (portals && "portals/pak3.pak".equals(suffix)) target = "game-incoming/portals/pak3.pak";
            if (target != null && !staged.containsKey(target)) {
                staged.put(target, new StorageRepository.FileEntry(entry.name, target, entry.uri, false));
            }
        }
        if (!staged.containsKey("game-incoming/data1/pak0.pak")
                || !staged.containsKey("game-incoming/data1/pak1.pak")
                || (portals && !staged.containsKey("game-incoming/portals/pak3.pak"))) {
            toast(portals
                    ? "Portal of Praevus requires data1/pak0.pak, data1/pak1.pak and portals/pak3.pak from the same installation."
                    : "Registered Hexen II requires both data1/pak0.pak and data1/pak1.pak.");
            return;
        }

        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>(staged.values());
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "uhexen2", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File pak0 = new java.io.File(session, "game-incoming/data1/pak0.pak");
                java.io.File primary = portals ? new java.io.File(session, "game-incoming/portals/pak3.pak") : pak0;
                java.io.File base = portals ? pak0 : null;
                EngineLaunchRequest request = new EngineLaunchRequest("uhexen2", game.id, session, primary, base,
                        Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
                // Keep validated source archives for the shared launch-stage cache.
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "uHexen2 Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("uHexen2 launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("uHexen2", launchFailure);
            });
        });
    }

    private void launchSeriousSamProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Serious Sam profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof SeriousSamRuntimeAdapter)) {
            toast("This profile is not assigned to the Serious Sam runtime.");
            return;
        }
        SeriousSamRuntimeStatus runtimeStatus = ((SeriousSamRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("Serious Sam ARM64 runtime is not built and verified. See Settings for the missing components.");
            return;
        }
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No Serious Sam Second Encounter GRO package was detected. Import the complete game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry marker = findMatchedGameFile(detection);
        if (marker == null || marker.uri == null) {
            toast("The detected Serious Sam package cannot be opened. Re-import the game data folder.");
            return;
        }
        String markerPath = normalizeGamePath(marker.relativePath, marker.name);
        int slash = markerPath == null ? -1 : markerPath.lastIndexOf('/');
        String sourcePrefix = slash < 0 ? "" : markerPath.substring(0, slash + 1);
        if (markerPath == null || !marker.name.equalsIgnoreCase("SE1_00.gro")) {
            toast("The detected Serious Sam marker file is not SE1_00.gro.");
            return;
        }
        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.LinkedHashMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.regionMatches(true, 0, sourcePrefix, 0, sourcePrefix.length())) continue;
            String suffix = relative.substring(sourcePrefix.length());
            for (String required : com.oagin.app.engine.serioussam.SeriousSamRuntimeSpec.REQUIRED_GAME_FILES) {
                if (required.equalsIgnoreCase(suffix)) found.put(required, entry);
            }
        }
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        for (String required : com.oagin.app.engine.serioussam.SeriousSamRuntimeSpec.REQUIRED_GAME_FILES) {
            StorageRepository.FileEntry entry = found.get(required);
            if (entry == null) {
                toast("Serious Sam install is incomplete. Missing " + required + ". Import all eight GRO files from one installation.");
                return;
            }
            stageEntries.add(new StorageRepository.FileEntry(entry.name, "game-incoming/" + required, entry.uri, false));
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("Serious Sam profile add-ons are not supported by the current Android port. Disable them before launch.");
                    return;
                }
            }
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "serioussam", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File primary = new java.io.File(session, "game-incoming/SE1_00.gro");
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(new EngineLaunchRequest("serioussam", game.id, session, primary,
                        Collections.emptyList(), profile.optString("name", "Default")));
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "Serious Sam Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("Serious Sam launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("Serious Sam", launchFailure);
            });
        });
    }

    private void launchFteqwProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected game profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof FteqwRuntimeAdapter)) {
            toast("This profile is not assigned to the FTEQW runtime.");
            return;
        }
        FteqwRuntimeStatus runtimeStatus = ((FteqwRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("FTEQW runtime is not installed or has not passed verification. See Settings.");
            return;
        }

        // Old profiles may still store gameId=quake1 even when the scanned installation
        // is the KEX rerelease. Prefer the explicit Enhanced data match and preserve the
        // classic route only when no rerelease marker/KPF was found.
        String launchGameId = gameId;
        GameDetectionResult detection = detectionResults.get(gameId);
        boolean upgradedToEnhanced = false;
        if ("quake1".equals(gameId)) {
            GameDetectionResult enhanced = detectionResults.get("quake1-enhanced");
            if (enhanced != null && enhanced.isDetected() && !enhanced.matchedFiles.isEmpty()) {
                launchGameId = "quake1-enhanced";
                detection = enhanced;
                upgradedToEnhanced = true;
                OAginLogger.info("FTEQW_PROFILE_AUTO_UPGRADED",
                        "storedGameId=quake1 launchGameId=quake1-enhanced reason=KEX-rerelease-data-detected");
            }
        }
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No unambiguous FTEQW game-data signature was detected. Import the complete game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry gameSource = findMatchedGameFile(detection);
        if (gameSource == null || gameSource.uri == null) {
            toast("The detected FTEQW package cannot be opened. Re-import the game data folder.");
            return;
        }

        FteqwLaunchPlan plan;
        try { plan = FteqwLaunchPlan.forGame(launchGameId); }
        catch (IOException e) { toast("FTEQW does not support this game: " + safeError(e.getMessage())); return; }
        String primaryRelative = plan.primaryPackageRelativePath;
        String sourcePath = normalizeGamePath(gameSource.relativePath, gameSource.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, plan.primaryGameDirectory);
        if (sourcePrefix == null) {
            toast("The detected FTEQW package is not inside its expected game directory.");
            return;
        }

        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        java.util.Set<String> stagedRelativePaths = new java.util.HashSet<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.startsWith(sourcePrefix)) continue;
            String suffix = relative.substring(sourcePrefix.length());
            String targetRelative = remapFteqwGamePath(suffix, plan.dataDirectories, plan.additionalRootFiles);
            if (targetRelative == null) continue;
            String staged = "game-incoming/" + targetRelative;
            if (stagedRelativePaths.add(staged)) {
                stageEntries.add(new StorageRepository.FileEntry(entry.name, staged, entry.uri, false));
            }
        }
        if (!stagedRelativePaths.contains("game-incoming/" + primaryRelative)) {
            toast("The primary game package could not be included in the private FTEQW staging set.");
            return;
        }
        for (String rootFile : plan.additionalRootFiles) {
            if (!stagedRelativePaths.contains("game-incoming/" + rootFile)) {
                toast("Quake Enhanced requires the complete rerelease folder, including its basedir file: " + rootFile);
                OAginLogger.warn("FTEQW_ENHANCED_BASEDIR_FILE_MISSING",
                        "launchGameId=" + launchGameId + " expected=" + rootFile + " sourceRoot=" + sourcePrefix);
                return;
            }
        }
        OAginLogger.info("FTEQW_LAUNCH_PREFLIGHT", "gameId=" + launchGameId
                + " selectedProfileGameId=" + gameId
                + " autoEnhanced=" + upgradedToEnhanced
                + " primary=" + primaryRelative
                + " sourceRoot=" + sourcePrefix
                + " stagedFiles=" + stageEntries.size()
                + " basedirFiles=" + plan.additionalRootFiles);

        JSONArray profileMods = profile.optJSONArray("mods");
        List<String> stagedModPaths = new ArrayList<>();
        if (profileMods != null) {
            int modIndex = 0;
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod == null || !mod.optBoolean("enabled", true)) continue;
                String uriValue = mod.optString("uri", "");
                String name = mod.optString("name", "");
                String extension = mod.optString("extension", ModFileInspector.extensionOf(name)).toLowerCase(java.util.Locale.ROOT);
                if (uriValue.isEmpty() || name.isEmpty() || !adapter.supportsModExtension(extension)) {
                    toast("An active FTEQW mod is missing its source or uses an unsupported archive type: " + name);
                    return;
                }
                String relative = String.format(java.util.Locale.ROOT, "mods/mod_%03d.%s", modIndex++, extension);
                try {
                    stageEntries.add(new StorageRepository.FileEntry(name, relative, Uri.parse(uriValue), false));
                    stagedModPaths.add(relative);
                } catch (RuntimeException e) {
                    toast("An active mod has an invalid Android file reference: " + name);
                    return;
                }
            }
        }

        final String selectedLaunchGameId = launchGameId;
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "fteqw", selectedLaunchGameId, profileId);


                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                OAginLogger.info("FTEQW_STAGING_READY", "gameId=" + selectedLaunchGameId
                        + " entries=" + stageEntries.size() + " session=" + session.getName());
                java.io.File primary = new java.io.File(session, "game-incoming/" + primaryRelative);
                java.io.File base = null;
                if (plan.requiresBaseGame) {
                    base = new java.io.File(session, "game-incoming/" + plan.baseGameDirectories.get(0) + "/pak0.pak");
                }
                List<java.io.File> stagedMods = new ArrayList<>();
                for (String relative : stagedModPaths) stagedMods.add(new java.io.File(session, relative));
                EngineLaunchRequest request = new EngineLaunchRequest("fteqw", selectedLaunchGameId, session, primary, base,
                        stagedMods, profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
                com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming");
                com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "mods");
            } catch (Exception e) {
                OAginLogger.error("FTEQW_LAUNCH_FAILED", "storedGameId=" + gameId
                        + " selectedLaunchGameId=" + selectedLaunchGameId + " profileId=" + profileId, e);
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + selectedLaunchGameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming");
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "mods");
                    } catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "FTEQW Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("FTEQW launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("FTEQW", launchFailure);
            });
        });
    }

    private void launchOpenJkProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Jedi Knight profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof OpenJkRuntimeAdapter)) {
            toast("This profile is not assigned to OpenJK.");
            return;
        }
        OpenJkRuntimeStatus runtimeStatus = ((OpenJkRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("OpenJK runtime is not installed or verified: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("OpenJK add-on loading is disabled until the Android fs_game/profile bridge is verified.");
                    return;
                }
            }
        }

        // Source import is only a first-run fallback. A profile that already has
        // private base/ data must be launched from that directory without copying
        // or overwriting files from the SAF source again.
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        String sourceFailure = "No Jedi title/base/assets0.pk3 folder was detected. Select the full Jedi Knight II or Jedi Academy installation folder.";
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection != null && detection.isDetected() && !detection.matchedFiles.isEmpty()) {
            StorageRepository.FileEntry gameSource = findMatchedGameFile(detection);
            if (gameSource == null || gameSource.uri == null) {
                sourceFailure = "The detected Jedi assets0.pk3 cannot be opened. Re-select the full game folder.";
            } else {
                String sourcePath = normalizeGamePath(gameSource.relativePath, gameSource.name);
                List<OpenJkGameDataStager.SourceFile<StorageRepository.FileEntry>> sourceFiles = new ArrayList<>();
                for (StorageRepository.FileEntry entry : scannedFiles) {
                    if (entry == null || entry.directory || entry.uri == null) continue;
                    sourceFiles.add(new OpenJkGameDataStager.SourceFile<>(
                            entry.name, entry.relativePath, entry));
                }
                try {
                    List<OpenJkGameDataStager.StagedFile<StorageRepository.FileEntry>> selectedFiles =
                            OpenJkGameDataStager.selectFiles(sourcePath, sourceFiles);
                    for (OpenJkGameDataStager.StagedFile<StorageRepository.FileEntry> selected : selectedFiles) {
                        StorageRepository.FileEntry source = selected.source;
                        stageEntries.add(new StorageRepository.FileEntry(
                                source.name, selected.stagedRelativePath, source.uri, false));
                    }
                    if (stageEntries.isEmpty()) {
                        sourceFailure = "The detected base/ directory does not contain any readable game files.";
                    } else {
                        Log.i("OAgin.Launch", "OpenJK first-import candidate contains " + stageEntries.size()
                                + " files beneath " + sourcePath);
                    }
                } catch (IOException stagingError) {
                    sourceFailure = safeError(stagingError.getMessage());
                }
            }
        }
        final String stageFailure = sourceFailure;
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            OpenJkProfileDataStore.Layout layout = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "openjk", game.id, profileId);
                layout = OpenJkProfileDataStore.resolve(session);

                if (layout.baseDirectoryExisted) {
                    Log.i("OAgin.Launch", "Reusing existing OpenJK base/ directory: "
                            + layout.baseDirectory.getAbsolutePath() + " (read-only staging path selection).");
                } else {
                    if (stageEntries.isEmpty()) throw new IOException(stageFailure);
                    com.oagin.app.storage.FileStager.stageEntries(this, stageEntries, session,
                            com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                            com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener());
                    Log.i("OAgin.Launch", "Created profile-private OpenJK base/ directory and imported "
                            + stageEntries.size() + " files.");
                }

                java.io.File primary = new java.io.File(layout.baseDirectory, "assets0.pk3");
                EngineLaunchRequest request = new EngineLaunchRequest("openjk", game.id,
                        layout.gameRootDirectory, primary, Collections.emptyList(),
                        profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data reuse/import or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                // Never delete game-incoming/: it may contain a previous valid Jedi installation.
                if (layout != null && !layout.baseDirectoryExisted) {
                    try { OpenJkProfileDataStore.removeEmptyCreatedDirectories(layout); }
                    catch (IOException cleanupError) { failure += " (empty first-import directory cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "OpenJK Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("OpenJK launch request accepted by Android; native gameplay has not yet been confirmed.");
                } else showLaunchFailureDialog("OpenJK", launchFailure);
            });
        });
    }

    private void launchRtcwProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Return to Castle Wolfenstein profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof RtcwRuntimeAdapter)) {
            toast("This profile is not assigned to the RTCW single-player runtime.");
            return;
        }
        RtcwRuntimeStatus runtimeStatus = ((RtcwRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("RTCW ARM64 runtime is not installed or verified: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("RTCW external mods are disabled in this single-player integration.");
                    return;
                }
            }
        }

        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("The complete RTCW single-player data set was not detected. Import the original game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry marker = null;
        for (String matched : detection.matchedFiles) {
            if (matched == null || !matched.replace((char) 92, '/').toLowerCase(Locale.ROOT).endsWith("main/pak0.pk3")) continue;
            for (StorageRepository.FileEntry entry : scannedFiles) {
                if (entry == null || entry.directory || entry.uri == null) continue;
                String candidate = entry.relativePath == null || entry.relativePath.isEmpty() ? entry.name : entry.relativePath;
                if (candidate != null && candidate.equalsIgnoreCase(matched)) { marker = entry; break; }
            }
            if (marker != null) break;
        }
        if (marker == null || marker.uri == null) {
            toast("The detected RTCW main/pak0.pk3 cannot be opened. Re-select the full game installation folder.");
            return;
        }

        String sourcePath = normalizeGamePath(marker.relativePath, marker.name);
        List<RtcwGameDataStager.SourceFile<StorageRepository.FileEntry>> sourceFiles = new ArrayList<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            sourceFiles.add(new RtcwGameDataStager.SourceFile<>(entry.name, entry.relativePath, entry));
        }
        final List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        String stageFailureValue;
        try {
            List<RtcwGameDataStager.StagedFile<StorageRepository.FileEntry>> selected =
                    RtcwGameDataStager.selectFiles(sourcePath, sourceFiles);
            for (RtcwGameDataStager.StagedFile<StorageRepository.FileEntry> file : selected) {
                StorageRepository.FileEntry source = file.source;
                stageEntries.add(new StorageRepository.FileEntry(source.name, file.stagedRelativePath, source.uri, false));
            }
            stageFailureValue = null;
        } catch (IOException failure) {
            stageFailureValue = safeError(failure.getMessage());
        }
        final String stageFailure = stageFailureValue;

        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            String failure = null;
            java.io.File session = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "rtcw", game.id, profileId);
                java.io.File gameRoot = new java.io.File(session, "game-incoming");
                if (stageFailure != null) throw new IOException(stageFailure);
                if (stageEntries.size() != 5) throw new IOException("RTCW staging must contain exactly five campaign PK3 files.");
                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES,
                        launchStageProgressListener(), "game-incoming");
                // Revalidate after cache hit/miss; source changes invalidate the cache fingerprint.
                com.oagin.rtcw.RtcwGameDataValidator.validate(gameRoot);
                java.io.File primary = new java.io.File(gameRoot, "main/pak0.pk3");
                EngineLaunchRequest request = new EngineLaunchRequest("rtcw", game.id, gameRoot,
                        primary, Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("RTCW campaign files are ready. Starting the isolated SDL2 engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF",
                        "engineId=" + request.engineId + " gameId=" + request.gameId
                                + " profile=" + request.profileName + " data=private-five-pk3");
            } catch (Exception error) {
                Log.e("OAgin.Launch", "RTCW private data staging or Android Activity hand-off failed for " + gameId, error);
                failure = safeError(error.getMessage());
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "RTCW Android Activity request returned; native gameplay is not yet confirmed.");
                    toast("RTCW launch request accepted by Android; native gameplay has not yet been confirmed.");
                } else {
                    showLaunchFailureDialog("Return to Castle Wolfenstein", launchFailure);
                }
            });
        });
    }

    private static String xashGameDirectoryName(String gameId) {
        if ("half-life".equals(gameId)) return "valve";
        if ("half-life-opfor".equals(gameId)) return "gearbox";
        if ("half-life-blueshift".equals(gameId)) return "bshift";
        return null;
    }

    private void launchIoquake3Profile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Quake III profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof Ioquake3RuntimeAdapter)) {
            toast("This profile is not assigned to ioquake3.");
            return;
        }
        Ioquake3RuntimeStatus runtimeStatus = ((Ioquake3RuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("ioquake3 runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("External ioquake3 mods are not supported by this runtime profile. Disable them before launch.");
                    return;
                }
            }
        }
        String selectedDirectory = Ioquake3RuntimeSpec.selectedPackageDirectory(gameId);
        GameDetectionResult detection = detectionResults.get(game.id);
        if (selectedDirectory == null || detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No Quake III PK3 signature was detected. Import the complete game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            toast("The detected Quake III PK3 cannot be opened. Re-import the game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, selectedDirectory);
        if (sourcePrefix == null) {
            toast("The detected PK3 is not directly inside its expected Quake III game directory.");
            return;
        }

        List<String> allowedDirs = new ArrayList<>();
        if ("openarena".equals(gameId)) {
            allowedDirs.add("baseoa");
        } else {
            allowedDirs.add("baseq3");
            if ("quake3-team-arena".equals(gameId)) allowedDirs.add("missionpack");
        }
        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.TreeMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.regionMatches(true, 0, sourcePrefix, 0, sourcePrefix.length())) continue;
            String suffix = relative.substring(sourcePrefix.length());
            String[] parts = suffix.split("/", -1);
            if (parts.length != 2 || parts[0].isEmpty() || parts[1].isEmpty()) continue;
            String folder = parts[0].toLowerCase(java.util.Locale.ROOT);
            if (!allowedDirs.contains(folder) || !parts[1].toLowerCase(java.util.Locale.ROOT).endsWith(".pk3")) continue;
            String key = folder + "/" + parts[1].toLowerCase(java.util.Locale.ROOT);
            if (found.put(key, entry) != null) {
                toast("Duplicate or case-colliding ioquake3 PK3 package detected: " + key);
                return;
            }
        }
        String primaryRelative = selectedDirectory + "/pak0.pk3";
        if (!found.containsKey(primaryRelative)) {
            toast("The selected ioquake3 installation is missing " + primaryRelative + ".");
            return;
        }
        if ("quake3-team-arena".equals(gameId) && !found.containsKey("baseq3/pak0.pk3")) {
            toast("Team Arena requires the original Quake III baseq3/pak0.pk3 package.");
            return;
        }
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        for (java.util.Map.Entry<String, StorageRepository.FileEntry> item : found.entrySet()) {
            StorageRepository.FileEntry entry = item.getValue();
            String path = item.getKey();
            stageEntries.add(new StorageRepository.FileEntry(entry.name, "game-incoming/" + path, entry.uri, false));
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "ioquake3", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                OAginLogger.info("BFG_STAGING_COMPLETE", "profileId=" + profileId
                        + " stagedFiles=" + stageEntries.size() + " session=" + session.getName());
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, primaryRelative);
                java.io.File baseGame = "quake3-team-arena".equals(game.id)
                        ? new java.io.File(incoming, "baseq3/pak0.pk3") : null;
                EngineLaunchRequest request = new EngineLaunchRequest("ioquake3", game.id, incoming,
                        primary, baseGame, Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "ioquake3 Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("ioquake3 launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("ioquake3", launchFailure);
            });
        });
    }

    private boolean hasWindowsOutlastExecutable() {
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (OutlastDataCompatibility.isWindowsExecutablePath(relative)) return true;
        }
        return false;
    }

    private void launchOutlastProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Outlast profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof OutlastRuntimeAdapter)) {
            toast("This profile is not assigned to the Outlast Linux runtime.");
            return;
        }
        OutlastRuntimeStatus runtimeStatus = ((OutlastRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("Outlast runtime is not ready: " + runtimeStatus.summary());
            return;
        }

        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("Outlast external mods are disabled until Linux-port compatibility is verified.");
                    return;
                }
            }
        }

        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.size() != 1) {
            if (hasWindowsOutlastExecutable()) {
                toast("A Windows Outlast GOG installation was detected. This Android Core requires the Linux Binaries/Linux/OLGame.x86_64 executable; Windows OLGame.exe cannot be loaded or fixed by renaming it.");
            } else {
                toast("Exactly one Outlast Linux installation must be detected. Put the complete GOG Linux folder in OAgin/Games/Outlast and scan again.");
            }
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            toast("The detected Outlast Linux executable cannot be opened. Re-import the complete Linux game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String executableMarker = "binaries/linux/olgame.x86_64";
        String lowerPath = sourcePath == null ? "" : sourcePath.toLowerCase(java.util.Locale.ROOT);
        int markerIndex = lowerPath.lastIndexOf(executableMarker);
        if (markerIndex < 0) {
            toast("The Outlast Linux executable must be stored under Binaries/Linux/OLGame.x86_64.");
            return;
        }
        String sourcePrefix = sourcePath.substring(0, markerIndex);
        String sourcePrefixLower = sourcePrefix.toLowerCase(java.util.Locale.ROOT);

        java.io.File directGameRoot = null;
        if ("file".equalsIgnoreCase(matched.uri.getScheme())) {
            java.io.File executable = new java.io.File(matched.uri.getPath());
            java.io.File linux = executable.getParentFile();
            java.io.File binaries = linux == null ? null : linux.getParentFile();
            directGameRoot = binaries == null ? null : binaries.getParentFile();
            if (directGameRoot != null && (!directGameRoot.isDirectory()
                    || !new java.io.File(directGameRoot, "Engine").isDirectory()
                    || !new java.io.File(directGameRoot, "OLGame").isDirectory())) {
                directGameRoot = null;
            }
        }

        final java.io.File selectedDirectRoot = directGameRoot;
        final List<StorageRepository.FileEntry> importEntries = new ArrayList<>();
        if (selectedDirectRoot == null) {
            java.util.Map<String, StorageRepository.FileEntry> found = new java.util.TreeMap<>();
            for (StorageRepository.FileEntry entry : scannedFiles) {
                if (entry == null || entry.directory || entry.uri == null) continue;
                String relative = normalizeGamePath(entry.relativePath, entry.name);
                if (relative == null) continue;
                String lower = relative.toLowerCase(java.util.Locale.ROOT);
                if (!lower.startsWith(sourcePrefixLower)) continue;
                String suffix = relative.substring(sourcePrefix.length()).replace('\\', '/');
                String[] parts = suffix.split("/", -1);
                boolean unsafe = suffix.startsWith("/") || suffix.indexOf(':') >= 0;
                for (String part : parts) {
                    if (part.isEmpty() || ".".equals(part) || "..".equals(part)) unsafe = true;
                }
                if (unsafe) {
                    toast("An unsafe path was found in the Outlast Linux game folder: " + entry.name);
                    return;
                }
                String target = "game-incoming/" + suffix;
                String key = target.toLowerCase(java.util.Locale.ROOT);
                if (found.put(key, new StorageRepository.FileEntry(entry.name, target, entry.uri, false)) != null) {
                    toast("Duplicate or case-colliding Outlast game file detected: " + suffix);
                    return;
                }
            }
            if (!found.containsKey("game-incoming/binaries/linux/olgame.x86_64")
                    || found.isEmpty()) {
                toast("The complete Outlast Linux folder could not be collected. Include Binaries/, Engine/ and OLGame/.");
                return;
            }
            importEntries.addAll(found.values());
        }

        if (outlastLaunchInProgress) {
            OAginLogger.warn("OUTLAST_DUPLICATE_LAUNCH_IGNORED",
                    "profileId=" + profileId + " reason=staging-or-activity-handoff");
            toast("Outlast is already being prepared. Wait for the current launch to finish.");
            return;
        }
        outlastLaunchInProgress = true;
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            boolean stagingAttempted = false;
            String failure = null;
            try {
                java.io.File gameRoot = selectedDirectRoot;
                if (gameRoot == null) {
                    session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                            this, "outlast", game.id, profileId);
                    java.io.File incoming = new java.io.File(session, "game-incoming");
                    boolean reusable = false;
                    if (incoming.isDirectory()) {
                        try {
                            OutlastGameDataInspector.validateBase(incoming);
                            reusable = true;
                        } catch (IOException incompleteImport) {
                            Log.i("OAgin.Launch", "Existing Outlast staging tree is incomplete; re-importing the selected Linux source: "
                                    + safeError(incompleteImport.getMessage()));
                        }
                    }
                    if (!reusable) {
                        stagingAttempted = true;
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming");
                        com.oagin.app.storage.FileStager.stageEntries(this, importEntries, session,
                                com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                                com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener());
                    }
                    gameRoot = incoming;
                }
                java.io.File executable = new java.io.File(gameRoot, "Binaries/Linux/OLGame.x86_64");
                EngineLaunchRequest request = new EngineLaunchRequest("outlast", game.id, gameRoot,
                        executable, Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=outlast gameId=" + game.id
                        + " profile=" + request.profileName + " source="
                        + (selectedDirectRoot != null ? "shared-file-tree" : "private-saf-staging")
                        + " importedFiles=" + importEntries.size());
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Outlast Linux game-data validation/staging or Activity hand-off failed.", e);
                failure = safeError(e.getMessage());
                if (session != null && stagingAttempted) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming");
                    } catch (IOException cleanupError) {
                        failure += " (staging cleanup also failed)";
                    }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                outlastLaunchInProgress = false;
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "Outlast Android Activity request returned; native gameplay is not yet device-confirmed.");
                    toast("Outlast launch request accepted; native startup is being checked.");
                } else {
                    showLaunchFailureDialog("Outlast", launchFailure);
                }
            });
        });
    }

    private void launchDoom3BfgProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected DOOM 3 BFG profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof Doom3BfgRuntimeAdapter)) {
            toast("This profile is not assigned to the DOOM 3 BFG runtime.");
            return;
        }
        Doom3BfgRuntimeStatus runtimeStatus = ((Doom3BfgRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("DOOM 3 BFG runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("External DOOM 3 BFG mods are disabled until BFG mod search paths are verified.");
                    return;
                }
            }
        }

        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.size() != 1) {
            toast("Exactly one DOOM 3 BFG installation must be detected. Import one complete BFG Edition base/ directory and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            toast("The detected DOOM 3 BFG resource container cannot be opened. Re-import the complete game folder.");
            return;
        }

        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, "base");
        if (sourcePrefix == null) {
            toast("The detected _common.resources file must be directly inside the BFG base/ directory.");
            return;
        }
        String prefixLower = sourcePrefix.toLowerCase(java.util.Locale.ROOT);
        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.TreeMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null) continue;
            String lower = relative.toLowerCase(java.util.Locale.ROOT);
            if (!lower.startsWith(prefixLower)) continue;

            String suffix = relative.substring(sourcePrefix.length()).replace('\\', '/');
            String lowerSuffix = suffix.toLowerCase(java.util.Locale.ROOT);
            if (!lowerSuffix.startsWith("base/")) continue;
            String[] parts = suffix.split("/", -1);
            boolean unsafe = suffix.startsWith("/") || suffix.indexOf(':') >= 0;
            for (String part : parts) {
                if (part.isEmpty() || ".".equals(part) || "..".equals(part)) unsafe = true;
            }
            if (unsafe) {
                toast("An unsafe path was found in the DOOM 3 BFG base/ directory: " + entry.name);
                return;
            }

            String target = "game-incoming/" + suffix;
            String key = target.toLowerCase(java.util.Locale.ROOT);
            if (found.put(key, new StorageRepository.FileEntry(entry.name, target, entry.uri, false)) != null) {
                toast("Duplicate or case-colliding DOOM 3 BFG file detected: " + suffix);
                return;
            }
        }
        String primaryKey = "game-incoming/base/_common.resources";
        if (!found.containsKey(primaryKey)) {
            toast("The BFG base/_common.resources file could not be included in the private staging set.");
            return;
        }
        if (found.isEmpty()) {
            toast("The selected DOOM 3 BFG base/ directory is empty.");
            return;
        }

        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>(found.values());
        if (doom3BfgLaunchInProgress) {
            OAginLogger.warn("BFG_DUPLICATE_LAUNCH_IGNORED",
                    "profileId=" + profileId + " reason=staging-or-activity-handoff");
            toast("DOOM 3 BFG is already being prepared. Wait for the current launch to finish.");
            return;
        }
        // This profile reuses a single persistent game-incoming directory. Do not let a
        // repeated Play tap queue a second clear/copy operation while the first Activity
        // is opening and validating the files it has just staged.
        doom3BfgLaunchInProgress = true;
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "doom3bfg", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, "base/_common.resources");
                if (!primary.isFile() || !primary.canRead()) {
                    throw new IOException("Staged BFG base/_common.resources is missing or unreadable.");
                }
                EngineLaunchRequest request = new EngineLaunchRequest("doom3bfg", game.id, incoming,
                        primary, Collections.emptyList(), profile.optString("name", "Default"));
                OAginLogger.info("BFG_ADAPTER_HANDOFF_BEGIN", "gameId=" + game.id
                        + " profileId=" + profileId + " primaryBytes=" + primary.length());
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName
                        + " stagedFiles=" + stageEntries.size());
            } catch (Exception e) {
                OAginLogger.error("BFG_LAUNCH_EXECUTOR_FAILED", "gameId=" + gameId
                        + " profileId=" + profileId, e);
                Log.e("OAgin.Launch", "BFG game-data staging or Android Activity hand-off failed.", e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming");
                    } catch (IOException cleanupError) {
                        failure += " (staging cleanup also failed)";
                    }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                doom3BfgLaunchInProgress = false;
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "DOOM 3 BFG Android Activity request returned; native startup is unconfirmed.");
                    toast("DOOM 3 BFG launch request accepted; native startup is being checked.");
                } else {
                    showLaunchFailureDialog("DOOM 3 BFG", launchFailure);
                }
            });
        });
    }

    private void launchDhewm3Profile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected DOOM 3 profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof Dhewm3RuntimeAdapter)) {
            toast("This profile is not assigned to dhewm3.");
            return;
        }
        Dhewm3RuntimeStatus runtimeStatus = ((Dhewm3RuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("dhewm3 runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("External dhewm3 mods are disabled for the offline-only Android runtime.");
                    return;
                }
            }
        }
        boolean roe = "doom3-roe".equals(gameId);
        String selectedDirectory = roe ? "d3xp" : "base";
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No DOOM 3 PK4 signature was detected. Import the full 1.3.1 game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            toast("The detected DOOM 3 PK4 cannot be opened. Re-import the complete game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, selectedDirectory);
        if (sourcePrefix == null) {
            toast("The detected PK4 is not directly inside its expected DOOM 3 data directory.");
            return;
        }
        java.util.Set<String> required = new java.util.LinkedHashSet<>();
        for (int i = 0; i <= 8; i++) required.add(String.format(java.util.Locale.ROOT, "base/pak%03d.pk4", i));
        if (roe) {
            required.add("d3xp/pak000.pk4");
            required.add("d3xp/pak001.pk4");
        }
        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.TreeMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.regionMatches(true, 0, sourcePrefix, 0, sourcePrefix.length())) continue;
            String suffix = relative.substring(sourcePrefix.length());
            String[] parts = suffix.split("/", -1);
            if (parts.length != 2 || parts[0].isEmpty() || parts[1].isEmpty()) continue;
            String key = parts[0].toLowerCase(java.util.Locale.ROOT) + "/" + parts[1].toLowerCase(java.util.Locale.ROOT);
            if (!required.contains(key)) continue;
            if (found.put(key, entry) != null) {
                toast("Duplicate or case-colliding DOOM 3 PK4 package detected: " + key);
                return;
            }
        }
        for (String key : required) {
            if (!found.containsKey(key)) {
                toast("The selected installation is incomplete. Missing required package: " + key);
                return;
            }
        }
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        for (String key : required) {
            StorageRepository.FileEntry entry = found.get(key);
            stageEntries.add(new StorageRepository.FileEntry(entry.name, "game-incoming/" + key, entry.uri, false));
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "dhewm3", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, roe ? "d3xp/pak000.pk4" : "base/pak000.pk4");
                java.io.File baseGame = roe ? new java.io.File(incoming, "base/pak000.pk4") : null;
                EngineLaunchRequest request = new EngineLaunchRequest("dhewm3", game.id, incoming,
                        primary, baseGame, Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "dhewm3 Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("dhewm3 launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("dhewm3", launchFailure);
            });
        });
    }

    private void launchQuakeSpasmProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Quake profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof QuakeSpasmRuntimeAdapter)) {
            toast("This profile is not assigned to QuakeSpasm.");
            return;
        }
        QuakeSpasmRuntimeStatus runtimeStatus = ((QuakeSpasmRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("QuakeSpasm runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("QuakeSpasm external mods are not supported by this runtime profile. Disable them before launch.");
                    return;
                }
            }
        }
        String selectedDirectory = QuakeSpasmRuntimeSpec.gameDirectory(gameId);
        GameDetectionResult detection = detectionResults.get(game.id);
        if (selectedDirectory == null || detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No Quake PAK signature was detected. Import the complete Quake game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            toast("The detected Quake PAK cannot be opened. Re-import the game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, selectedDirectory);
        if (sourcePrefix == null) {
            toast("The detected PAK is not directly inside its expected Quake game directory.");
            return;
        }
        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.LinkedHashMap<>();
        java.util.Set<String> allowed = new java.util.HashSet<>();
        allowed.add("id1/pak0.pak");
        allowed.add("id1/pak1.pak");
        if (!"quake1".equals(gameId)) allowed.add(selectedDirectory + "/pak0.pak");
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.regionMatches(true, 0, sourcePrefix, 0, sourcePrefix.length())) continue;
            String suffix = relative.substring(sourcePrefix.length()).toLowerCase(java.util.Locale.ROOT);
            if (!allowed.contains(suffix)) continue;
            if (found.put(suffix, entry) != null) {
                toast("Duplicate or case-colliding Quake package detected: " + suffix);
                return;
            }
        }
        if (!found.containsKey("id1/pak0.pak")) {
            toast("Quake base data is incomplete: id1/pak0.pak is required.");
            return;
        }
        if (!"quake1".equals(gameId) && !found.containsKey("id1/pak1.pak")) {
            toast("The selected Quake mission pack requires the original id1/pak1.pak file.");
            return;
        }
        String selectedPak = "quake1".equals(gameId) ? "id1/pak0.pak" : selectedDirectory + "/pak0.pak";
        if (!found.containsKey(selectedPak)) {
            toast("The selected Quake mission-pack PAK could not be staged: " + selectedPak);
            return;
        }
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        for (String path : allowed) {
            StorageRepository.FileEntry entry = found.get(path);
            if (entry != null) stageEntries.add(new StorageRepository.FileEntry(entry.name, "game-incoming/" + path, entry.uri, false));
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "quakespasm", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, selectedPak);
                java.io.File basePak0 = new java.io.File(incoming, "id1/pak0.pak");
                EngineLaunchRequest request = new EngineLaunchRequest("quakespasm", game.id, session, primary,
                        "quake1".equals(game.id) ? null : basePak0, Collections.emptyList(),
                        profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "QuakeSpasm Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("QuakeSpasm launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("QuakeSpasm", launchFailure);
            });
        });
    }

    private void launchQuake4Profile(String gameId, String profileId, boolean multiplayer) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !"quake4".equals(game.id)
                || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected Quake 4 profile is no longer available.");
            return;
        }
        EngineAdapter candidate = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(candidate instanceof Quake4RuntimeAdapter)) {
            toast("This profile is not assigned to the Quake 4 openQ4 runtime.");
            return;
        }
        Quake4RuntimeAdapter adapter = (Quake4RuntimeAdapter) candidate;
        Quake4RuntimeStatus runtimeStatus = adapter.status();
        if (!runtimeStatus.ready) {
            toast("Quake 4 runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("External Quake 4 mods are not enabled in this Android build. Disable them before launch.");
                    return;
                }
            }
        }
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No Quake 4 q4base/pak001.pk4 signature was detected. Import the complete 1.4.2 game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry marker = findMatchedGameFile(detection);
        if (marker == null || marker.uri == null) {
            toast("The detected Quake 4 package cannot be opened. Re-import the complete game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(marker.relativePath, marker.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, "q4base");
        if (sourcePrefix == null) {
            toast("The detected Quake 4 PK4 is not inside its expected q4base directory.");
            return;
        }

        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.TreeMap<>();
        String prefixLower = sourcePrefix.toLowerCase(java.util.Locale.ROOT);
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null || entry.name == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null) continue;
            String lower = relative.toLowerCase(java.util.Locale.ROOT);
            if (!lower.startsWith(prefixLower)) continue;
            String suffix = lower.substring(prefixLower.length());
            if (!suffix.startsWith("q4base/")) continue;
            String packageName = suffix.substring("q4base/".length());
            // Only stage direct q4base media archives: pak001..pak022 are mandatory,
            // pak023..pak025/q4cmp/zpak files are optional; discovered localization zpak files are retained.
            // obsolete game000/game100/game200/game300 and gamex*.pk4 game-code archives.
            if (packageName.contains("/") || packageName.contains("\\")
                    || !packageName.endsWith(".pk4") || ".".equals(packageName) || "..".equals(packageName)
                    || Quake4RuntimeSpec.isIgnoredRetailGameCode(packageName)) {
                continue;
            }
            String key = packageName.toLowerCase(java.util.Locale.ROOT);
            if (found.containsKey(key)) {
                toast("The Quake 4 source contains duplicate case-insensitive PK4 names: " + packageName);
                return;
            }
            found.put(key, entry);
            if (found.size() > Quake4RuntimeSpec.MAX_RETAIL_PACKAGES) {
                toast("The Quake 4 q4base folder contains too many PK4 archives.");
                return;
            }
        }

        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        java.util.Set<String> stagedNames = new java.util.HashSet<>();
        for (String required : Quake4RuntimeSpec.REQUIRED_RETAIL_PACKAGES) {
            StorageRepository.FileEntry entry = found.get(required.toLowerCase(java.util.Locale.ROOT));
            if (entry == null) {
                toast("Quake 4 installation is incomplete. Missing q4base/" + required
                        + ". Import all 22 retail packages from the same 1.4.2 installation.");
                return;
            }
            stageEntries.add(new StorageRepository.FileEntry(entry.name,
                    "game-incoming/q4base/" + required, entry.uri, false));
            stagedNames.add(required.toLowerCase(java.util.Locale.ROOT));
        }
        for (java.util.Map.Entry<String, StorageRepository.FileEntry> item : found.entrySet()) {
            if (stagedNames.contains(item.getKey())) continue;
            StorageRepository.FileEntry entry = item.getValue();
            String fileName = entry.name;
            if (fileName == null || fileName.isEmpty() || fileName.contains("/")
                    || fileName.contains("\\") || ".".equals(fileName) || "..".equals(fileName)) {
                toast("The Quake 4 source contains an unsafe PK4 filename.");
                return;
            }
            stageEntries.add(new StorageRepository.FileEntry(entry.name,
                    "game-incoming/q4base/" + fileName, entry.uri, false));
        }

        toast(multiplayer ? "Preparing Quake 4 multiplayer data…" : "Preparing Quake 4 single-player data…");
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "quake4", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, "q4base/pak001.pk4");
                EngineLaunchRequest request = new EngineLaunchRequest("quake4", game.id, incoming,
                        primary, null, Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request, multiplayer);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=quake4 gameId=" + game.id
                        + " mode=" + (multiplayer ? "multiplayer" : "singleplayer")
                        + " profile=" + request.profileName + " stagedArchives=" + stageEntries.size());
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Quake 4 game-data staging or Android Activity hand-off failed", e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    OAginLogger.info("QUAKE4_ACTIVITY_HANDOFF", "mode="
                            + (multiplayer ? "multiplayer" : "singleplayer") + " nativeStartup=unconfirmed");
                    toast("Quake 4 launch request accepted; native gameplay has not yet been confirmed.");
                } else {
                    showLaunchFailureDialog("Quake 4", launchFailure);
                }
            });
        });
    }

    private void logYamagiLaunchBlocked(String gameId, String reason) {
        OAginLogger.warn("YAMAGI_LAUNCH_BLOCKED", "gameId=" + gameId + " reason=" + reason);
    }

    private void launchYamagiProfile(String gameId, String profileId) {
        OAginLogger.info("YAMAGI_LAUNCH_PREFLIGHT_START",
                "gameId=" + gameId + " profileId=" + (profileId == null ? "" : profileId));
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            logYamagiLaunchBlocked(gameId, "selected game/profile no longer exists or does not match");
            toast("The selected Quake II profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof YamagiRuntimeAdapter)) {
            logYamagiLaunchBlocked(gameId, "profile is not assigned to the Yamagi adapter");
            toast("This profile is not assigned to Yamagi Quake II.");
            return;
        }
        YamagiRuntimeStatus runtimeStatus = ((YamagiRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            logYamagiLaunchBlocked(gameId, "runtime not ready: " + runtimeStatus.summary());
            toast("Yamagi Quake II runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    logYamagiLaunchBlocked(gameId, "enabled external mod is not supported");
                    toast("External Yamagi mods are not supported by this runtime profile. Disable them before launch.");
                    return;
                }
            }
        }
        String selectedDirectory = com.oagin.app.engine.yamagi.YamagiRuntimeSpec.selectedDirectory(gameId);
        GameDetectionResult detection = detectionResults.get(game.id);
        if (selectedDirectory == null || detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            logYamagiLaunchBlocked(gameId, "no matching Quake II PAK signature is currently indexed");
            toast("No Quake II PAK signature was detected. Import the complete game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            logYamagiLaunchBlocked(gameId, "detected primary PAK has no readable document URI");
            toast("The detected Quake II PAK cannot be opened. Re-import the game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, selectedDirectory);
        if (sourcePrefix == null) {
            logYamagiLaunchBlocked(gameId, "primary PAK is not directly inside " + selectedDirectory
                    + "; sourcePath=" + sourcePath);
            toast("The detected PAK is not directly inside its expected Quake II game directory.");
            return;
        }

        java.util.Set<String> allowed = new java.util.LinkedHashSet<>();
        allowed.add("baseq2/pak0.pak");
        allowed.add("baseq2/pak1.pak");
        allowed.add("baseq2/pak2.pak");
        allowed.add(selectedDirectory + "/pak0.pak");
        java.util.Map<String, StorageRepository.FileEntry> found = new java.util.TreeMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.regionMatches(true, 0, sourcePrefix, 0, sourcePrefix.length())) continue;
            String suffix = relative.substring(sourcePrefix.length()).toLowerCase(java.util.Locale.ROOT);
            if (!allowed.contains(suffix)) continue;
            if (found.put(suffix, entry) != null) {
                logYamagiLaunchBlocked(gameId, "duplicate or case-colliding package: " + suffix);
                toast("Duplicate or case-colliding Quake II package detected: " + suffix);
                return;
            }
        }
        List<String> missingPackages = new ArrayList<>();
        for (String required : allowed) {
            if (!found.containsKey(required)) missingPackages.add(required);
        }
        if (!missingPackages.isEmpty()) {
            OAginLogger.warn("YAMAGI_REQUIRED_PACKAGES_MISSING",
                    "gameId=" + gameId
                            + " sourcePrefix=" + sourcePrefix
                            + " missing=" + String.join(",", missingPackages)
                            + " scannedFiles=" + scannedFiles.size()
                            + " detectedSignatures=" + detection.matchedFiles.size());
            toast("Quake II data is incomplete. Missing: " + String.join(", ", missingPackages)
                    + ". Import the complete baseq2 folder and scan again.");
            return;
        }

        OAginLogger.info("YAMAGI_SOURCE_PACKAGES_READY",
                "gameId=" + gameId + " sourcePrefix=" + sourcePrefix
                        + " packageCount=" + found.size() + " scannedFiles=" + scannedFiles.size());
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        for (String path : allowed) {
            StorageRepository.FileEntry entry = found.get(path);
            stageEntries.add(new StorageRepository.FileEntry(entry.name, "game-incoming/" + path, entry.uri, false));
        }
        OAginLogger.info("YAMAGI_LAUNCH_QUEUE_SUBMIT",
                "gameId=" + gameId + " profileId=" + profileId + " stagedFiles=" + stageEntries.size());
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            String phase = "create_profile_session";
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "yamagi", game.id, profileId);
                phase = "validate_or_rebuild_staged_cache";

                phase = "copy_game_packages";
                OAginLogger.info("YAMAGI_LAUNCH_STAGE_START",
                        "gameId=" + game.id + " stagedFiles=" + stageEntries.size()
                                + " session=" + session.getName());
                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                OAginLogger.info("YAMAGI_LAUNCH_STAGE_COMPLETE",
                        "gameId=" + game.id + " stagedFiles=" + stageEntries.size()
                                + " dataDirectory=" + new java.io.File(session, "game-incoming").getAbsolutePath());
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, selectedDirectory + "/pak0.pak");
                java.io.File basePak0 = new java.io.File(incoming, "baseq2/pak0.pak");
                EngineLaunchRequest request = new EngineLaunchRequest("yamagi", game.id, incoming, primary,
                        "quake2".equals(game.id) ? null : basePak0, Collections.emptyList(),
                        profile.optString("name", "Default"));
                phase = "yamagi_adapter_activity_start";
                OAginLogger.info("YAMAGI_LAUNCH_ADAPTER_CALL",
                        "gameId=" + request.gameId + " profile=" + request.profileName);
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName
                        + " stagedFiles=" + stageEntries.size());
            } catch (Exception e) {
                OAginLogger.error("YAMAGI_LAUNCH_FAILED",
                        "gameId=" + gameId + " profileId=" + profileId + " phase=" + phase, e);
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    OAginLogger.info("YAMAGI_LAUNCH_REQUEST_ACCEPTED",
                            "gameId=" + gameId + " profileId=" + profileId
                                    + " nativeStartup=unconfirmed");
                    Log.i("OAgin.Launch", "Yamagi Quake II Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("Yamagi Quake II launch request accepted by Android; native gameplay has not yet been confirmed.");
                } else {
                    showLaunchFailureDialog("Yamagi Quake II", launchFailure);
                }
            });
        });
    }

    private void logQ2ReproLaunchBlocked(String gameId, String reason) {
        OAginLogger.warn("Q2REPRO_LAUNCH_BLOCKED", "gameId=" + gameId + " reason=" + reason);
    }

    private void launchQ2ReproProfile(String gameId, String profileId) {
        OAginLogger.info("Q2REPRO_LAUNCH_PREFLIGHT_START",
                "gameId=" + gameId + " profileId=" + (profileId == null ? "" : profileId));
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !"quake2-enhanced".equals(game.id)
                || !game.id.equals(profile.optString("gameId"))) {
            logQ2ReproLaunchBlocked(gameId, "selected game/profile no longer exists or does not match");
            toast("The selected Quake II Enhanced profile is no longer available.");
            return;
        }
        EngineAdapter candidate = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(candidate instanceof Q2ReproRuntimeAdapter)) {
            logQ2ReproLaunchBlocked(gameId, "profile is not assigned to the Q2REPRO Enhanced adapter");
            toast("This profile is not assigned to the Q2REPRO Enhanced runtime.");
            return;
        }
        Q2ReproRuntimeAdapter adapter = (Q2ReproRuntimeAdapter) candidate;
        Q2ReproRuntimeStatus runtimeStatus = adapter.status();
        if (!runtimeStatus.ready) {
            logQ2ReproLaunchBlocked(gameId, "runtime not ready: " + runtimeStatus.summary());
            toast("Q2REPRO runtime is not ready: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    logQ2ReproLaunchBlocked(gameId, "external mod loading is not enabled");
                    toast("External Quake II Enhanced mods are disabled in this Android runtime.");
                    return;
                }
            }
        }

        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            logQ2ReproLaunchBlocked(gameId, "no Enhanced baseq2/pak0.pak signature is indexed");
            toast("No Quake II Enhanced baseq2/pak0.pak was detected. Import the original game data and scan again.");
            return;
        }
        StorageRepository.FileEntry matched = findMatchedGameFile(detection);
        if (matched == null || matched.uri == null) {
            logQ2ReproLaunchBlocked(gameId, "detected Enhanced pak0.pak has no readable document URI");
            toast("The detected Quake II Enhanced pak0.pak cannot be opened. Re-import the game folder.");
            return;
        }
        String sourcePath = normalizeGamePath(matched.relativePath, matched.name);
        String normalized = sourcePath == null ? "" : sourcePath.toLowerCase(java.util.Locale.ROOT);
        if (!normalized.equals("baseq2/pak0.pak") && !normalized.endsWith("/baseq2/pak0.pak")) {
            logQ2ReproLaunchBlocked(gameId, "selected source is not baseq2/pak0.pak: " + sourcePath);
            toast("Quake II Enhanced must be imported from its original baseq2/pak0.pak file.");
            return;
        }

        OAginLogger.info("Q2REPRO_SOURCE_PAK_READY", "source=" + sourcePath
                + " uriScheme=" + matched.uri.getScheme());
        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        stageEntries.add(new StorageRepository.FileEntry(
                matched.name, "game-incoming/baseq2/pak0.pak", matched.uri, false));
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            String phase = "create_profile_session";
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "q2repro", game.id, profileId);
                phase = "validate_or_rebuild_staged_cache";

                phase = "copy_enhanced_pak0";
                OAginLogger.info("Q2REPRO_LAUNCH_STAGE_START",
                        "gameId=" + game.id + " source=" + sourcePath + " session=" + session.getName());
                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File incoming = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(incoming, "baseq2/pak0.pak");
                if (!primary.isFile() || primary.length() <= 0L) {
                    throw new IOException("The staged Quake II Enhanced baseq2/pak0.pak file is missing.");
                }
                OAginLogger.info("Q2REPRO_LAUNCH_STAGE_COMPLETE",
                        "dataDirectory=" + incoming.getAbsolutePath() + " pak0Bytes=" + primary.length());
                EngineLaunchRequest request = new EngineLaunchRequest("q2repro", game.id, incoming,
                        primary, null, Collections.emptyList(), profile.optString("name", "Default"));
                phase = "q2repro_adapter_activity_start";
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=q2repro gameId=" + game.id
                        + " profile=" + request.profileName + " stagedFiles=1");
            } catch (Exception error) {
                OAginLogger.error("Q2REPRO_LAUNCH_FAILED",
                        "gameId=" + gameId + " profileId=" + profileId + " phase=" + phase, error);
                Log.e("OAgin.Launch", "Quake II Enhanced staging or Activity handoff failed", error);
                failure = safeError(error.getMessage());
                if (session != null) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming");
                    } catch (IOException cleanupError) {
                        failure += " (staging cleanup also failed)";
                    }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    OAginLogger.info("Q2REPRO_LAUNCH_REQUEST_ACCEPTED",
                            "gameId=" + gameId + " profileId=" + profileId + " nativeStartup=unconfirmed");
                    toast("Quake II Enhanced launch request accepted; native gameplay has not yet been confirmed.");
                } else {
                    showLaunchFailureDialog("Quake II Enhanced", launchFailure);
                }
            });
        });
    }

    private void launchXash3dProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId"))) {
            toast("The selected GoldSrc game profile is no longer available.");
            return;
        }
        EngineAdapter adapter = EngineRegistry.get(profile.optString("engineId", ""));
        if (!(adapter instanceof Xash3dRuntimeAdapter)) {
            toast("This profile is not assigned to Xash3D.");
            return;
        }
        Xash3dRuntimeStatus runtimeStatus = ((Xash3dRuntimeAdapter) adapter).status();
        if (!runtimeStatus.ready) {
            toast("Xash3D runtime is not installed or verified: " + runtimeStatus.summary());
            return;
        }
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod != null && mod.optBoolean("enabled", true)) {
                    toast("GoldSrc mods require a game/mod directory import. Archive-only profile mods are not supported yet.");
                    return;
                }
            }
        }

        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No GoldSrc game-data signature was detected. Import the complete game folder and scan again.");
            return;
        }
        StorageRepository.FileEntry gameSource = findMatchedGameFile(detection);
        if (gameSource == null || gameSource.uri == null) {
            toast("The detected GoldSrc package cannot be opened. Re-import the game folder.");
            return;
        }
        String gameDirectoryName = xashGameDirectoryName(game.id);
        String sourcePath = normalizeGamePath(gameSource.relativePath, gameSource.name);
        String sourcePrefix = prefixBeforeDirectory(sourcePath, gameDirectoryName);
        if (sourcePrefix == null) {
            toast("The detected package is not directly inside its expected GoldSrc game directory.");
            return;
        }

        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>();
        java.util.Set<String> seen = new java.util.HashSet<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || !relative.startsWith(sourcePrefix)) continue;
            String suffix = relative.substring(sourcePrefix.length());
            String[] parts = suffix.split("/", -1);
            if (parts.length < 2 || !("valve".equalsIgnoreCase(parts[0])
                    || "gearbox".equalsIgnoreCase(parts[0]) || "bshift".equalsIgnoreCase(parts[0]))) continue;
            boolean unsafe = false;
            for (String part : parts) if (part.isEmpty() || ".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) unsafe = true;
            if (unsafe) continue;
            String stagedPath = "game-incoming/" + suffix;
            if (seen.add(stagedPath)) stageEntries.add(new StorageRepository.FileEntry(entry.name, stagedPath, entry.uri, false));
        }
        String requiredPackage = "game-incoming/" + gameDirectoryName + "/pak0.pak";
        if (!seen.contains(requiredPackage)) {
            toast("The primary GoldSrc PAK could not be included in the private staging set.");
            return;
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, "xash3d", game.id, profileId);

                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File gameRoot = new java.io.File(session, "game-incoming");
                java.io.File primary = new java.io.File(gameRoot, gameDirectoryName + "/pak0.pak");
                EngineLaunchRequest request = new EngineLaunchRequest("xash3d", game.id, gameRoot,
                        primary, Collections.emptyList(), profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF", "engineId=" + request.engineId
                        + " gameId=" + request.gameId + " profile=" + request.profileName);
            } catch (Exception e) {
                Log.e("OAgin.Launch", "Game-data staging or Android Activity hand-off failed for " + gameId, e);
                failure = safeError(e.getMessage());
                if (session != null) {
                    try { com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game-incoming"); }
                    catch (IOException cleanupError) { failure += " (staging cleanup also failed)"; }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    Log.i("OAgin.Launch", "Xash3D Android Activity request returned without a Java-side error; native startup is unconfirmed.");
                    toast("Xash3D launch request accepted by Android; native gameplay has not yet been confirmed.");
                }
                else showLaunchFailureDialog("Xash3D", launchFailure);
            });
        });
    }

    private static String normalizeGamePath(String relativePath, String fallbackName) {
        String value = relativePath == null || relativePath.trim().isEmpty() ? fallbackName : relativePath;
        if (value == null) return null;
        return value.replace('\\', '/').replaceAll("^/+", "");
    }

    private static String prefixBeforeDirectory(String path, String targetDirectory) {
        if (path == null || targetDirectory == null) return null;
        String[] parts = path.split("/", -1);
        // The detected PAK must be directly inside the expected game folder. Use the
        // nearest/leaf folder, not an earlier parent that happens to share its name.
        if (parts.length < 2 || !parts[parts.length - 2].equalsIgnoreCase(targetDirectory)) return null;
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part) || part.indexOf(':') >= 0) return null;
        }
        StringBuilder prefix = new StringBuilder();
        for (int i = 0; i < parts.length - 2; i++) prefix.append(parts[i]).append('/');
        return prefix.toString();
    }

    private static String remapFteqwGamePath(String suffix, List<String> allowedDirectories,
                                               List<String> allowedRootFiles) {
        if (suffix == null || suffix.isEmpty()) return null;
        if (allowedRootFiles != null) {
            for (String allowed : allowedRootFiles) {
                if (allowed != null && allowed.equalsIgnoreCase(suffix)) return allowed;
            }
        }
        String[] parts = suffix.split("/", -1);
        if (parts.length < 2) return null;
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)
                    || part.indexOf('\\') >= 0 || part.indexOf(':') >= 0) return null;
        }
        for (String allowed : allowedDirectories) {
            if (parts[0].equalsIgnoreCase(allowed)) {
                StringBuilder result = new StringBuilder(allowed);
                for (int j = 1; j < parts.length; j++) result.append('/').append(parts[j]);
                return result.toString();
            }
        }
        return null;
    }

    private StorageRepository.FileEntry findMatchedGameFile(GameDetectionResult detection) {
        for (String matched : detection.matchedFiles) {
            for (StorageRepository.FileEntry entry : scannedFiles) {
                if (entry == null || entry.directory) continue;
                String candidate = entry.relativePath == null || entry.relativePath.isEmpty() ? entry.name : entry.relativePath;
                if (candidate != null && candidate.equalsIgnoreCase(matched)) return entry;
            }
        }
        return null;
    }

    private void renderCores() {
        addTitle("Engine Cores", "Download and update each ARM64 engine independently, without rebuilding the OAgin application.");
        content.addView(text("Core Host ABI v1: compatible new engines automatically register after install. They do not need a new APK, Java adapter or Gradle module.", 11, MUTED, false));
        LinearLayout connection = card();
        connection.addView(text("PUBLIC CORE SOURCE", 11, ORANGE, true));
        connection.addView(text(GitHubCoreRepository.DEFAULT_REPOSITORY, 14, TEXT, true));
        connection.addView(text("Public GitHub Releases · no GitHub account, token or API key required.", 11, GREEN, false));

        Button check = button(coreCatalogLoading ? "CHECKING CORE RELEASES…" : "CHECK FOR CORE UPDATES", true);
        check.setEnabled(!coreCatalogLoading);
        check.setOnClickListener(v -> checkForCoreUpdates());
        LinearLayout.LayoutParams checkLp = new LinearLayout.LayoutParams(-1, dp(44));
        checkLp.topMargin = dp(10);
        connection.addView(check, checkLp);

        LinearLayout.LayoutParams connectionLp = new LinearLayout.LayoutParams(-1, -2);
        connectionLp.topMargin = dp(8);
        content.addView(connection, connectionLp);

        LinearLayout status = card();
        status.addView(text(coreStoreMessage, 12,
                coreCatalogLoading ? ORANGE : (coreCatalogChecked ? GREEN : MUTED), false));
        status.addView(text("A Core archive is downloaded to OAgin's private app storage, SHA-256 checked, safely extracted and activated atomically. Updating a Core keeps the previous version until the replacement passes verification.",
                11, MUTED, false));
        LinearLayout.LayoutParams statusLp = new LinearLayout.LayoutParams(-1, -2);
        statusLp.topMargin = dp(8);
        content.addView(status, statusLp);

        addSectionLabel("AVAILABLE ARM64 CORES");
        if (coreReleases.isEmpty()) {
            content.addView(text(coreCatalogChecked
                    ? "No independently published Core releases were found in this repository."
                    : "Check the Core repository to discover motor packages. The native engine archives are published independently from the main APK.",
                    12, MUTED, false));
        }
        for (CoreRelease release : coreReleases) {
            EngineCoreInstaller.InstalledCore installed = EngineCoreInstaller.readInstalled(this, release.engineId);
            boolean current = installed != null && installed.buildNumber >= release.buildNumber;
            boolean loaded = EngineCoreLoader.isLoaded(release.engineId)
                    || EngineCoreInstaller.hasAuxiliaryEngineProcess(this);
            boolean hostRegistered = CorePluginRegistry.isRegistered(release.engineId);
            LinearLayout item = card();
            LinearLayout top = new LinearLayout(this);
            top.setOrientation(LinearLayout.HORIZONTAL);
            top.setGravity(Gravity.CENTER_VERTICAL);
            LinearLayout heading = new LinearLayout(this);
            heading.setOrientation(LinearLayout.VERTICAL);
            heading.addView(text(release.displayName(), 16, TEXT, true));
            heading.addView(text("Build #" + release.buildNumber + "  ·  "
                    + String.format(java.util.Locale.ROOT, "%.1f MB", release.archiveSizeBytes / 1048576.0),
                    11, MUTED, false));
            top.addView(heading, new LinearLayout.LayoutParams(0, -2, 1));
            top.addView(text(current
                            ? (hostRegistered ? "INSTALLED · HOST API v1" : "INSTALLED")
                            : (installed == null ? "AVAILABLE" : "UPDATE"),
                    10, current ? GREEN : ORANGE, true));
            item.addView(top);

            if (installed != null) {
                item.addView(text("Installed build #" + installed.buildNumber
                        + (loaded ? " · loaded in this process" : "")
                        + (current ? "" : " · update available"), 11, MUTED, false));
            }
            String installMessage = coreInstallMessages.get(release.engineId);
            if (installMessage != null && !installMessage.isEmpty()) {
                TextView progress = text(installMessage, 10, ORANGE, false);
                LinearLayout.LayoutParams progressLp = new LinearLayout.LayoutParams(-1, -2);
                progressLp.topMargin = dp(5);
                item.addView(progress, progressLp);
            }
            Button install = button(current ? "CORE UP TO DATE" : (installed == null ? "DOWNLOAD CORE" : "UPDATE CORE"), !current);
            install.setEnabled(!current && (installMessage == null || !installMessage.startsWith("Installing")));
            install.setOnClickListener(v -> installCoreRelease(release));
            LinearLayout.LayoutParams installLp = new LinearLayout.LayoutParams(-1, dp(42));
            installLp.topMargin = dp(9);
            item.addView(install, installLp);

            if (installed != null) {
                Button remove = button(loaded ? "RESTART TO REMOVE CORE" : "REMOVE CORE", false);
                remove.setEnabled(!loaded && (installMessage == null
                        || (!installMessage.startsWith("Installing") && !installMessage.startsWith("Removing"))));
                remove.setOnClickListener(v -> confirmCoreRemoval(release));
                LinearLayout.LayoutParams removeLp = new LinearLayout.LayoutParams(-1, dp(40));
                removeLp.topMargin = dp(6);
                item.addView(remove, removeLp);
                if (loaded) {
                    item.addView(text("This Core is loaded by the running process. Restart OAgin before removing it.",
                            10, MUTED, false));
                }
            }

            item.addView(text(hostRegistered
                            ? "Registered automatically through OAgin Core Host ABI v1. New engine updates can be delivered as Core-only Releases."
                            : "After download, a Core declaring oaginCorePlugin Host ABI v1 registers its engine and games automatically. Legacy Core packages without that descriptor still require their existing APK adapter.",
                    10, MUTED, false));
            LinearLayout.LayoutParams itemLp = new LinearLayout.LayoutParams(-1, -2);
            itemLp.topMargin = dp(8);
            content.addView(item, itemLp);
        }
        if (!coreCatalogChecked && !coreCatalogLoading && root != null) {
            root.post(() -> {
                if ("cores".equals(currentTab) && !coreCatalogChecked && !coreCatalogLoading) checkForCoreUpdates();
            });
        }
    }

    private void confirmCoreRemoval(CoreRelease release) {
        if (release == null) return;
        if (EngineCoreLoader.isLoaded(release.engineId)
                || EngineCoreInstaller.hasAuxiliaryEngineProcess(this)) {
            new AlertDialog.Builder(this)
                    .setTitle("Restart required")
                    .setMessage("An OAgin engine process is still running or has loaded native Core files. Close the game completely and retry after its process exits. No files have been changed.")
                    .setPositiveButton("OK", null)
                    .show();
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("Remove " + release.displayName() + " Core?")
                .setMessage("This removes only the downloaded engine Core package from OAgin's private storage. Your imported game files, profiles, configuration and saved games will be kept.")
                .setNegativeButton("CANCEL", null)
                .setPositiveButton("REMOVE CORE", (dialog, which) -> removeCoreRelease(release))
                .show();
    }

    private void removeCoreRelease(CoreRelease release) {
        if (release == null || EngineCoreLoader.isLoaded(release.engineId)
                || EngineCoreInstaller.hasAuxiliaryEngineProcess(this)) return;
        coreInstallMessages.put(release.engineId, "Removing Core package…");
        renderTab();
        coreExecutor.execute(() -> {
            try {
                boolean removed = EngineCoreInstaller.remove(getApplicationContext(), release.engineId);
                if (!removed) throw new IOException("No verified installed Core was found to remove.");
                runOnUiThread(() -> {
                    OAginLogger.info("ENGINE_CORE_REMOVED", "engineId=" + release.engineId);
                    CorePluginRegistry.refresh(getApplicationContext());
                    invalidateRuntimeStatusAfterCoreInstall(release.engineId);
                    loadCachedLibraryOrScan(true, false);
                    coreInstallMessages.put(release.engineId,
                            "Core removed. Game data, profiles and saves were preserved.");
                    coreStoreMessage = release.displayName()
                            + " Core was removed. Your game data and saved games remain available.";
                    renderTab();
                    toast(release.displayName() + " Core removed.");
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    OAginLogger.warn("ENGINE_CORE_REMOVE_FAILED",
                            "engineId=" + release.engineId + " message=" + safeError(failure.getMessage()));
                    coreInstallMessages.put(release.engineId,
                            "Core removal failed: " + safeError(failure.getMessage()));
                    coreStoreMessage = "Core removal failed. The installed package was not intentionally changed.";
                    renderTab();
                    toast("Core removal failed: " + safeError(failure.getMessage()));
                });
            }
        });
    }

    private void checkForCoreUpdates() {
        final String repository = GitHubCoreRepository.DEFAULT_REPOSITORY;
        coreCatalogLoading = true;
        coreStoreMessage = "Checking public GitHub Releases for separately published ARM64 Core packages…";
        renderTab();
        coreExecutor.execute(() -> {
            try {
                List<CoreRelease> releases = GitHubCoreRepository.fetchLatestCores(repository);
                runOnUiThread(() -> {
                    coreCatalogLoading = false;
                    coreCatalogChecked = true;
                    coreReleases = new ArrayList<>(releases);
                    coreStoreMessage = "Found " + releases.size() + " separately published ARM64 Core(s) in " + repository + ".";
                    renderTab();
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    coreCatalogLoading = false;
                    coreCatalogChecked = true;
                    coreStoreMessage = "Could not read the public Core repository: " + safeError(failure.getMessage());
                    renderTab();
                });
            }
        });
    }

    private String currentCoreDirectoryAccessFingerprint() {
        if (OAginPublicStorage.hasAccess(this)) {
            return "shared:" + OAginPublicStorage.rootDirectory(this).getAbsolutePath();
        }
        Uri tree = storage == null ? null : storage.getTree();
        if (tree == null) return "";
        try {
            for (android.content.UriPermission permission : getContentResolver().getPersistedUriPermissions()) {
                if (tree.equals(permission.getUri()) && permission.isWritePermission()) {
                    return "saf:" + tree;
                }
            }
        } catch (RuntimeException ignored) {
            // A provider that cannot expose persisted grants is not assumed writable.
        }
        return "";
    }

    private void provisionInstalledCoreGameDirectories() {
        String accessFingerprint = currentCoreDirectoryAccessFingerprint();
        if (accessFingerprint.isEmpty()) {
            lastCoreDirectoryAccessFingerprint = "";
            return;
        }
        if (accessFingerprint.equals(lastCoreDirectoryAccessFingerprint)
                || !coreDirectoryProvisioningInProgress.compareAndSet(false, true)) return;
        coreExecutor.execute(() -> {
            boolean rescanLibrary = false;
            boolean allReady = true;
            try {
                for (EngineCoreInstaller.InstalledCore core
                        : EngineCoreInstaller.listInstalledCores(getApplicationContext())) {
                    CoreGameDirectoryProvisioner.Result result =
                            CoreGameDirectoryProvisioner.provision(getApplicationContext(), core);
                    if (!result.ready) allReady = false;
                    if (result.ready && result.createdDirectoryCount > 0) rescanLibrary = true;
                }
                if (allReady) lastCoreDirectoryAccessFingerprint = accessFingerprint;
            } finally {
                coreDirectoryProvisioningInProgress.set(false);
            }
            if (rescanLibrary) {
                runOnUiThread(() -> {
                    if (!isFinishing()) loadCachedLibraryOrScan(true, false);
                });
            }
        });
    }

    private void installCoreRelease(CoreRelease release) {
        if (release == null) return;
        String repository = GitHubCoreRepository.DEFAULT_REPOSITORY;
        coreInstallMessages.put(release.engineId, "Installing: preparing download…");
        renderTab();
        coreExecutor.execute(() -> {
            try {
                EngineCoreInstaller.InstalledCore installed = EngineCoreInstaller.install(this,
                        repository, release, (stage, done, total) -> {
                            String message = stage;
                            if (total > 0) message += " · " + Math.min(100, (int) ((done * 100L) / total)) + "%";
                            coreInstallMessages.put(release.engineId, "Installing · " + message);
                            long now = android.os.SystemClock.elapsedRealtime();
                            if (now - lastCoreProgressUiUpdate > 350L) {
                                lastCoreProgressUiUpdate = now;
                                runOnUiThread(() -> { if ("cores".equals(currentTab)) renderTab(); });
                            }
                        });
                runOnUiThread(() -> {
                    OAginLogger.info("ENGINE_CORE_INSTALL_COMPLETE",
                            "engineId=" + release.engineId + " buildNumber=" + installed.buildNumber
                                    + " archiveSha256=" + installed.archiveSha256);
                    CorePluginRegistry.refresh(getApplicationContext());
                    invalidateRuntimeStatusAfterCoreInstall(release.engineId);
                    loadCachedLibraryOrScan(true, false);
                    boolean pluginReady = CorePluginRegistry.isRegistered(release.engineId);
                    boolean catalogued = CorePluginRegistry.isCatalogued(release.engineId)
                            || GameCatalog.hasEngine(release.engineId);
                    CoreGameDirectoryProvisioner.Result folderResult = installed.gameDirectoryProvisioning;
                    String folderSuffix = folderResult == null ? "" : folderResult.summarySuffix();
                    if (folderResult == null || !folderResult.ready) {
                        lastCoreDirectoryAccessFingerprint = "";
                        provisionInstalledCoreGameDirectories();
                    }
                    coreInstallMessages.put(release.engineId, "Installed and SHA-256 verified · build #" + installed.buildNumber
                            + (pluginReady ? " · Core Host ABI v1 registered."
                            : (catalogued ? " · game catalogue entry registered; launch support is checked separately."
                            : " · Core installed; catalogue metadata needs attention."))
                            + folderSuffix);
                    coreStoreMessage = release.displayName() + " Core installed successfully."
                            + (pluginReady
                            ? " Engine and game entries are registered through Core Host ABI v1."
                            : (catalogued
                            ? " The game is visible in the library. This OAgin version still needs a compatible engine adapter to launch a legacy Core."
                            : " OAgin created the generic game entry; verify the Core manifest if the title is not visible."))
                            + (folderResult == null ? "" : " " + folderResult.userMessage());
                    renderTab();
                    toast(release.displayName() + " Core installed.");
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    OAginLogger.warn("ENGINE_CORE_INSTALL_FAILED",
                            "engineId=" + release.engineId + " message=" + safeError(failure.getMessage()));
                    coreInstallMessages.put(release.engineId, "Install failed: " + safeError(failure.getMessage()));
                    coreStoreMessage = "Core installation failed; the previous installed version remains active.";
                    renderTab();
                    toast("Core installation failed: " + safeError(failure.getMessage()));
                });
            }
        });
    }

    private void renderSettings() {
        addTitle("Settings", "OAgin runtime, storage and compatibility information.");
        renderAppUpdateSettingsCard();

        LinearLayout publicStorageCard = card();
        publicStorageCard.addView(text("SHARED OAGIN STORAGE", 11, ORANGE, true));
        boolean publicStorageGranted = OAginPublicStorage.hasAccess(this);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            publicStorageCard.addView(text(publicStorageGranted
                    ? "ACCESS GRANTED · OAgin/Games is scanned automatically."
                    : "ACCESS NOT GRANTED · Android all-files access is required for automatic shared folders.",
                    12, publicStorageGranted ? GREEN : ORANGE, true));
            publicStorageCard.addView(text("Game folder: "
                    + OAginPublicStorage.rootDirectory(this).getAbsolutePath() + "/Games", 11, MUTED, false));
            publicStorageCard.addView(text("Diagnostic log: "
                    + OAginPublicStorage.rootDirectory(this).getAbsolutePath()
                    + "/Logs/oagin.log", 11, MUTED, false));
        } else {
            publicStorageCard.addView(text("Android 10 uses the existing SAF game-folder picker. Automatic shared-root creation is unavailable on this Android version.",
                    12, MUTED, false));
        }
        Button publicStorageAction = button(Build.VERSION.SDK_INT < Build.VERSION_CODES.R
                ? "SELECT GAME FOLDER" : (publicStorageGranted ? "CHECK / CREATE FOLDERS" : "GRANT ALL-FILES ACCESS"), true);
        publicStorageAction.setOnClickListener(v -> {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
                chooseGameFolder();
                return;
            }
            if (!OAginPublicStorage.hasAccess(this)) {
                openSharedStorageSettings();
                return;
            }
            try {
                java.io.File sharedRoot = OAginPublicStorage.ensureCreated(this);
                OAginLogger.onSharedStorageReady(this);
                OAginLogger.info("SHARED_STORAGE_REPAIRED", "path=" + sharedRoot.getAbsolutePath());
                sharedStorageReady = true;
                refreshLibrary(true);
                renderTab();
            } catch (IOException failure) {
                OAginLogger.error("SHARED_STORAGE_SETUP_FAILED", failure.getMessage(), failure);
                toast("Could not create OAgin folders: " + safeError(failure.getMessage()));
            }
        });
        LinearLayout.LayoutParams publicActionLp = new LinearLayout.LayoutParams(-1, dp(44));
        publicActionLp.topMargin = dp(10);
        publicStorageCard.addView(publicStorageAction, publicActionLp);
        LinearLayout.LayoutParams publicStorageLp = new LinearLayout.LayoutParams(-1, -2);
        publicStorageLp.topMargin = dp(8);
        content.addView(publicStorageCard, publicStorageLp);

        LinearLayout about = card();
        about.addView(text("PLATFORM REQUIREMENTS", 11, ORANGE, true));
        about.addView(text("Minimum Android version: Android 10 (API 29)\nNative architecture target: ARM64 (arm64-v8a)\nCompile SDK: Android 16 / API 36\nApp version: " + BuildConfig.VERSION_NAME, 13, TEXT, false));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2); lp.topMargin = dp(8); content.addView(about, lp);

        LinearLayout storageCard = card();
        storageCard.addView(text("GAME DATA STORAGE", 11, ORANGE, true));
        Uri tree = storage.getTree();
        storageCard.addView(text(tree == null ? "No folder selected" : tree.toString(), 11, MUTED, false));
        Button change = button("SELECT / CHANGE GAME FOLDER", true);
        change.setOnClickListener(v -> chooseGameFolder());
        LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(-1, dp(44)); clp.topMargin = dp(10); storageCard.addView(change, clp);
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(-1, -2); slp.topMargin = dp(10); content.addView(storageCard, slp);

        LinearLayout runtime = card();
        runtime.addView(text("ENGINE INTEGRATION STATUS", 11, ORANGE, true));
        runtime.addView(text("GZDoom, FTEQW, Xash3D, OpenJK, Chocolate Doom, uHexen2, Serious Sam, QuakeSpasm, ioquake3, dhewm3 and Yamagi Quake II have engine-specific Android adapters. dhewm3 uses a unique SDL2 SONAME/JNI namespace, static GL4ES over GLES2 and static OpenAL Soft; networking is compiled out, so the profile is offline single-player only. Its ARM64 libraries remain blocked until the pinned NDK build passes ELF and dependency verification.", 12, TEXT, false));
        EngineAdapter ioquake3 = EngineRegistry.get("ioquake3");
        if (ioquake3 instanceof Ioquake3RuntimeAdapter) {
            Ioquake3RuntimeStatus ioqStatus = ((Ioquake3RuntimeAdapter) ioquake3).status();
            runtime.addView(text("ioquake3 / Quake III Arena / Team Arena / OpenArena · " + (ioqStatus.ready ? "READY" : "SOURCE INTEGRATED / ANDROID ARM64 BUILD PENDING"),
                    13, ioqStatus.ready ? GREEN : ORANGE, true));
            for (String blocker : ioqStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : ioqStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter dhewm3 = EngineRegistry.get("dhewm3");
        if (dhewm3 instanceof Dhewm3RuntimeAdapter) {
            Dhewm3RuntimeStatus doom3Status = ((Dhewm3RuntimeAdapter) dhewm3).status();
            runtime.addView(text("dhewm3 / DOOM 3 / Resurrection of Evil · " + (doom3Status.ready ? "READY" : "SOURCE INTEGRATED / OFFLINE ARM64 BUILD PENDING"),
                    13, doom3Status.ready ? GREEN : ORANGE, true));
            for (String blocker : doom3Status.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : doom3Status.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter quakespasm = EngineRegistry.get("quakespasm");
        if (quakespasm instanceof QuakeSpasmRuntimeAdapter) {
            QuakeSpasmRuntimeStatus quakeStatus = ((QuakeSpasmRuntimeAdapter) quakespasm).status();
            runtime.addView(text("QuakeSpasm · " + (quakeStatus.ready ? "READY" : "SOURCE INTEGRATED / GL4ES AND ARM64 BUILD PENDING"),
                    13, quakeStatus.ready ? GREEN : ORANGE, true));
            for (String blocker : quakeStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : quakeStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter gzdoom = EngineRegistry.get("gzdoom");
        if (gzdoom instanceof GzdoomRuntimeAdapter) {
            GzdoomRuntimeStatus gzStatus = ((GzdoomRuntimeAdapter) gzdoom).status();
            runtime.addView(text("GZDoom · " + (gzStatus.ready ? "READY" : "NOT INSTALLED"), 13, gzStatus.ready ? GREEN : RED, true));
            for (String blocker : gzStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : gzStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter xash = EngineRegistry.get("xash3d");
        if (xash instanceof Xash3dRuntimeAdapter) {
            Xash3dRuntimeStatus xashStatus = ((Xash3dRuntimeAdapter) xash).status();
            runtime.addView(text("Xash3D FWGS · " + (xashStatus.ready ? "READY" : "PREPARED / BLOCKED"), 13, xashStatus.ready ? GREEN : ORANGE, true));
            for (String blocker : xashStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : xashStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter fteqw = EngineRegistry.get("fteqw");
        if (fteqw instanceof FteqwRuntimeAdapter) {
            FteqwRuntimeStatus fteStatus = ((FteqwRuntimeAdapter) fteqw).status();
            runtime.addView(text("FTEQW · " + (fteStatus.ready ? "READY" : "NOT INSTALLED / NOT VERIFIED"), 13, fteStatus.ready ? GREEN : RED, true));
            for (String blocker : fteStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : fteStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter chocolate = EngineRegistry.get("chocolate-doom");
        if (chocolate instanceof ChocolateDoomRuntimeAdapter) {
            ChocolateDoomRuntimeStatus chocolateStatus = ((ChocolateDoomRuntimeAdapter) chocolate).status();
            runtime.addView(text("Chocolate Doom · " + (chocolateStatus.ready ? "READY" : "SOURCE INTEGRATED / ARM64 BUILD PENDING"),
                    13, chocolateStatus.ready ? GREEN : ORANGE, true));
            for (String blocker : chocolateStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : chocolateStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter uhexen2 = EngineRegistry.get("uhexen2");
        if (uhexen2 instanceof UHexen2RuntimeAdapter) {
            UHexen2RuntimeStatus uhexStatus = ((UHexen2RuntimeAdapter) uhexen2).status();
            runtime.addView(text("uHexen2 / Hammer of Thyrion · " + (uhexStatus.ready ? "READY" : "SOURCE INTEGRATED / SDL2 AND ARM64 BUILD PENDING"),
                    13, uhexStatus.ready ? GREEN : ORANGE, true));
            for (String blocker : uhexStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : uhexStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter seriousSam = EngineRegistry.get("serioussam");
        if (seriousSam instanceof SeriousSamRuntimeAdapter) {
            SeriousSamRuntimeStatus seriousStatus = ((SeriousSamRuntimeAdapter) seriousSam).status();
            runtime.addView(text("Serious Sam Classic: The Second Encounter · " + (seriousStatus.ready ? "READY" : "SOURCE INTEGRATED / LP64 AND ARM64 BUILD PENDING"),
                    13, seriousStatus.ready ? GREEN : ORANGE, true));
            for (String blocker : seriousStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : seriousStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        EngineAdapter openjk = EngineRegistry.get("openjk");
        if (openjk instanceof OpenJkRuntimeAdapter) {
            OpenJkRuntimeStatus openjkStatus = ((OpenJkRuntimeAdapter) openjk).status();
            String openjkLabel = !openjkStatus.ready ? "SOURCE INTEGRATED / NATIVE PORT PENDING"
                    : openjkStatus.androidSdlHostVerified ? "READY · DEVICE TESTED" : "NATIVE BUILD VERIFIED / DEVICE TEST PENDING";
            runtime.addView(text("OpenJK · " + openjkLabel, 13,
                    openjkStatus.ready && openjkStatus.androidSdlHostVerified ? GREEN : ORANGE, true));
            for (String blocker : openjkStatus.blockers) runtime.addView(text("• " + blocker, 10, RED, false));
            for (String warning : openjkStatus.warnings) runtime.addView(text("• " + warning, 10, ORANGE, false));
        }
        runtime.addView(text("Other engine families remain catalogued but are not runtime-enabled in this release.", 11, MUTED, false));
        for (EngineAdapter adapter : EngineRegistry.all().values()) {
            if (!(adapter instanceof EngineDescriptor)) continue;
            EngineDescriptor descriptor = (EngineDescriptor) adapter;
            LinearLayout engineRow = new LinearLayout(this);
            engineRow.setOrientation(LinearLayout.VERTICAL);
            engineRow.setPadding(0, dp(8), 0, dp(3));
            engineRow.addView(text(descriptor.displayName(), 12, TEXT, true));
            engineRow.addView(text(descriptor.license() + "  ·  Android API " + descriptor.minimumAndroidApi() + "+  ·  Runtime pending", 10, MUTED, false));
            runtime.addView(engineRow);
        }
        LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(-1, -2); rlp.topMargin = dp(10); content.addView(runtime, rlp);

        LinearLayout legal = card();
        legal.addView(text("CONTENT & LICENSING", 11, ORANGE, true));
        legal.addView(text("OAgin does not include commercial game data. Import only game files you are entitled to use. Each engine and mod may have separate source-code, redistribution and asset licensing terms.", 12, MUTED, false));
        LinearLayout.LayoutParams llp = new LinearLayout.LayoutParams(-1, -2); llp.topMargin = dp(10); content.addView(legal, llp);
    }

    private void addTitle(String title, String subtitle) {
        String terminalTitle = title == null ? "" : title.trim().replaceAll("\\s+", "_").toUpperCase(Locale.ROOT);
        TextView heading = text(terminalTitle, 21, ORANGE, true);
        heading.setLetterSpacing(0.045f);
        content.addView(heading);
        TextView sub = text(subtitle, 11, MUTED, false);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(5);
        lp.bottomMargin = dp(12);
        content.addView(sub, lp);
    }

    private void addSectionLabel(String label) {
        String terminalLabel = label == null ? "" : label.trim().replaceAll("\\s+", "_").toUpperCase(Locale.ROOT);
        TextView t = text(terminalLabel, 10, ORANGE, true);
        t.setLetterSpacing(0.10f);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(18);
        lp.bottomMargin = dp(7);
        content.addView(t, lp);
    }

    private LinearLayout card() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(15), dp(13), dp(15), dp(13));
        box.setBackground(angularBackground(PANEL, PANEL_EDGE, 1.0f, 13.0f));
        return box;
    }

    private TextView text(String value, float size, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setTypeface(Typeface.MONOSPACE, bold ? Typeface.BOLD : Typeface.NORMAL);
        return t;
    }

    private Button button(String label, boolean primary) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(10);
        b.setAllCaps(true);
        b.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        b.setLetterSpacing(0.045f);
        b.setTextColor(primary ? BG : CYAN);
        b.setBackground(angularBackground(primary ? ORANGE : PANEL_ALT,
                primary ? ORANGE_EDGE : PANEL_EDGE, primary ? 1.0f : 1.0f, 11.0f));
        b.setElevation(0f);
        return b;
    }

    private Button tinyButton(String label) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(14);
        b.setMinWidth(dp(35));
        b.setMinimumWidth(dp(35));
        b.setPadding(0, 0, 0, 0);
        b.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        b.setTextColor(CYAN);
        b.setBackground(angularBackground(PANEL_ALT, PANEL_EDGE, 1.0f, 8.0f));
        b.setElevation(0f);
        return b;
    }

    private Drawable angularBackground(int fillColor, int strokeColor,
                                       float strokeWidthDp, float cutCornerDp) {
        float strokeWidth = dp(strokeWidthDp);
        float cutCorner = dp(cutCornerDp);
        Drawable contentDrawable = new AngularSurfaceDrawable(
                fillColor, strokeColor, strokeWidth, cutCorner);
        Drawable maskDrawable = new AngularSurfaceDrawable(
                Color.WHITE, Color.TRANSPARENT, 0f, cutCorner);
        return new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF),
                contentDrawable, maskDrawable);
    }

    /** Flat eight-point panel/button surface matching the OASYS terminal visual language. */
    private static final class AngularSurfaceDrawable extends Drawable {
        private final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        private final int fillColor;
        private final int strokeColor;
        private final float strokeWidth;
        private final float cornerCut;

        AngularSurfaceDrawable(int fillColor, int strokeColor,
                               float strokeWidth, float cornerCut) {
            this.fillColor = fillColor;
            this.strokeColor = strokeColor;
            this.strokeWidth = Math.max(0f, strokeWidth);
            this.cornerCut = Math.max(0f, cornerCut);
            fillPaint.setColor(fillColor);
            fillPaint.setStyle(Paint.Style.FILL);
            strokePaint.setColor(strokeColor);
            strokePaint.setStyle(Paint.Style.STROKE);
            strokePaint.setStrokeWidth(this.strokeWidth);
            strokePaint.setStrokeJoin(Paint.Join.MITER);
            updatePath(getBounds());
        }

        @Override protected void onBoundsChange(Rect bounds) {
            updatePath(bounds);
        }

        private void updatePath(Rect bounds) {
            path.reset();
            float inset = strokeWidth > 0f ? strokeWidth / 2f : 0f;
            float left = bounds.left + inset;
            float top = bounds.top + inset;
            float right = bounds.right - inset;
            float bottom = bounds.bottom - inset;
            float cut = Math.min(cornerCut,
                    Math.max(0f, Math.min(right - left, bottom - top) * 0.22f));
            path.moveTo(left + cut, top);
            path.lineTo(right - cut, top);
            path.lineTo(right, top + cut);
            path.lineTo(right, bottom - cut);
            path.lineTo(right - cut, bottom);
            path.lineTo(left + cut, bottom);
            path.lineTo(left, bottom - cut);
            path.lineTo(left, top + cut);
            path.close();
        }

        @Override public void draw(Canvas canvas) {
            if (Color.alpha(fillColor) > 0) canvas.drawPath(path, fillPaint);
            if (strokeWidth > 0f && Color.alpha(strokeColor) > 0) {
                canvas.drawPath(path, strokePaint);
            }
        }

        @Override public void setAlpha(int alpha) {
            fillPaint.setAlpha(Color.alpha(fillColor) * alpha / 255);
            strokePaint.setAlpha(Color.alpha(strokeColor) * alpha / 255);
            invalidateSelf();
        }

        @Override public void setColorFilter(ColorFilter colorFilter) {
            fillPaint.setColorFilter(colorFilter);
            strokePaint.setColorFilter(colorFilter);
            invalidateSelf();
        }

        @Override public int getOpacity() {
            // The chamfered corners intentionally leave transparent pixels outside the polygon.
            return PixelFormat.TRANSLUCENT;
        }
    }

    private GradientDrawable round(int color, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radius));
        return d;
    }

    private int dp(float v) {
        return (int) (v * getResources().getDisplayMetrics().density + 0.5f);
    }

    private void chooseGameFolder() {
        OAginLogger.info("SAF_GAME_FOLDER_PICKER_OPENED", "request=ACTION_OPEN_DOCUMENT_TREE");
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, REQ_GAME_TREE);
    }
    private void chooseDataFiles() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE); intent.setType("*/*"); intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, REQ_DATA_FILES);
    }
    private void chooseModFiles(String profileId) {
        pendingProfileId = profileId;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE); intent.setType("*/*"); intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, REQ_MOD_FILES);
    }

    private void chooseModRelink(String profileId, String modId) {
        pendingRelinkProfileId = profileId;
        pendingRelinkModId = modId;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, REQ_MOD_RELINK);
    }

    private void chooseProfileImport() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("application/json");
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivityForResult(intent, REQ_PROFILE_IMPORT);
    }

    private void beginProfileExport(String profileId) {
        try {
            pendingExportProfileJson = mods.exportProfile(profileId);
            JSONObject profile = mods.profile(profileId);
            String profileName = profile == null ? "profile" : profile.optString("name", "profile");
            String safeName = profileName.replaceAll("[^A-Za-z0-9._-]", "_");
            if (safeName.isEmpty()) safeName = "profile";
            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("application/json");
            intent.putExtra(Intent.EXTRA_TITLE, "OAgin_" + safeName + ".oagin-profile.json");
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            startActivityForResult(intent, REQ_PROFILE_EXPORT);
        } catch (JSONException e) {
            pendingExportProfileJson = null;
            toast("Profile export failed: " + safeError(e.getMessage()));
        }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        OAginLogger.info("ACTIVITY_RESULT", "requestCode=" + requestCode + " resultCode=" + resultCode
                + " hasData=" + (data != null));
        if (resultCode != RESULT_OK || data == null) {
            if (requestCode == REQ_PROFILE_EXPORT) pendingExportProfileJson = null;
            if (requestCode == REQ_MOD_RELINK) { pendingRelinkProfileId = null; pendingRelinkModId = null; }
            return;
        }
        if (requestCode == REQ_GAME_TREE && data.getData() != null) {
            Uri uri = data.getData();
            if (!persistReadPermission(uri, data.getFlags())) {
                toast("Folder was not saved: Android did not grant persistent read access.");
                return;
            }
            storage.saveTree(uri);
            lastCoreDirectoryAccessFingerprint = "";
            provisionInstalledCoreGameDirectories();
            refreshLibrary(true);
        } else if (requestCode == REQ_DATA_FILES) {
            List<Uri> uris = collectUris(data);
            int saved = 0;
            for (Uri uri : uris) {
                if (persistReadPermission(uri, data.getFlags())) {
                    storage.addManualFile(uri);
                    saved++;
                }
            }
            final int savedCount = saved;
            refreshLibrary(false);
            toast("Saved " + savedCount + " of " + uris.size() + " selected file references.");
        } else if (requestCode == REQ_MOD_FILES) {
            List<Uri> uris = collectUris(data);
            final String profileId = pendingProfileId;
            final String gameId = selectedGameId;
            GameDefinition selectedDefinition = GameCatalog.byId(gameId);
            JSONObject activeProfile = mods.profile(profileId);
            String profileEngineId = activeProfile == null ? selectedDefinition.engineId
                    : activeProfile.optString("engineId", selectedDefinition.engineId);
            if (!selectedDefinition.supportsEngine(profileEngineId)) profileEngineId = selectedDefinition.engineId;
            EngineAdapter engine = EngineRegistry.get(profileEngineId);
            final List<String> supportedExtensions = engine == null ? Collections.emptyList() : engine.supportedModExtensions();
            final int permissionFlags = data.getFlags();
            toast("Checking selected mod files…");
            executor.execute(() -> {
                int accepted = 0;
                int rejected = 0;
                for (Uri uri : uris) {
                    if (!persistReadPermission(uri, permissionFlags)) {
                        rejected++;
                        continue;
                    }
                    StorageRepository.FileEntry entry = storage.describeFile(uri);
                    ModFileInspector.Inspection inspection = ModFileInspector.inspect(getContentResolver(), uri, entry.name, supportedExtensions);
                    if (inspection.isAccepted()) {
                        try {
                            if (mods.addMod(profileId, entry.name, uri, inspection)) accepted++;
                            else rejected++;
                        } catch (JSONException e) { rejected++; }
                    } else {
                        rejected++;
                    }
                }
                final int acceptedCount = accepted;
                final int rejectedCount = rejected;
                runOnUiThread(() -> {
                    selectedProfileId = profileId;
                    renderTab();
                    toast("Mod import: " + acceptedCount + " accepted, " + rejectedCount + " rejected.");
                });
            });
        } else if (requestCode == REQ_PROFILE_EXPORT && data.getData() != null) {
            Uri destination = data.getData();
            String json = pendingExportProfileJson;
            pendingExportProfileJson = null;
            executor.execute(() -> {
                String outcome;
                try (OutputStream out = getContentResolver().openOutputStream(destination, "w")) {
                    if (out == null) throw new IOException("Android could not open the destination document.");
                    out.write(json.getBytes(StandardCharsets.UTF_8));
                    out.flush();
                    outcome = "Profile backup exported. Source mod files were not copied.";
                } catch (Exception e) {
                    outcome = "Profile export failed: " + safeError(e.getMessage());
                }
                final String message = outcome;
                runOnUiThread(() -> toast(message));
            });
        } else if (requestCode == REQ_PROFILE_IMPORT && data.getData() != null) {
            Uri source = data.getData();
            toast("Reading profile backup…");
            executor.execute(() -> {
                JSONObject imported = null;
                String error = null;
                try {
                    String json = readTextDocument(source, MAX_PROFILE_FILE_BYTES);
                    imported = mods.importProfile(json);
                } catch (Exception e) {
                    error = safeError(e.getMessage());
                }
                final JSONObject result = imported;
                final String failure = error;
                runOnUiThread(() -> {
                    if (result == null) {
                        toast("Profile import failed: " + (failure == null ? "Unknown error" : failure));
                        return;
                    }
                    selectedGameId = result.optString("gameId", "doom2");
                    selectedProfileId = result.optString("id", null);
                    selectedEngineId = result.optString("engineId", "");
                    currentTab = "mods";
                    renderTab();
                    toast("Profile imported. Relink each mod source before using it.");
                });
            });
        } else if (requestCode == REQ_MOD_RELINK && data.getData() != null) {
            Uri source = data.getData();
            String profileId = pendingRelinkProfileId;
            String modId = pendingRelinkModId;
            pendingRelinkProfileId = null;
            pendingRelinkModId = null;
            JSONObject profile = mods.profile(profileId);
            String gameId = profile == null ? null : profile.optString("gameId", "");
            GameDefinition game = GameCatalog.byId(gameId);
            String engineId = profile == null ? "" : profile.optString("engineId", game == null ? "" : game.engineId);
            EngineAdapter engine = EngineRegistry.get(engineId);
            List<String> supported = engine == null ? Collections.emptyList() : engine.supportedModExtensions();
            final int permissionFlags = data.getFlags();
            executor.execute(() -> {
                String message;
                try {
                    if (!persistReadPermission(source, permissionFlags)) {
                        throw new IOException("Android did not grant persistent read access to this file.");
                    }
                    StorageRepository.FileEntry entry = storage.describeFile(source);
                    ModFileInspector.Inspection inspection = ModFileInspector.inspect(getContentResolver(), source, entry.name, supported);
                    if (!inspection.isAccepted()) {
                        message = "Source file rejected: " + inspection.message;
                    } else if (!mods.linkModSource(profileId, modId, source, inspection)) {
                        message = "Source not linked: filename, extension, recorded size or duplicate-source check failed.";
                    } else {
                        message = "Mod source linked and inspected.";
                    }
                } catch (Exception e) {
                    message = "Source link failed: " + safeError(e.getMessage());
                }
                final String resultMessage = message;
                runOnUiThread(() -> { selectedProfileId = profileId; renderTab(); toast(resultMessage); });
            });
        }
    }

    private boolean persistReadPermission(Uri uri, int resultFlags) {
        int grantedFlags = resultFlags & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        if (uri == null || (grantedFlags & Intent.FLAG_GRANT_READ_URI_PERMISSION) == 0) return false;
        try {
            getContentResolver().takePersistableUriPermission(uri, grantedFlags);
            return true;
        } catch (SecurityException | IllegalArgumentException e) {
            return false;
        }
    }

    private String readTextDocument(Uri uri, int maxBytes) throws IOException {
        try (InputStream input = getContentResolver().openInputStream(uri);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            if (input == null) throw new IOException("Android could not open the selected profile file.");
            byte[] buffer = new byte[8192];
            int total = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count == 0) continue;
                total += count;
                if (total > maxBytes) throw new IOException("Profile file exceeds the 1 MB safety limit.");
                output.write(buffer, 0, count);
            }
            try {
                return StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(output.toByteArray())).toString();
            } catch (CharacterCodingException e) {
                throw new IOException("Profile file is not valid UTF-8.", e);
            }
        }
    }

    private void showLaunchFailureDialog(String engineName, String message) {
        String detail = message == null || message.trim().isEmpty()
                ? "No error message was returned by Android."
                : message;
        Log.e("OAgin.Launch", engineName + " launch request failed: " + detail);
        OAginLogger.error("GAME_LAUNCH_FAILURE", engineName + " " + detail, null);
        new AlertDialog.Builder(this)
                .setTitle(engineName + " launch failed")
                .setMessage("OAgin could not complete the game-data staging or Android Activity hand-off.\n\n"
                        + detail
                        + "\n\nThis dialog reports Java-side launch errors. If the native game screen appears briefly and closes without this dialog, the native process may have crashed; the device logcat is then required to identify the engine error.")
                .setPositiveButton("CLOSE", null)
                .show();
    }

    private static String safeError(String value) {
        if (value == null || value.trim().isEmpty()) return "operation could not be completed";
        String clean = value.replaceAll("[\r\n\t]", " ").trim();
        return clean.length() > 180 ? clean.substring(0, 180) : clean;
    }

    private List<Uri> collectUris(Intent data) {
        List<Uri> uris = new ArrayList<>();
        if (data.getClipData() != null) {
            for (int i = 0; i < data.getClipData().getItemCount(); i++) {
                Uri uri = data.getClipData().getItemAt(i).getUri(); if (uri != null) uris.add(uri);
            }
        } else if (data.getData() != null) uris.add(data.getData());
        return uris;
    }

    private void ensureLibraryCacheCurrent() {
        if (storage == null || libraryScanInProgress) return;
        String currentKey = storage.scanSourceKey();
        if (libraryCacheLoaded && currentKey.equals(librarySourceKey)) return;
        loadCachedLibraryOrScan(false, false);
    }

    private void refreshLibrary(boolean showToast) {
        loadCachedLibraryOrScan(true, showToast);
    }

    private void loadCachedLibraryOrScan(boolean forceScan, boolean showToast) {
        if (storage == null) return;
        if (libraryScanInProgress) {
            if (showToast) toast("The game library is already being scanned.");
            return;
        }
        final String sourceKey = storage.scanSourceKey();
        libraryScanInProgress = true;
        OAginLogger.info(forceScan ? "LIBRARY_RESCAN_START" : "LIBRARY_INDEX_LOAD_START",
                "force=" + forceScan + " sharedAccess=" + OAginPublicStorage.hasAccess(this)
                        + " safTreeSelected=" + (storage.getTree() != null));
        if ("library".equals(currentTab)) renderTab();
        executor.execute(() -> {
            try { android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND); }
            catch (RuntimeException ignored) { }
            GameLibraryCache.Snapshot snapshot = null;
            boolean cacheHit = false;
            try {
                if (!forceScan) {
                    snapshot = GameLibraryCache.load(this, sourceKey);
                    cacheHit = snapshot != null;
                }
                if (snapshot == null) {
                    snapshot = scanLibrarySnapshot(sourceKey);
                    try {
                        GameLibraryCache.save(this, snapshot);
                    } catch (IOException cacheFailure) {
                        OAginLogger.warn("LIBRARY_CACHE_SAVE_FAILED", safeError(cacheFailure.getMessage()));
                    }
                }
            } catch (Exception failure) {
                OAginLogger.error("LIBRARY_INDEX_LOAD_FAILED", safeError(failure.getMessage()), failure);
                snapshot = new GameLibraryCache.Snapshot(sourceKey, System.currentTimeMillis(),
                        Collections.emptyList(), Collections.emptyMap(), Collections.emptyMap(),
                        "Library indexing failed: " + safeError(failure.getMessage()), null, 0, 0, 0);
            }
            final GameLibraryCache.Snapshot result = snapshot;
            final boolean fromCache = cacheHit;
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                libraryScanInProgress = false;
                libraryCacheLoaded = true;
                librarySourceKey = sourceKey;
                scannedFiles = new ArrayList<>(result.files);
                detectedGames = new java.util.LinkedHashMap<>(result.detectedGames);
                detectionResults = new java.util.LinkedHashMap<>(result.detectionResults);
                libraryScanError = result.scanError;
                libraryDetectionWarning = result.detectionWarning;
                scannedRegularFileCount = result.regularFileCount;
                scannedDirectoryCount = result.directoryCount;
                manualFileCount = result.manualFileCount;
                libraryScannedAt = result.scannedAt;
                if ("library".equals(currentTab)) renderTab();
                OAginLogger.info(fromCache ? "LIBRARY_INDEX_CACHE_HIT" : "LIBRARY_SCAN_COMPLETE",
                        "files=" + result.regularFileCount + " directories=" + result.directoryCount
                                + " detected=" + result.detectedGames.size()
                                + " cache=" + fromCache
                                + " error=" + (result.scanError == null ? "none" : result.scanError));
                if (showToast) {
                    String message = result.scanError == null
                            ? "Scan complete: " + result.detectedGames.size()
                                    + " game data set(s) detected from " + result.regularFileCount + " files."
                            : "Folder scan failed: " + result.scanError;
                    if (result.detectionWarning != null && !result.detectionWarning.isEmpty()) {
                        message += " " + result.detectionWarning;
                    }
                    toast(message);
                }
                // A permission change may have completed while the previous worker
                // was still scanning. Start one follow-up only if the source fingerprint changed.
                if (!sourceKey.equals(storage.scanSourceKey())) {
                    root.post(this::ensureLibraryCacheCurrent);
                }
            });
        });
    }

    private GameLibraryCache.Snapshot scanLibrarySnapshot(String sourceKey) {
        List<StorageRepository.FileEntry> files = new ArrayList<>();
        String scanError = null;
        try {
            files.addAll(storage.scanOaginGamesDirectory());
        } catch (Exception e) {
            scanError = "OAgin/Games: " + safeError(e.getMessage());
            OAginLogger.error("SHARED_GAME_FOLDER_SCAN_FAILED", scanError, e);
        }
        try {
            files.addAll(storage.scanSavedTree());
        } catch (Exception e) {
            String safError = "SAF: " + safeError(e.getMessage());
            scanError = scanError == null ? safError : scanError + "; " + safError;
            OAginLogger.error("SAF_GAME_FOLDER_SCAN_FAILED", safError, e);
        }
        List<StorageRepository.FileEntry> manualFiles = storage.getManualFiles();
        files.addAll(manualFiles);
        int regularFiles = 0;
        int directories = 0;
        for (StorageRepository.FileEntry file : files) {
            if (file == null) continue;
            if (file.directory) directories++;
            else regularFiles++;
        }

        // Game-data detection uses cached path metadata only. It never opens or decompresses
        // commercial PK3/WAD/PAK archives as part of the library scan.
        JediGameDataInspector.Result jediResult = JediGameDataInspector.inspect(null, files);
        List<GameDetectionResult> detailed = GameCatalog.detectDetailed(files, jediResult);
        Map<String, String> detected = GameCatalog.detectFromResults(detailed);
        Map<String, GameDetectionResult> byId = new java.util.LinkedHashMap<>();
        for (GameDetectionResult result : detailed) byId.put(result.game.id, result);
        return new GameLibraryCache.Snapshot(sourceKey, System.currentTimeMillis(), files,
                detected, byId, scanError, jediResult.warningSummary(),
                regularFiles, directories, manualFiles.size());
    }

    /**
     * A Core install changes filesystem-backed runtime readiness while MainActivity can
     * remain alive. Invalidate the snapshot and reject any older scan that completes later.
     */
    private void invalidateRuntimeStatusAfterCoreInstall(String engineId) {
        runtimeStatusGeneration++;
        engineRuntimeStatusCache.clear();
        runtimeStatusesLoaded = false;
        OAginLogger.info("ENGINE_RUNTIME_STATUS_INVALIDATED",
                "engineId=" + engineId + " generation=" + runtimeStatusGeneration);
        requestRuntimeStatusRefresh(true);
    }

    private RuntimeUiStatus cachedRuntimeStatus(EngineAdapter engine) {
        if (engine == null) return null;
        RuntimeUiStatus value = engineRuntimeStatusCache.get(engine.id());
        if (value == null) requestRuntimeStatusRefresh(false);
        return value;
    }

    /**
     * Runtime readiness checks can hash native libraries and inspect APK assets.
     * Run them once per engine on a worker; never execute them while building views.
     */
    private void requestRuntimeStatusRefresh(boolean force) {
        if (runtimeStatusScanInProgress || (runtimeStatusesLoaded && !force)) return;
        final long requestedGeneration = runtimeStatusGeneration;
        runtimeStatusScanInProgress = true;
        runtimeStatusExecutor.execute(() -> {
            try { android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND); }
            catch (RuntimeException ignored) { }
            Map<String, RuntimeUiStatus> refreshed = new java.util.LinkedHashMap<>();
            for (EngineAdapter engine : EngineRegistry.all().values()) {
                try {
                    refreshed.put(engine.id(), inspectRuntimeUiStatus(engine));
                } catch (Throwable failure) {
                    refreshed.put(engine.id(), new RuntimeUiStatus(false,
                            "Runtime status inspection failed: " + safeError(failure.getMessage())));
                    OAginLogger.warn("ENGINE_RUNTIME_STATUS_FAILED",
                            engine.id() + ": " + safeError(failure.getMessage()));
                }
            }
            runOnUiThread(() -> {
                runtimeStatusScanInProgress = false;
                if (isFinishing() || isDestroyed()) return;
                if (requestedGeneration != runtimeStatusGeneration) {
                    OAginLogger.info("ENGINE_RUNTIME_STATUS_REFRESH_SUPERSEDED",
                            "requestedGeneration=" + requestedGeneration
                                    + " currentGeneration=" + runtimeStatusGeneration);
                    requestRuntimeStatusRefresh(true);
                    return;
                }
                engineRuntimeStatusCache.clear();
                engineRuntimeStatusCache.putAll(refreshed);
                runtimeStatusesLoaded = true;
                OAginLogger.info("ENGINE_RUNTIME_STATUS_CACHE_READY",
                        "generation=" + requestedGeneration + " engines=" + refreshed.size());
                if ("library".equals(currentTab) || "mods".equals(currentTab)) renderTab();
            });
        });
    }

    private RuntimeUiStatus inspectRuntimeUiStatus(EngineAdapter engine) {
        if (engine instanceof GzdoomRuntimeAdapter) {
            GzdoomRuntimeStatus s = ((GzdoomRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof FteqwRuntimeAdapter) {
            FteqwRuntimeStatus s = ((FteqwRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof Xash3dRuntimeAdapter) {
            Xash3dRuntimeStatus s = ((Xash3dRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof OpenJkRuntimeAdapter) {
            OpenJkRuntimeStatus s = ((OpenJkRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof ChocolateDoomRuntimeAdapter) {
            ChocolateDoomRuntimeStatus s = ((ChocolateDoomRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof UHexen2RuntimeAdapter) {
            UHexen2RuntimeStatus s = ((UHexen2RuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof SeriousSamRuntimeAdapter) {
            SeriousSamRuntimeStatus s = ((SeriousSamRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof QuakeSpasmRuntimeAdapter) {
            QuakeSpasmRuntimeStatus s = ((QuakeSpasmRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof Ioquake3RuntimeAdapter) {
            Ioquake3RuntimeStatus s = ((Ioquake3RuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof Dhewm3RuntimeAdapter) {
            Dhewm3RuntimeStatus s = ((Dhewm3RuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof YamagiRuntimeAdapter) {
            YamagiRuntimeStatus s = ((YamagiRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof Q2ReproRuntimeAdapter) {
            Q2ReproRuntimeStatus s = ((Q2ReproRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof Quake4RuntimeAdapter) {
            Quake4RuntimeStatus s = ((Quake4RuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof OutlastRuntimeAdapter) {
            OutlastRuntimeStatus s = ((OutlastRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof RtcwRuntimeAdapter) {
            RtcwRuntimeStatus s = ((RtcwRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof Doom3BfgRuntimeAdapter) {
            Doom3BfgRuntimeStatus s = ((Doom3BfgRuntimeAdapter) engine).status();
            return new RuntimeUiStatus(s.ready, s.summary());
        }
        if (engine instanceof CorePluginEngineAdapter) {
            CorePluginEngineAdapter plugin = (CorePluginEngineAdapter) engine;
            return new RuntimeUiStatus(plugin.isReady(), plugin.statusSummary());
        }
        if (engine instanceof EngineDescriptor) {
            return new RuntimeUiStatus(false, ((EngineDescriptor) engine).runtimeStatus());
        }
        return new RuntimeUiStatus(engine.isRuntimeBundled(),
                "Runtime reported by the registered engine adapter.");
    }

    private String runtimeStatusMessage(EngineAdapter engine) {
        RuntimeUiStatus status = cachedRuntimeStatus(engine);
        return status == null ? "Runtime status is being checked in the background." : status.summary;
    }

    private String runtimeDiagnosticsMessage(EngineAdapter engine) {
        StringBuilder message = new StringBuilder(runtimeStatusMessage(engine));
        List<String> blockers = java.util.Collections.emptyList();
        List<String> warnings = java.util.Collections.emptyList();
        if (engine instanceof GzdoomRuntimeAdapter) {
            GzdoomRuntimeStatus status = ((GzdoomRuntimeAdapter) engine).status();
            blockers = status.blockers;
            warnings = status.warnings;
        } else if (engine instanceof Ioquake3RuntimeAdapter) {
            Ioquake3RuntimeStatus status = ((Ioquake3RuntimeAdapter) engine).status();
            blockers = status.blockers;
            warnings = status.warnings;
        } else if (engine instanceof Quake4RuntimeAdapter) {
            Quake4RuntimeStatus status = ((Quake4RuntimeAdapter) engine).status();
            blockers = status.blockers;
            warnings = status.warnings;
        } else if (engine instanceof RtcwRuntimeAdapter) {
            RtcwRuntimeStatus status = ((RtcwRuntimeAdapter) engine).status();
            blockers = status.blockers;
            warnings = status.warnings;
        }
        if (!blockers.isEmpty()) {
            message.append("\n\nBlocking checks:");
            for (int i = 0; i < blockers.size(); i++) {
                message.append("\n").append(i + 1).append(". ").append(blockers.get(i));
            }
        }
        if (!warnings.isEmpty()) {
            message.append("\n\nWarnings:");
            for (String warning : warnings) message.append("\n• ").append(warning);
        }
        return message.toString();
    }

    private void showRuntimeDiagnostics(EngineAdapter engine) {
        if (engine == null) {
            toast("No Android runtime is registered for this game.");
            return;
        }
        toast("Collecting runtime diagnostics in the background…");
        runtimeStatusExecutor.execute(() -> {
            String details = runtimeDiagnosticsMessage(engine);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                new AlertDialog.Builder(this)
                        .setTitle("Runtime diagnostics")
                        .setMessage(engine.displayName() + "\n\n" + details)
                        .setPositiveButton("CLOSE", null)
                        .show();
            });
        });
    }

    /**
     * Starts the game's primary engine directly from its details dialog.
     * A default profile is created only when the user has not created a profile
     * for this game/engine yet. The normal runtime and game-data launch gates
     * remain authoritative inside the existing engine-specific launch methods.
     */
    /**
     * Generic game-data staging and Activity hand-off for all Core Host ABI v1 engines.
     * The manifest controls only relative include paths; SAF URIs never cross the host ABI.
     */
    private void launchCorePluginProfile(String gameId, String profileId) {
        GameDefinition game = GameCatalog.byId(gameId);
        JSONObject profile = mods.profile(profileId);
        if (game == null || profile == null || !game.id.equals(profile.optString("gameId", ""))) {
            toast("The selected Core plugin profile is no longer available.");
            return;
        }
        String engineId = profile.optString("engineId", "");
        EngineAdapter registered = EngineRegistry.get(engineId);
        if (!(registered instanceof CorePluginEngineAdapter)) {
            toast("The selected game Core is not registered. Open CORES and install a Core Host ABI v1 package.");
            return;
        }
        CorePluginEngineAdapter adapter = (CorePluginEngineAdapter) registered;
        CorePluginDescriptor.GameSpec spec = adapter.descriptor().game(gameId);
        if (spec == null || !adapter.isReady()) {
            showRuntimeDiagnostics(adapter);
            return;
        }
        GameDetectionResult detection = detectionResults.get(gameId);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("Required game data was not detected. Import the original game folder and scan again.");
            return;
        }

        // Every required file must belong to one unambiguous source root.
        String sourcePrefix = null;
        for (String required : spec.requiredFiles) {
            int matchCount = 0;
            String candidatePrefix = null;
            for (StorageRepository.FileEntry entry : scannedFiles) {
                if (entry == null || entry.directory || entry.uri == null) continue;
                String candidate = normalizeGamePath(entry.relativePath, entry.name);
                String prefix = prefixBeforeRequiredPath(candidate, required);
                if (prefix != null) {
                    candidatePrefix = prefix;
                    matchCount++;
                }
            }
            if (matchCount != 1) {
                toast(matchCount == 0
                        ? "Required game data is missing: " + required
                        : "More than one copy of required game data was found: " + required);
                return;
            }
            if (sourcePrefix == null) sourcePrefix = candidatePrefix;
            else if (!sourcePrefix.equalsIgnoreCase(candidatePrefix)) {
                toast("Required game files are spread across different source folders. Select one complete game installation.");
                return;
            }
        }
        if (sourcePrefix == null) {
            toast("The selected game installation could not be located.");
            return;
        }

        Map<String, StorageRepository.FileEntry> staged = new java.util.LinkedHashMap<>();
        for (StorageRepository.FileEntry entry : scannedFiles) {
            if (entry == null || entry.directory || entry.uri == null) continue;
            String relative = normalizeGamePath(entry.relativePath, entry.name);
            if (relative == null || relative.length() <= sourcePrefix.length()
                    || !relative.regionMatches(true, 0, sourcePrefix, 0, sourcePrefix.length())) continue;
            String suffix = relative.substring(sourcePrefix.length());
            if (!isSafeCoreRelativePath(suffix)) {
                toast("Unsafe game-data path rejected: " + suffix);
                return;
            }
            boolean include = false;
            for (String file : spec.stageFiles) {
                if (file.equalsIgnoreCase(suffix)) { include = true; break; }
            }
            if (!include) {
                for (String directory : spec.stageDirectories) {
                    if (suffix.regionMatches(true, 0, directory + "/", 0, directory.length() + 1)) {
                        include = true;
                        break;
                    }
                }
            }
            if (!include) continue;
            String key = suffix.toLowerCase(java.util.Locale.ROOT);
            if (staged.put(key, new StorageRepository.FileEntry(entry.name, "game/" + suffix, entry.uri, false)) != null) {
                toast("Duplicate or case-colliding game-data path rejected: " + suffix);
                return;
            }
        }
        for (String required : spec.requiredFiles) {
            if (!staged.containsKey(required.toLowerCase(java.util.Locale.ROOT))) {
                toast("A required file could not be staged: " + required);
                return;
            }
        }
        if (!staged.containsKey(spec.primaryDataFile.toLowerCase(java.util.Locale.ROOT))
                || (!spec.baseGameDataFile.isEmpty()
                && !staged.containsKey(spec.baseGameDataFile.toLowerCase(java.util.Locale.ROOT)))) {
            toast("The Core plugin's primary/base game data files are not included in its staging rules.");
            return;
        }

        List<StorageRepository.FileEntry> stageEntries = new ArrayList<>(staged.values());
        List<String> stagedModPaths = new ArrayList<>();
        JSONArray profileMods = profile.optJSONArray("mods");
        if (profileMods != null) {
            int modIndex = 0;
            for (int i = 0; i < profileMods.length(); i++) {
                JSONObject mod = profileMods.optJSONObject(i);
                if (mod == null || !mod.optBoolean("enabled", true)) continue;
                String uriValue = mod.optString("uri", "");
                String name = mod.optString("name", "");
                String extension = mod.optString("extension",
                        ModFileInspector.extensionOf(name)).toLowerCase(java.util.Locale.ROOT);
                if (uriValue.isEmpty() || name.isEmpty() || !spec.modExtensions.contains(extension)) {
                    toast("An active mod is missing its source or uses an unsupported format: " + name);
                    return;
                }
                String relative = String.format(java.util.Locale.ROOT, "mods/mod_%03d.%s", modIndex++, extension);
                try {
                    stageEntries.add(new StorageRepository.FileEntry(name, relative, Uri.parse(uriValue), false));
                    stagedModPaths.add(relative);
                } catch (RuntimeException failure) {
                    toast("An active mod has an invalid Android document reference: " + name);
                    return;
                }
            }
        }
        showLaunchLoadingScreen(game.title, adapter.displayName());
        executor.execute(() -> {
            java.io.File session = null;
            String failure = null;
            try {
                session = com.oagin.app.storage.FileStager.getOrCreatePersistentSessionDirectory(
                        this, engineId, gameId, profileId);


                com.oagin.app.storage.FileStager.stageEntriesCached(this, stageEntries, session,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_FILE_BYTES,
                        com.oagin.app.storage.FileStager.DEFAULT_MAX_TOTAL_BYTES, launchStageProgressListener(), "game", "game-incoming", "mods");
                java.io.File gameDirectory = new java.io.File(session, "game");
                java.io.File primary = new java.io.File(gameDirectory, spec.primaryDataFile);
                java.io.File base = spec.baseGameDataFile.isEmpty()
                        ? null : new java.io.File(gameDirectory, spec.baseGameDataFile);
                if (!primary.isFile() || !primary.canRead()
                        || (base != null && (!base.isFile() || !base.canRead()))) {
                    throw new IOException("Staged Core plugin primary/base game data file is missing.");
                }
                List<java.io.File> stagedMods = new ArrayList<>();
                for (String modPath : stagedModPaths) {
                    java.io.File mod = new java.io.File(session, modPath);
                    if (!mod.isFile() || !mod.canRead()) throw new IOException("A staged mod file is missing: " + modPath);
                    stagedMods.add(mod);
                }
                EngineLaunchRequest request = new EngineLaunchRequest(engineId, gameId, gameDirectory,
                        primary, base, stagedMods, profile.optString("name", "Default"));
                updateLaunchLoadingStatus("Game files are ready. Starting the engine…");
                adapter.launch(request);
                OAginLogger.info("ENGINE_ACTIVITY_HANDOFF",
                        "engineId=" + engineId + " gameId=" + gameId + " profile=" + request.profileName
                                + " hostApi=1");
            } catch (Exception problem) {
                Log.e("OAgin.Launch", "Core Host game staging or Activity hand-off failed for " + gameId, problem);
                failure = safeError(problem.getMessage());
                if (session != null) {
                    try {
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "game");
                        com.oagin.app.storage.FileStager.clearStagingSubdirectory(this, session, "mods");
                    } catch (IOException cleanupFailure) {
                        failure += " (staging cleanup also failed)";
                    }
                }
            }
            final String launchFailure = failure;
            runOnUiThread(() -> {
                dismissLaunchLoadingScreen();
                if (launchFailure == null) {
                    toast(adapter.displayName() + " launch request accepted; native gameplay is not yet confirmed.");
                } else {
                    showLaunchFailureDialog(adapter.displayName(), launchFailure);
                }
            });
        });
    }

    private static String prefixBeforeRequiredPath(String candidate, String required) {
        if (candidate == null || required == null) return null;
        String normalized = candidate.replace('\\', '/');
        String suffix = required.replace('\\', '/');
        if (normalized.length() < suffix.length()
                || !normalized.regionMatches(true, normalized.length() - suffix.length(),
                suffix, 0, suffix.length())) return null;
        int prefixLength = normalized.length() - suffix.length();
        if (prefixLength > 0 && normalized.charAt(prefixLength - 1) != '/') return null;
        return normalized.substring(0, prefixLength);
    }

    private static boolean isSafeCoreRelativePath(String path) {
        if (path == null || path.isEmpty() || path.length() > 1024
                || path.startsWith("/") || path.indexOf('\\') >= 0 || path.indexOf(':') >= 0) return false;
        String[] parts = path.split("/", -1);
        if (parts.length > 32) return false;
        for (String part : parts) {
            if (part.isEmpty() || ".".equals(part) || "..".equals(part)) return false;
            for (int i = 0; i < part.length(); i++) {
                if (Character.isISOControl(part.charAt(i))) return false;
            }
        }
        return true;
    }

    private void launchGameFromDetails(GameDefinition game) {
        if (gameLaunchInProgress) {
            toast("A game is already being prepared. Please wait for the current launch to finish.");
            return;
        }
        if (game == null) {
            toast("The selected game is no longer available.");
            return;
        }
        // Honour the selected Mods-tab profile when it belongs to this game and its engine
        // is explicitly supported by the catalogue. Otherwise use the catalogue's primary engine.
        EngineAdapter engine = null;
        JSONObject preferredProfile = null;
        if (selectedProfileId != null) {
            JSONObject selected = mods.profile(selectedProfileId);
            if (selected != null && game.id.equals(selected.optString("gameId"))) {
                EngineAdapter candidate = EngineRegistry.get(selected.optString("engineId", ""));
                if (candidate != null && game.supportsEngine(candidate.id()) && candidate.supportsGame(game.id)) {
                    engine = candidate;
                    preferredProfile = selected;
                }
            }
        }
        if (engine == null) engine = EngineRegistry.get(game.engineId);
        if (engine == null) {
            toast("No Android engine is registered for this game.");
            return;
        }
        if (!engine.supportsGame(game.id)) {
            new AlertDialog.Builder(this).setTitle("Game mode not integrated")
                    .setMessage(game.title + " is present in the catalogue, but " + engine.displayName()
                            + " does not provide an Android launch target for this game mode in the current build.")
                    .setPositiveButton("CLOSE", null).show();
            return;
        }
        RuntimeUiStatus runtimeUiStatus = cachedRuntimeStatus(engine);
        if (runtimeUiStatus == null) {
            requestRuntimeStatusRefresh(false);
            toast("Checking " + engine.displayName() + " runtime in the background. Select Launch again after the status check completes.");
            return;
        }
        if (!runtimeUiStatus.ready) {
            showRuntimeDiagnostics(engine);
            return;
        }
        GameDetectionResult detection = detectionResults.get(game.id);
        if (detection == null || !detection.isDetected() || detection.matchedFiles.isEmpty()) {
            toast("No unambiguous game-data signature is available. Import the game files and scan again.");
            return;
        }

        JSONObject profile = preferredProfile;
        if (profile == null && selectedProfileId != null) {
            JSONObject selected = mods.profile(selectedProfileId);
            if (selected != null
                    && game.id.equals(selected.optString("gameId"))
                    && engine.id().equals(selected.optString("engineId"))) {
                profile = selected;
            }
        }
        if (profile == null) {
            JSONArray profiles = mods.profilesForGame(game.id);
            for (int i = 0; i < profiles.length(); i++) {
                JSONObject candidate = profiles.optJSONObject(i);
                if (candidate != null && engine.id().equals(candidate.optString("engineId"))) {
                    profile = candidate;
                    break;
                }
            }
        }
        if (profile == null) {
            try {
                profile = mods.createProfile(game.id, "Default", engine.id());
            } catch (JSONException e) {
                toast("Could not create a default game profile: " + safeError(e.getMessage()));
                return;
            }
        }
        String profileId = profile.optString("id", "");
        if (profileId.isEmpty()) {
            toast("The game profile does not have a valid ID.");
            return;
        }

        selectedGameId = game.id;
        selectedEngineId = engine.id();
        selectedProfileId = profileId;
        OAginLogger.info("GAME_LAUNCH_REQUEST", "gameId=" + game.id + " engineId="
                + engine.id() + " profileId=" + profileId);
        if (engine instanceof GzdoomRuntimeAdapter) launchGzdoomProfile(game.id, profileId);
        else if (engine instanceof FteqwRuntimeAdapter) launchFteqwProfile(game.id, profileId);
        else if (engine instanceof Xash3dRuntimeAdapter) launchXash3dProfile(game.id, profileId);
        else if (engine instanceof OpenJkRuntimeAdapter) launchOpenJkProfile(game.id, profileId);
        else if (engine instanceof ChocolateDoomRuntimeAdapter) launchChocolateDoomProfile(game.id, profileId);
        else if (engine instanceof UHexen2RuntimeAdapter) launchUHexen2Profile(game.id, profileId);
        else if (engine instanceof SeriousSamRuntimeAdapter) launchSeriousSamProfile(game.id, profileId);
        else if (engine instanceof QuakeSpasmRuntimeAdapter) launchQuakeSpasmProfile(game.id, profileId);
        else if (engine instanceof Ioquake3RuntimeAdapter) launchIoquake3Profile(game.id, profileId);
        else if (engine instanceof Dhewm3RuntimeAdapter) launchDhewm3Profile(game.id, profileId);
        else if (engine instanceof YamagiRuntimeAdapter) launchYamagiProfile(game.id, profileId);
        else if (engine instanceof Q2ReproRuntimeAdapter) launchQ2ReproProfile(game.id, profileId);
        else if (engine instanceof Quake4RuntimeAdapter) launchQuake4Profile(game.id, profileId, false);
        else if (engine instanceof OutlastRuntimeAdapter) launchOutlastProfile(game.id, profileId);
        else if (engine instanceof RtcwRuntimeAdapter) launchRtcwProfile(game.id, profileId);
        else if (engine instanceof Doom3BfgRuntimeAdapter) launchDoom3BfgProfile(game.id, profileId);
        else if (engine instanceof CorePluginEngineAdapter) launchCorePluginProfile(game.id, profileId);
        else toast("Direct launch is not implemented for this engine yet.");
    }

    private void showGameDetails(GameDefinition game) {
        boolean found = detectedGames.containsKey(game.id);
        EngineAdapter engine = null;
        if (selectedProfileId != null) {
            JSONObject selected = mods.profile(selectedProfileId);
            if (selected != null && game.id.equals(selected.optString("gameId", ""))) {
                EngineAdapter candidate = EngineRegistry.get(selected.optString("engineId", ""));
                if (candidate != null && game.supportsEngine(candidate.id())
                        && candidate.supportsGame(game.id)) engine = candidate;
            }
        }
        if (engine == null) engine = EngineRegistry.get(game.engineId);
        String path = detectedGames.get(game.id);
        GameDetectionResult detection = detectionResults.get(game.id);
        boolean dataLaunchable = detection != null && detection.isDetected() && !detection.matchedFiles.isEmpty();
        boolean windowsOutlastDetected = "outlast".equals(game.id) && hasWindowsOutlastExecutable();
        String dataStatus = found ? "Signature found (" + path + ")" :
                (windowsOutlastDetected
                        ? "Windows game files detected; incompatible with the Linux ARM64 Core"
                        : (detection != null && detection.status == GameDetectionResult.Status.AMBIGUOUS
                        ? "Ambiguous filename match" : "Not detected"));
        boolean engineSupportsGame = engine != null && engine.supportsGame(game.id);
        RuntimeUiStatus runtimeUiStatus = engine == null ? null : cachedRuntimeStatus(engine);
        boolean runtimeAvailable = engineSupportsGame && runtimeUiStatus != null && runtimeUiStatus.ready;
        String runtimeLabel = !engineSupportsGame
                ? "Catalogue entry only; this game mode has no integrated Android launch target"
                : (runtimeUiStatus == null ? "Checking Android runtime in the background…"
                : (runtimeAvailable ? "Native package verified; device launch is not yet confirmed"
                : (engine == null ? "Engine registration is missing"
                : (engine instanceof EngineDescriptor
                ? "Catalogued only; Android runtime is not integrated"
                : "Runtime not ready; " + runtimeUiStatus.summary))));
        String engineName = engine == null ? game.engineId : engine.displayName();
        final EngineAdapter diagnosticEngine = engine;
        String message = game.description + "\n\nData: " + dataStatus
                + "\nEngine: " + engineName + "\nRuntime: " + runtimeLabel
                + "\nRuntime details: " + runtimeStatusMessage(engine)
                + (engineSupportsGame ? "" : "\nLaunch status: NOT AVAILABLE in this Android runtime.")
                + (windowsOutlastDetected
                        ? "\nPlatform mismatch: this installation contains the Windows OLGame.exe. Import the GOG Linux edition with Binaries/Linux/OLGame.x86_64; renaming OLGame.exe is not a conversion."
                        : "")
                + "\n\n" + (detection == null ? "No scan result." : detection.note)
                + "\n\nA detected signature and a verified native package do not prove successful gameplay on this device. The native engine must start and validate the complete game data.";
        AlertDialog.Builder dialog = new AlertDialog.Builder(this).setTitle(game.title).setMessage(message);
        if (engineSupportsGame && runtimeAvailable && dataLaunchable) {
            dialog.setPositiveButton("PLAY", (d, w) -> launchGameFromDetails(game));
        } else if (!engineSupportsGame) {
            dialog.setPositiveButton("NOT AVAILABLE", (d, w) -> showRuntimeDiagnostics(diagnosticEngine));
        } else {
            dialog.setPositiveButton("RUNTIME INFO", (d, w) -> showRuntimeDiagnostics(diagnosticEngine));
        }
        dialog.setNeutralButton("MOD PROFILES", (d, w) -> {
            selectedGameId = game.id;
            selectedProfileId = null;
            currentTab = "mods";
            renderTab();
        });
        dialog.setNegativeButton("CLOSE", null).show();
    }

    private void createProfileDialog() {
        EditText input = new EditText(this); input.setSingleLine(true); input.setHint("Profile name"); input.setText("Default");
        new AlertDialog.Builder(this).setTitle("Create mod profile").setView(input)
                .setPositiveButton("CREATE", (d, w) -> {
                    try { JSONObject profile = mods.createProfile(selectedGameId, input.getText().toString().trim().isEmpty() ? "Default" : input.getText().toString().trim(), selectedEngineId);
                        selectedProfileId = profile.optString("id"); renderTab();
                    } catch (JSONException e) { toast("Could not create profile."); }
                }).setNegativeButton("CANCEL", null).show();
    }
    private void chooseProfileDialog() {
        JSONArray profiles = mods.profilesForGame(selectedGameId);
        if (profiles.length() == 0) { toast("There are no profiles for this game yet."); return; }
        String[] names = new String[profiles.length()]; String[] ids = new String[profiles.length()];
        for (int i = 0; i < profiles.length(); i++) { JSONObject p = profiles.optJSONObject(i); names[i] = p.optString("name"); ids[i] = p.optString("id"); }
        new AlertDialog.Builder(this).setTitle("Choose profile").setItems(names, (d, which) -> {
            selectedProfileId = ids[which];
            JSONObject chosen = mods.profile(selectedProfileId);
            selectedEngineId = chosen == null ? GameCatalog.byId(selectedGameId).engineId
                    : chosen.optString("engineId", GameCatalog.byId(selectedGameId).engineId);
            renderTab();
        }).show();
    }
    private void changeModOrder(String modId, int delta) {
        try { mods.move(selectedProfileId, modId, delta); renderTab(); } catch (JSONException e) { toast("Could not reorder mod."); }
    }
    private void removeMod(String modId) {
        try { mods.removeMod(selectedProfileId, modId); renderTab(); } catch (JSONException e) { toast("Could not remove mod."); }
    }
    private void deleteProfileDialog() {
        new AlertDialog.Builder(this).setTitle("Delete profile?").setMessage("The profile and its load-order settings will be removed. Original mod files will not be deleted.")
                .setPositiveButton("DELETE", (d, w) -> { try { mods.deleteProfile(selectedProfileId); selectedProfileId = null; renderTab(); } catch (JSONException e) { toast("Could not delete profile."); } })
                .setNegativeButton("CANCEL", null).show();
    }


    /**
     * Full-screen progress surface shared by every launchable built-in and ABI v1 Core.
     * It remains visible while game data is validated/staged and until Android accepts
     * the engine Activity hand-off. It deliberately does not claim that native gameplay
     * has rendered a frame.
     */
    private void showLaunchLoadingScreen(String gameTitle, String engineName) {
        gameLaunchInProgress = true;
        runOnUiThread(() -> {
            if (isFinishing() || isDestroyed()) {
                gameLaunchInProgress = false;
                return;
            }
            if (launchLoadingDialog != null && launchLoadingDialog.isShowing()) {
                launchLoadingDialog.dismiss();
            }

            Dialog dialog = new Dialog(this);
            dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
            FrameLayout backdrop = new FrameLayout(this);
            backdrop.setBackgroundColor(BG);

            LinearLayout panel = new LinearLayout(this);
            panel.setOrientation(LinearLayout.VERTICAL);
            panel.setGravity(Gravity.CENTER_HORIZONTAL);
            panel.setPadding(dp(26), dp(30), dp(26), dp(28));
            panel.setBackground(angularBackground(PANEL, PANEL_EDGE, 1.2f, 20.0f));

            TextView eyebrow = text("OAgin", 10, ORANGE, true);
            eyebrow.setGravity(Gravity.CENTER);
            eyebrow.setLetterSpacing(0.16f);
            panel.addView(eyebrow, new LinearLayout.LayoutParams(-1, -2));

            View accent = new View(this);
            accent.setBackground(round(ORANGE, 1));
            LinearLayout.LayoutParams accentParams = new LinearLayout.LayoutParams(dp(54), dp(3));
            accentParams.topMargin = dp(18);
            accentParams.bottomMargin = dp(22);
            panel.addView(accent, accentParams);

            TextView title = text(gameTitle == null ? "STARTING_GAME" : gameTitle, 22, ORANGE, true);
            title.setGravity(Gravity.CENTER);
            title.setMaxLines(2);
            panel.addView(title, new LinearLayout.LayoutParams(-1, -2));

            TextView engine = text(engineName == null ? "Engine Core" : engineName, 12, MUTED, false);
            engine.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams engineParams = new LinearLayout.LayoutParams(-1, -2);
            engineParams.topMargin = dp(8);
            panel.addView(engine, engineParams);

            ProgressBar spinner = new ProgressBar(this);
            spinner.setIndeterminate(true);
            spinner.setIndeterminateTintList(ColorStateList.valueOf(CYAN));
            LinearLayout.LayoutParams spinnerParams = new LinearLayout.LayoutParams(dp(48), dp(48));
            spinnerParams.topMargin = dp(28);
            spinnerParams.bottomMargin = dp(18);
            panel.addView(spinner, spinnerParams);

            launchLoadingDetail = text(
                    "Checking cached game files and preparing the engine…", 12, TEXT, false);
            launchLoadingDetail.setGravity(Gravity.CENTER);
            launchLoadingDetail.setMaxLines(3);
            panel.addView(launchLoadingDetail, new LinearLayout.LayoutParams(-1, -2));

            TextView hint = text(
                    "Unchanged game files are reused on subsequent launches.", 10, MUTED, false);
            hint.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams hintParams = new LinearLayout.LayoutParams(-1, -2);
            hintParams.topMargin = dp(16);
            panel.addView(hint, hintParams);

            FrameLayout.LayoutParams panelParams = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
            panelParams.setMargins(dp(22), dp(24), dp(22), dp(24));
            backdrop.addView(panel, panelParams);

            dialog.setContentView(backdrop);
            dialog.setCancelable(false);
            dialog.setCanceledOnTouchOutside(false);
            dialog.show();
            Window window = dialog.getWindow();
            if (window != null) {
                window.setBackgroundDrawable(new ColorDrawable(BG));
                window.setLayout(WindowManager.LayoutParams.MATCH_PARENT,
                        WindowManager.LayoutParams.MATCH_PARENT);
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                window.setStatusBarColor(BG);
                window.setNavigationBarColor(BG);
            }
            launchLoadingDialog = dialog;
            OAginLogger.info("GAME_LAUNCH_LOADING_SCREEN_SHOWN",
                    "game=" + gameTitle + " engine=" + engineName);
        });
    }

    private void updateLaunchLoadingStatus(String message) {
        runOnUiThread(() -> {
            if (launchLoadingDetail != null && launchLoadingDialog != null
                    && launchLoadingDialog.isShowing()) {
                launchLoadingDetail.setText(message == null ? "Preparing game data…" : message);
            }
        });
    }

    private void dismissLaunchLoadingScreen() {
        runOnUiThread(() -> {
            gameLaunchInProgress = false;
            Dialog dialog = launchLoadingDialog;
            launchLoadingDialog = null;
            launchLoadingDetail = null;
            if (dialog != null && dialog.isShowing()) dialog.dismiss();
            OAginLogger.info("GAME_LAUNCH_LOADING_SCREEN_DISMISSED", "javaActivityHandoffCompleted=true");
        });
    }

    private com.oagin.app.storage.FileStager.ProgressListener launchStageProgressListener() {
        return (relativePath, fileBytesCopied, totalBytesCopied) -> {
            long now = android.os.SystemClock.uptimeMillis();
            if (now - lastLaunchProgressUiUpdate < 220L) return;
            lastLaunchProgressUiUpdate = now;
            String path = relativePath == null ? "game data" : relativePath;
            if (path.length() > 62) path = "…" + path.substring(path.length() - 61);
            updateLaunchLoadingStatus("Copying " + path + "\n"
                    + formatLaunchBytes(totalBytesCopied) + " copied so far");
        };
    }

    private String formatLaunchBytes(long bytes) {
        if (bytes >= 1024L * 1024L * 1024L) {
            return String.format(Locale.ROOT, "%.1f GiB", bytes / (1024d * 1024d * 1024d));
        }
        if (bytes >= 1024L * 1024L) {
            return String.format(Locale.ROOT, "%.1f MiB", bytes / (1024d * 1024d));
        }
        if (bytes >= 1024L) return String.format(Locale.ROOT, "%.0f KiB", bytes / 1024d);
        return bytes + " B";
    }

    private void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_SHORT).show(); }
    @Override protected void onDestroy() {
        OAginLogger.info("APP_ACTIVITY_DESTROYED", "currentTab=" + currentTab);
        gameLaunchInProgress = false;
        if (launchLoadingDialog != null && launchLoadingDialog.isShowing()) launchLoadingDialog.dismiss();
        launchLoadingDialog = null;
        launchLoadingDetail = null;
        appUpdateExecutor.shutdownNow();
        executor.shutdownNow();
        coreExecutor.shutdownNow();
        runtimeStatusExecutor.shutdownNow();
        super.onDestroy();
    }
}
