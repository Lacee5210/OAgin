package com.oagin.openjk;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;

import java.io.File;

/**
 * Fail-closed launch gate. Validate the selected title and its private data before
 * SDLActivity gets a chance to load any engine/game/renderer shared libraries.
 */
public final class OpenJkActivity extends Activity {
    private static final String TAG = "OAgin.OpenJK";
    static final String EXTRA_GAME_ID = "oagin.openjk.game_id";
    static final String EXTRA_GAME_ROOT = "oagin.openjk.game_root";
    static final String EXTRA_BASE_DIRECTORY = "oagin.openjk.base_directory";
    static final String EXTRA_HOME_DIRECTORY = "oagin.openjk.home_directory";
    static final String EXTRA_ARGUMENTS = "oagin.openjk.arguments";

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        String gameId = getIntent() == null ? "(missing)" : getIntent().getStringExtra(EXTRA_GAME_ID);
        String identity = "gameId=" + gameId + " pid=" + android.os.Process.myPid();
        Log.i(TAG, "Launch gate received gameId=" + gameId + ", pid=" + android.os.Process.myPid());
        OpenJkDiagnostics.info(this, "OPENJK_GATE_ENTER", identity);
        String error = validate(getIntent());
        if (error == null && "jko-mp".equals(gameId)) {
            error = stageJk2MvAssets(getIntent());
        }
        if (error != null) {
            Log.e(TAG, "Launch gate rejected request: " + error);
            OpenJkDiagnostics.error(this, "OPENJK_GATE_REJECTED", "gameId=" + gameId + " reason=" + error, null);
            showDiagnostic(error);
            return;
        }
        OpenJkDiagnostics.info(this, "OPENJK_GATE_VALIDATED", "gameId=" + gameId);

        Intent nativeHost = new Intent(this, OpenJkSdlActivity.class);
        Bundle extras = getIntent().getExtras();
        if (extras != null) nativeHost.putExtras(extras);
        try {
            startActivity(nativeHost);
            Log.i(TAG, "Validated request forwarded to OpenJkSdlActivity for " + gameId);
            OpenJkDiagnostics.info(this, "OPENJK_GATE_HANDOFF", "gameId=" + gameId + " result=accepted");
            finish();
        } catch (RuntimeException launchError) {
            Log.e(TAG, "Could not start OpenJkSdlActivity for " + gameId, launchError);
            OpenJkDiagnostics.error(this, "OPENJK_GATE_HANDOFF_FAILED", "gameId=" + gameId, launchError);
            showDiagnostic("Az SDL natív Activity nem indítható: "
                    + (launchError.getMessage() == null ? launchError.getClass().getSimpleName() : launchError.getMessage()));
        }
    }

    private static String validate(Intent intent) {
        if (intent == null) return "Hiányzó indítási kérés.";
        String gameId = intent.getStringExtra(EXTRA_GAME_ID);
        if (!"jko".equals(gameId) && !"jko-mp".equals(gameId)
                && !"jka".equals(gameId) && !"jka-mp".equals(gameId)) {
            return "Ismeretlen játékazonosító. Jedi Outcast SP/MP vagy Jedi Academy SP/MP indítható.";
        }
        String rootValue = intent.getStringExtra(EXTRA_GAME_ROOT);
        String baseValue = intent.getStringExtra(EXTRA_BASE_DIRECTORY);
        String homeValue = intent.getStringExtra(EXTRA_HOME_DIRECTORY);
        String[] arguments = intent.getStringArrayExtra(EXTRA_ARGUMENTS);
        if (!nonEmpty(rootValue) || !nonEmpty(baseValue) || !nonEmpty(homeValue) || arguments == null) {
            return "Hiányos játékadat- vagy indítási útvonal.";
        }
        for (String argument : arguments) {
            if (argument == null || argument.indexOf('\0') >= 0) return "Érvénytelen motorargumentum.";
        }
        try {
            File root = new File(rootValue).getCanonicalFile();
            File base = new File(baseValue).getCanonicalFile();
            File home = new File(homeValue).getCanonicalFile();
            File session = root.getParentFile();
            if (!root.isDirectory() || session == null || !session.isDirectory()) {
                return "A privát játékprofil könyvtára hiányzik.";
            }
            String rootPath = root.getPath() + File.separator;
            String sessionPath = session.getCanonicalPath() + File.separator;
            if (!base.getPath().startsWith(rootPath) || !base.isDirectory()
                    || !home.getPath().startsWith(sessionPath) || !home.isDirectory()) {
                return "A játékadatok vagy a mentések útvonala kívül esik a privát profilon.";
            }
            File assets0 = new File(base, "assets0.pk3");
            if (!assets0.isFile() || !assets0.canRead() || assets0.length() < 22) {
                return "Hiányzik vagy nem olvasható a base/assets0.pk3 játékcsomag.";
            }
            return null;
        } catch (java.io.IOException | SecurityException e) {
            return "A játékadatok útvonalai nem ellenőrizhetők.";
        }
    }

    /**
     * Copies only the build-generated GPL JK2MV menu PK3 to the private game
     * profile. No commercial Jedi game archives are bundled or overwritten.
     */
    private String stageJk2MvAssets(Intent intent) {
        File temporary = null;
        final String assetName = "oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3";
        final String assetPath = "jk2mv/base/" + assetName;
        final String stagedName = "assetsmv.pk3";
        try {
            String expectedSha256 = expectedJk2MvAssetsSha256();
            String rootValue = intent.getStringExtra(EXTRA_GAME_ROOT);
            File root = new File(rootValue).getCanonicalFile();
            File base = new File(root, "base").getCanonicalFile();
            if (!base.getParentFile().equals(root) || !base.isDirectory()) {
                return "A JK2MV kiegészítőcsomag célkönyvtára nem a privát Jedi Outcast base/ könyvtár.";
            }
            File destination = new File(base, stagedName).getCanonicalFile();
            if (!destination.getParentFile().equals(base) || !stagedName.equals(destination.getName())) {
                return "A JK2MV kiegészítőcsomag célútvonala érvénytelen.";
            }
            if (destination.exists()) {
                if (!destination.isFile() || !destination.canRead() || destination.length() < 22) {
                    return "A base/assetsmv.pk3 már létezik, de nem olvasható normál fájlként; érintetlenül hagytam.";
                }
                if (expectedSha256.equals(sha256File(destination))) {
                    validateJk2MvPk3(destination);
                    OpenJkDiagnostics.info(this, "OPENJK_JK2MV_ASSETS_READY",
                            "status=already-current stagedAs=" + stagedName + " sha256=" + expectedSha256);
                    return null;
                }
            }

            temporary = new File(base, "." + stagedName + ".tmp").getCanonicalFile();
            if (!temporary.getParentFile().equals(base)
                    || !("." + stagedName + ".tmp").equals(temporary.getName())) {
                return "Érvénytelen JK2MV ideiglenes fájlútvonal.";
            }
            if (temporary.exists() && !temporary.delete()) return "A JK2MV ideiglenes fájl nem törölhető.";

            java.security.MessageDigest digest = java.security.MessageDigest.getInstance("SHA-256");
            long copied = 0;
            try (java.io.InputStream input = getAssets().open(assetPath);
                 java.io.FileOutputStream output = new java.io.FileOutputStream(temporary, false)) {
                byte[] buffer = new byte[32 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                    digest.update(buffer, 0, count);
                    copied += count;
                }
                output.flush();
                output.getFD().sync();
            }
            if (copied < 22 || temporary.length() < 22) {
                return "A csomagolt JK2MV kiegészítőcsomag hiányos vagy üres.";
            }
            if (!expectedSha256.equals(hexDigest(digest.digest()))) {
                return "A csomagolt JK2MV kiegészítőcsomag SHA-256 értéke nem egyezik a buildprovenienciával.";
            }
            validateJk2MvPk3(temporary);
            String previousSha256 = "";
            boolean refreshEquivalentLegacyPackage = false;
            if (destination.exists()) {
                if (!destination.isFile() || !destination.canRead() || destination.length() < 22) {
                    return "A base/assetsmv.pk3 közben megváltozott; a meglévő fájlt érintetlenül hagytam.";
                }
                previousSha256 = sha256File(destination);
                if (expectedSha256.equals(previousSha256)) {
                    validateJk2MvPk3(destination);
                    return null;
                }
                try {
                    refreshEquivalentLegacyPackage =
                            Jk2MvPk3Content.hasSamePayload(destination, temporary);
                } catch (java.io.IOException invalidExistingPackage) {
                    Log.w(TAG, "Existing JK2MV package is not a comparable PK3; preserving it.", invalidExistingPackage);
                }
                if (!refreshEquivalentLegacyPackage) {
                    OpenJkDiagnostics.error(this, "OPENJK_JK2MV_ASSETS_CONFLICT",
                            "stagedAs=" + stagedName + " existingSha256=" + previousSha256
                                    + " expectedSha256=" + expectedSha256
                                    + " action=preserved-existing-file", null);
                    return "A base/assetsmv.pk3 már létezik, de a belső fájljai eltérnek a hitelesített OAgin JK2MV csomagtól. A meglévő játék-/modfájlt biztonságból érintetlenül hagytam.";
                }
            }
            try {
                // Both files live in the same private base/ directory. POSIX rename atomically
                // replaces the old OAgin-generated PK3 only after its uncompressed payload matches.
                android.system.Os.rename(temporary.getAbsolutePath(), destination.getAbsolutePath());
            } catch (android.system.ErrnoException renameError) {
                Log.e(TAG, "Could not atomically install the verified JK2MV package.", renameError);
                return "A hitelesített JK2MV kiegészítőcsomag atomikus frissítése nem sikerült; a korábbi fájlt megőriztem.";
            }
            temporary = null;
            if (refreshEquivalentLegacyPackage) {
                OpenJkDiagnostics.info(this, "OPENJK_JK2MV_ASSETS_REFRESHED",
                        "stagedAs=" + stagedName + " bytes=" + copied
                                + " previousSha256=" + previousSha256 + " sha256=" + expectedSha256
                                + " comparison=identical-uncompressed-PK3-payload");
            } else {
                OpenJkDiagnostics.info(this, "OPENJK_JK2MV_ASSETS_READY",
                        "apkAsset=" + assetName + " stagedAs=" + stagedName
                                + " bytes=" + copied + " sha256=" + expectedSha256
                                + " status=installed");
            }
            return null;
        } catch (java.io.IOException | java.security.NoSuchAlgorithmException
                 | android.system.ErrnoException | SecurityException e) {
            Log.e(TAG, "Could not stage pinned JK2MV menu assets.", e);
            OpenJkDiagnostics.error(this, "OPENJK_JK2MV_ASSETS_FAILED", "jk2mv menu assets", e);
            return "A JK2MV menü/kiegészítőcsomag nem telepíthető vagy a hitelesítése sikertelen.";
        } finally {
            if (temporary != null && temporary.exists()) {
                //noinspection ResultOfMethodCallIgnored
                temporary.delete();
            }
        }
    }

    private String expectedJk2MvAssetsSha256() throws java.io.IOException {
        java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
        try (java.io.InputStream input = getAssets().open("openjk/oagin-openjk-runtime.json")) {
            byte[] buffer = new byte[4096];
            int count;
            while ((count = input.read(buffer)) != -1) bytes.write(buffer, 0, count);
        }
        try {
            org.json.JSONObject provenance = new org.json.JSONObject(bytes.toString("UTF-8"));
            String hash = provenance.optString("jk2mvAssetsSha256", "");
            if (!provenance.optBoolean("jk2mvAssetsBuilt", false)
                    || !hash.matches("(?i)[0-9a-f]{64}")
                    || !"oagin-jk2mv-assetsmv-7d6014-4c7c46.pk3".equals(
                            provenance.optString("jk2mvAssetsFileName", ""))
                    || !"assetsmv.pk3".equals(provenance.optString("jk2mvAssetsStagedFileName", ""))) {
                throw new java.io.IOException("JK2MV menu asset has no valid provenance record.");
            }
            return hash.toLowerCase(java.util.Locale.ROOT);
        } catch (org.json.JSONException e) {
            throw new java.io.IOException("Invalid OpenJK/JK2MV provenance JSON.", e);
        }
    }

    private static String sha256File(File file) throws java.io.IOException {
        try {
            java.security.MessageDigest digest = java.security.MessageDigest.getInstance("SHA-256");
            try (java.io.InputStream input = new java.io.FileInputStream(file)) {
                byte[] buffer = new byte[32 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
            }
            return hexDigest(digest.digest());
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new java.io.IOException("SHA-256 is unavailable.", e);
        }
    }

    private static String hexDigest(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) value.append(String.format(java.util.Locale.ROOT, "%02x", item & 0xff));
        return value.toString();
    }

    private static void validateJk2MvPk3(File file) throws java.io.IOException {
        try (java.util.zip.ZipFile zip = new java.util.zip.ZipFile(file)) {
            if (!zip.entries().hasMoreElements()) {
                throw new java.io.IOException("JK2MV add-on PK3 is empty.");
            }
        } catch (java.util.zip.ZipException e) {
            throw new java.io.IOException("JK2MV add-on PK3 is not a valid ZIP archive.", e);
        }
    }

    private void showDiagnostic(String message) {
        TextView status = new TextView(this);
        status.setTextColor(0xffff8800);
        status.setTextSize(16);
        status.setGravity(Gravity.CENTER);
        status.setPadding(32, 32, 32, 32);
        status.setText("OAgin – OpenJK\n\n" + message
                + "\n\nA játékfájlokat a saját, jogszerű példányodból importáld.");
        setContentView(status);
    }

    private static boolean nonEmpty(String value) {
        return value != null && !value.trim().isEmpty();
    }
}
