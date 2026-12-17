package com.oagin.app.engine.outlast;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.os.Build;

import com.oagin.app.engine.gzdoom.NativeElfInspector;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Fail-closed verifier for the Outlast SDL host, ARM64 native bundle and offline policy. */
public final class OutlastRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private OutlastRuntimeStatus(List<String> errors, List<String> notices, String nativeDir) {
        blockers = Collections.unmodifiableList(new ArrayList<>(errors));
        warnings = Collections.unmodifiableList(new ArrayList<>(notices));
        ready = blockers.isEmpty();
        nativeLibraryDirectory = nativeDir == null ? "" : nativeDir;
    }

    public static OutlastRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new OutlastRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < OutlastRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("Outlast requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("Outlast requires an arm64-v8a Android device.");
        if (!isActivityAvailable(context)) {
            blockers.add("The OAgin-owned Outlast SDL Activity is missing or is not isolated in :outlast.");
        }

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("Outlast runtime provenance manifest is missing or invalid.");
            return new OutlastRuntimeStatus(blockers, warnings, context.getApplicationInfo().nativeLibraryDir);
        }
        if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("Outlast provenance schema is unsupported.");
        if (!OutlastRuntimeSpec.ENGINE_ID.equals(manifest.optString("engine", ""))) blockers.add("Outlast provenance engine ID is invalid.");
        if (!OutlastRuntimeSpec.REQUIRED_NDK.equals(manifest.optString("nativeBuildNdkVersion", ""))) {
            blockers.add("Outlast native bundle has not been built with the pinned NDK 27.3.13750724.");
        }
        if (!manifest.optBoolean("sourceTreeImported", false)) blockers.add("Pinned Outlast source has not been materialized.");
        if (!manifest.optBoolean("androidHostIntegrated", false)) blockers.add("OAgin SDL Activity integration is not attested.");
        if (!manifest.optBoolean("touchControlsIntegrated", false)) blockers.add("The shared OAgin FPS touch HUD is not attested.");
        if (!manifest.optBoolean("gameDataInspectorIntegrated", false)) blockers.add("The Outlast game-data inspector is not integrated.");
        if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("Outlast ARM64 native libraries have not been built.");
        if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("Outlast native bundle ABI is not arm64-v8a.");
        if (!manifest.optBoolean("native16kAligned", false)) blockers.add("Outlast native libraries have not passed 16 KB ELF segment alignment checks.");
        if (!manifest.optBoolean("oaginNetworkPolicyCompiledOut", false)) blockers.add("Outlast guest networking has not been compiled out.");
        if (manifest.optBoolean("networkingSupported", true) || manifest.optBoolean("multiplayerSupported", true)
                || manifest.optBoolean("commercialGameDataBundled", true)) {
            blockers.add("Outlast package violates the offline/user-owned-data release policy.");
        }
        if (!manifest.optBoolean("nativeHeapPointerTaggingSecurityReviewRequired", true)
                && "not-set; retain Android default unless separately reviewed".equals(
                manifest.optString("oaginAndroidAllowNativeHeapPointerTagging", ""))) {
            blockers.add("Outlast native heap pointer-tagging configuration is inconsistent.");
        }
        // Upstream disables tagged pointers for its guest pointer arithmetic. The Android
        // attribute is application-wide, so OAgin deliberately does not merge that override.
        // Keep launch blocked until the targeted process policy has a reviewed, safe solution.
        if (manifest.optBoolean("nativeHeapPointerTaggingSecurityReviewRequired", true)) {
            blockers.add("Outlast native heap pointer-tagging compatibility still requires a process-scoped security review; OAgin does not disable tagging app-wide.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            blockers.add("Outlast expected native library inventory is incomplete.");
        }
        if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
            blockers.add("Outlast verified native library inventory is incomplete.");
        }
        if (manifest.optBoolean("nativeBuildCompleted", false)) {
            verifyNativeLibraries(context, manifest, blockers);
        }
        if (!manifest.optBoolean("androidDeviceSmokeTested", false)) {
            warnings.add("Physical ARM64 launch, GLES3, audio, touch and suspend/resume tests have not been recorded.");
        }
        if (!manifest.optBoolean("gameDataProfiles", false) && !manifest.optJSONObject("gameDataProfiles").has(OutlastRuntimeSpec.WHISTLEBLOWER_GAME_ID)) {
            warnings.add("Whistleblower is catalogue-only and campaign activation is not verified.");
        } else {
            JSONObject dlc = manifest.optJSONObject("gameDataProfiles").optJSONObject(OutlastRuntimeSpec.WHISTLEBLOWER_GAME_ID);
            if (dlc == null || !dlc.optBoolean("launchActivationVerified", false)) {
                warnings.add("Whistleblower campaign activation is not verified and remains blocked.");
            }
        }
        return new OutlastRuntimeStatus(blockers, warnings, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "Outlast ARM64 runtime package verified"
                : "Outlast runtime not ready: " + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            ActivityInfo info = context.getPackageManager().getActivityInfo(
                    new ComponentName(context, OutlastRuntimeSpec.GAME_ACTIVITY), PackageManager.GET_META_DATA);
            String expectedProcess = context.getPackageName() + OutlastRuntimeSpec.PROCESS_SUFFIX;
            return info.enabled && !info.exported && expectedProcess.equals(info.processName);
        } catch (PackageManager.NameNotFoundException | SecurityException error) {
            return false;
        }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(OutlastRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception error) {
            return null;
        }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        Set<String> actual = new HashSet<>();
        for (int i = 0; i < array.length(); i++) {
            if (!actual.add(array.optString(i, ""))) return false;
        }
        return actual.equals(new HashSet<>(expected));
    }

    private static void verifyNativeLibraries(Context context, JSONObject manifest, List<String> blockers) {
        JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
        String nativeDir = context.getApplicationInfo().nativeLibraryDir;
        if (hashes == null || hashes.length() != OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
            blockers.add("Outlast SHA-256 native inventory is incomplete.");
            return;
        }
        for (String library : OutlastRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
            String expected = hashes.optString(library, "");
            if (!expected.matches("(?i)[0-9a-f]{64}")) {
                blockers.add("Outlast manifest has an invalid SHA-256 for " + library + ".");
                continue;
            }
            File file = nativeDir == null ? null : new File(nativeDir, library);
            try {
                if (file == null || !NativeElfInspector.isAarch64Elf(file)) {
                    blockers.add("Outlast native library is missing or not ELF64/AArch64: " + library);
                    continue;
                }
                if (!expected.equalsIgnoreCase(sha256(file))) blockers.add("Outlast native library SHA-256 mismatch: " + library);
            } catch (IOException error) {
                blockers.add("Could not verify Outlast native library: " + library);
            }
        }
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) if (count > 0) digest.update(buffer, 0, count);
            }
            StringBuilder result = new StringBuilder(64);
            for (byte value : digest.digest()) result.append(String.format(Locale.ROOT, "%02x", value & 0xff));
            return result.toString();
        } catch (java.security.NoSuchAlgorithmException error) {
            throw new IOException("SHA-256 is unavailable.", error);
        }
    }
}
