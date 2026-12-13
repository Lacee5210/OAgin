package com.oagin.app.engine.quake4;

import org.junit.Test;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

/** Pure contract tests for the independently built Quake 4 runtime. */
public class Quake4RuntimeSpecTest {
    @Test
    public void identifiesTheQuake4EngineWithoutAliasingDhewm3() {
        assertEquals("idtech4", Quake4RuntimeSpec.ENGINE_ID);
        assertEquals("quake4", Quake4RuntimeSpec.GAME_ID);
        assertFalse(Quake4RuntimeSpec.ENGINE_ID.equals("dhewm3"));
    }

    @Test
    public void declaresSevenUniqueArm64NativeLibraries() {
        List<String> libraries = Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES;
        assertEquals(7, libraries.size());
        assertEquals(libraries.size(), new HashSet<>(libraries).size());
        assertTrue(libraries.contains("libquake4.so"));
        assertTrue(libraries.contains("librenderer-gles_arm64.so"));
        assertTrue(libraries.contains("libgame-sp_arm64.so"));
        assertTrue(libraries.contains("libgame-mp_arm64.so"));
        assertTrue(libraries.contains("libc++_q4.so"));
    }

    @Test
    public void requiresTheCompleteTwentyTwoArchiveRetailInventory() {
        List<String> archives = Quake4RuntimeSpec.REQUIRED_RETAIL_PK4;
        assertEquals(22, archives.size());
        Set<String> unique = new HashSet<>(archives);
        assertEquals(22, unique.size());
        for (int i = 1; i <= 22; i++) {
            assertTrue(unique.contains(String.format(java.util.Locale.ROOT, "pak%03d.pk4", i)));
        }
        assertEquals("pak001.pk4", archives.get(0));
        assertEquals("pak022.pk4", archives.get(21));
    }

    @Test
    public void separatesSdlJavaAndGameActivityNamespaces() {
        assertEquals("com.oagin.openq4.OpenQ4Activity", Quake4RuntimeSpec.GAME_ACTIVITY);
        assertEquals("com.oagin.openq4.sdl.SDLActivity", Quake4RuntimeSpec.SDL_ACTIVITY_CLASS);
        assertEquals("com.oagin.openq4.sdl", Quake4RuntimeSpec.SDL_JAVA_PACKAGE);
    }
}
