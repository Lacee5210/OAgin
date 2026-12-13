package com.oagin.app.engine.serioussam;

import android.app.Activity;
import android.content.Context;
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
import java.util.List;

/** Fail-closed provenance and native-library checks. Source integration is not treated as a built runtime. */
public final class SeriousSamRuntimeStatus {
    public final boolean ready;
    public final List<String> blockers;
    public final List<String> warnings;
    public final String nativeLibraryDirectory;

    private SeriousSamRuntimeStatus(List<String> blockers, List<String> warnings, String nativeDirectory) {
        this.blockers = Collections.unmodifiableList(new ArrayList<>(blockers));
        this.warnings = Collections.unmodifiableList(new ArrayList<>(warnings));
        this.ready = blockers.isEmpty();
        this.nativeLibraryDirectory = nativeDirectory == null ? "" : nativeDirectory;
    }

    public static SeriousSamRuntimeStatus inspect(Context context) {
        List<String> blockers = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        if (context == null) {
            blockers.add("Android application context is not initialized.");
            return new SeriousSamRuntimeStatus(blockers, warnings, "");
        }
        if (Build.VERSION.SDK_INT < SeriousSamRuntimeSpec.MIN_ANDROID_API) {
            blockers.add("Serious Sam requires Android 10 (API 29) or newer.");
        }
        boolean arm64 = false;
        for (String abi : Build.SUPPORTED_ABIS) if ("arm64-v8a".equals(abi)) arm64 = true;
        if (!arm64) blockers.add("Serious Sam runtime requires an arm64-v8a device.");
        if (!isActivityAvailable(context)) blockers.add("Serious Sam Android Activity is not packaged.");

        JSONObject manifest = readManifest(context);
        if (manifest == null) {
            blockers.add("Serious Sam provenance manifest is missing or invalid.");
        } else {
            if (manifest.optInt("schemaVersion", -1) != 1) blockers.add("Serious Sam provenance schema is unsupported.");
            if (!"24f35054cbb5fec0c5041bec953ddddbb34f6623276705684c902de98ffbc3ea".equalsIgnoreCase(
                    manifest.optString("sourceArchiveSha256", ""))) {
                blockers.add("Serious Sam upstream source provenance does not match the reviewed archive.");
            }
            if (!SeriousSamRuntimeSpec.JNI_PACKAGE.equals(manifest.optString("jniPackage", ""))) {
                blockers.add("Serious Sam JNI namespace differs from the application adapter.");
            }
            if (!"arm64-v8a".equals(manifest.optString("nativeBuildAbi", ""))) blockers.add("Serious Sam ARM64 ABI is not recorded.");
            if (!manifest.optBoolean("nativeBuildCompleted", false)) blockers.add("Serious Sam Android ARM64 native build has not completed and passed verification.");
            if (!manifest.optBoolean("native16kAligned", false)) blockers.add("Serious Sam native libraries have not passed 16 KB ELF alignment checks.");
            if (!manifest.optBoolean("androidApi29Verified", false)) blockers.add("Serious Sam Android API 29 build has not been verified.");
            if (manifest.optBoolean("commercialGameDataBundled", true)) blockers.add("Commercial Serious Sam GRO game data must not be bundled.");
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesExpected"), SeriousSamRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("Serious Sam expected native library inventory differs from the runtime contract.");
            }
            if (!sameInventory(manifest.optJSONArray("nativeLibrariesPackaged"), SeriousSamRuntimeSpec.REQUIRED_NATIVE_LIBRARIES)) {
                blockers.add("Serious Sam ARM64 native library package inventory is incomplete.");
            }
            if (manifest.optBoolean("nativeBuildCompleted", false)) {
                JSONObject hashes = manifest.optJSONObject("nativeLibrarySha256");
                if (hashes == null || hashes.length() != SeriousSamRuntimeSpec.REQUIRED_NATIVE_LIBRARIES.size()) {
                    blockers.add("Serious Sam native library SHA-256 manifest is incomplete.");
                } else {
                    String nativeDir = context.getApplicationInfo().nativeLibraryDir;
                    for (String library : SeriousSamRuntimeSpec.REQUIRED_NATIVE_LIBRARIES) {
                        String expected = hashes.optString(library, "");
                        File file = nativeDir == null ? null : new File(nativeDir, library);
                        try {
                            if (!expected.matches("(?i)[0-9a-f]{64}") || !NativeElfInspector.isAarch64Elf(file)) {
                                blockers.add("Serious Sam AArch64 ELF is missing or invalid: " + library);
                            } else if (!expected.equalsIgnoreCase(sha256(file))) {
                                blockers.add("Serious Sam native library hash mismatch: " + library);
                            }
                        } catch (IOException e) {
                            blockers.add("Could not verify Serious Sam native library: " + library);
                        }
                    }
                }
            }
            if (!manifest.optBoolean("androidDeviceSmokeTested", false)) warnings.add("No physical Android device smoke test has been recorded.");
        }
        return new SeriousSamRuntimeStatus(blockers, warnings, context.getApplicationInfo().nativeLibraryDir);
    }

    public String summary() {
        return ready ? "Serious Sam ARM64 runtime verified" : "Serious Sam runtime not ready: "
                + (blockers.isEmpty() ? "verification incomplete" : blockers.get(0));
    }

    private static boolean isActivityAvailable(Context context) {
        try {
            Class<?> activity = Class.forName(SeriousSamRuntimeSpec.GAME_ACTIVITY, false, context.getClassLoader());
            return Activity.class.isAssignableFrom(activity);
        } catch (ClassNotFoundException | LinkageError | SecurityException e) { return false; }
    }

    private static JSONObject readManifest(Context context) {
        try (InputStream input = context.getAssets().open(SeriousSamRuntimeSpec.PROVENANCE_ASSET);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) if (count > 0) output.write(buffer, 0, count);
            return new JSONObject(output.toString("UTF-8"));
        } catch (Exception e) { return null; }
    }

    private static boolean sameInventory(JSONArray array, List<String> expected) {
        if (array == null || array.length() != expected.size()) return false;
        java.util.Set<String> found = new java.util.HashSet<>();
        for (int i = 0; i < array.length(); i++) {
            String value = array.optString(i, "");
            if (value.isEmpty() || !found.add(value)) return false;
        }
        return found.equals(new java.util.HashSet<>(expected));
    }

    private static String sha256(File file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = new FileInputStream(file)) {
                byte[] buffer = new byte[128 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
            }
            StringBuilder output = new StringBuilder(64);
            for (byte value : digest.digest()) output.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
            return output.toString();
        } catch (java.security.NoSuchAlgorithmException e) { throw new IOException("SHA-256 is unavailable.", e); }
    }
}
