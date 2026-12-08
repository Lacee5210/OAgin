package org.libsdl.app;

/**
 * Compile-only placeholder for the OAgin-owned XashActivity wrapper.
 * The pinned SDL 2.32.8 implementation replaces this file during the verified
 * upstream import. This stub is not a usable SDL runtime and must never be
 * marked ready; the provenance manifest keeps sdlJavaSourcesImported=false.
 */
import android.app.Activity;
import android.os.Bundle;

public class SDLActivity extends Activity {
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
    }

    protected String[] getLibraries() {
        return new String[0];
    }

    protected String[] getArguments() {
        return new String[0];
    }

    protected static void nativeSetenv(String name, String value) {
    }

    protected void onDestroy() {
        super.onDestroy();
    }
}
