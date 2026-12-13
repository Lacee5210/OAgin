package com.oagin.app.mods;

import java.util.Locale;

/** Small platform-independent helpers for game package filenames. */
public final class FileNameUtils {
    private FileNameUtils() { }

    public static String extensionOf(String name) {
        if (name == null) return "";
        int slash = Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\'));
        int dot = name.lastIndexOf('.');
        return dot <= slash || dot == name.length() - 1
                ? "" : name.substring(dot + 1).toLowerCase(Locale.ROOT);
    }
}
