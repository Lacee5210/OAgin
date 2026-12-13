package com.oagin.gzdoom.runtime;

/** Marker class for the optional native runtime module before upstream sources are imported. */
public final class RuntimeModuleMarker {
    private RuntimeModuleMarker() { }
    public static String moduleId() { return "oagin-gzdoom-runtime"; }
}
