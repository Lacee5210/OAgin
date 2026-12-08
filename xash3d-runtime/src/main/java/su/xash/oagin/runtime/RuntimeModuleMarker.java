package su.xash.oagin.runtime;

/** Build-time marker for the embedded Xash3D Android Activity module. */
public final class RuntimeModuleMarker {
    public static final String ENGINE_ID = "xash3d";
    public static final String STATE = "SDL_ACTIVITY_INTEGRATED_NATIVE_BUILD_REQUIRED";
    private RuntimeModuleMarker() { }
}
