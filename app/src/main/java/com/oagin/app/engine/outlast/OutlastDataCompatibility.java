package com.oagin.app.engine.outlast;

import java.util.Locale;

/** Identifies Windows-only Outlast executables without treating them as Linux game data. */
public final class OutlastDataCompatibility {
    private static final String[] WINDOWS_EXECUTABLES = {
            "binaries/win32/olgame.exe",
            "binaries/win64/olgame.exe"
    };

    private OutlastDataCompatibility() { }

    /**
     * Returns true only for the retail Windows executable path. This is a diagnostic hint;
     * it never makes the Windows installation eligible for the Linux ARM64 Core.
     */
    public static boolean isWindowsExecutablePath(String relativePath) {
        if (relativePath == null || relativePath.trim().isEmpty()) return false;
        String normalized = relativePath.replace('\\', '/').toLowerCase(Locale.ROOT);
        while (normalized.startsWith("./")) normalized = normalized.substring(2);
        for (String expected : WINDOWS_EXECUTABLES) {
            if (normalized.equals(expected) || normalized.endsWith("/" + expected)) return true;
        }
        return false;
    }
}
