package com.oagin.app.engine.outlast;

import org.junit.Test;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class OutlastDataCompatibilityTest {
    @Test
    public void recognizesWindows32ExecutableAsDiagnosticOnly() {
        assertTrue(OutlastDataCompatibility.isWindowsExecutablePath(
                "Outlast/Binaries/Win32/OLGame.exe"));
    }

    @Test
    public void recognizesWindows64ExecutableAsDiagnosticOnly() {
        assertTrue(OutlastDataCompatibility.isWindowsExecutablePath(
                "Binaries\\Win64\\OLGame.exe"));
    }

    @Test
    public void doesNotMistakeLinuxExecutableForWindows() {
        assertFalse(OutlastDataCompatibility.isWindowsExecutablePath(
                "Binaries/Linux/OLGame.x86_64"));
    }

    @Test
    public void rejectsUnrelatedExecutablesAndNullPaths() {
        assertFalse(OutlastDataCompatibility.isWindowsExecutablePath(
                "Binaries/Win64/OtherGame.exe"));
        assertFalse(OutlastDataCompatibility.isWindowsExecutablePath(null));
    }
}
