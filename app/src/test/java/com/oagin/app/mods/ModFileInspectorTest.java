package com.oagin.app.mods;

import org.junit.Test;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public class ModFileInspectorTest {
    @Test public void extractsPackageExtensionsCaseInsensitively() {
        assertEquals("pk3", ModFileInspector.extensionOf("BrutalDoom.PK3"));
        assertEquals("wad", ModFileInspector.extensionOf("/storage/games/DOOM2.WAD"));
        assertEquals("pk4", ModFileInspector.extensionOf("mod.pk4"));
    }

    @Test public void recognizesQuakeFamilyBspHeaders() {
        assertTrue(ModFileInspector.isRecognizedBspHeader(new byte[]{29, 0, 0, 0}, 4));
        assertTrue(ModFileInspector.isRecognizedBspHeader(new byte[]{38, 0, 0, 0}, 4));
        assertTrue(ModFileInspector.isRecognizedBspHeader(new byte[]{'B', 'S', 'P', '2'}, 4));
        assertTrue(ModFileInspector.isRecognizedBspHeader(new byte[]{'I', 'B', 'S', 'P', 46, 0, 0, 0}, 8));
        assertFalse(ModFileInspector.isRecognizedBspHeader(new byte[]{'I', 'B', 'S', 'P', 99, 0, 0, 0}, 8));
    }

    @Test public void recognizesSevenZipAndBuildGrpHeaders() {
        assertTrue(ModFileInspector.isSevenZipHeader(new byte[]{'7','z',(byte)0xbc,(byte)0xaf,0x27,0x1c}, 6));
        assertFalse(ModFileInspector.isSevenZipHeader(new byte[]{'7','z',0,0,0,0}, 6));
        byte[] grp = new byte[32];
        byte[] signature = "KenSilverman".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
        System.arraycopy(signature, 0, grp, 0, signature.length);
        grp[12] = 1; // one directory entry
        assertTrue(ModFileInspector.isBuildGrpHeader(grp, grp.length, grp.length));
        assertFalse(ModFileInspector.isBuildGrpHeader(grp, grp.length, 16));
    }

    @Test public void ignoresExtensionlessAndTrailingDotNames() {
        assertEquals("", ModFileInspector.extensionOf("README"));
        assertEquals("", ModFileInspector.extensionOf("mod."));
        assertEquals("", ModFileInspector.extensionOf("folder.with.dot/"));
    }
}
