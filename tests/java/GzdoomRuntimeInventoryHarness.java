import com.oagin.app.engine.gzdoom.GzdoomRuntimeSpec;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class GzdoomRuntimeInventoryHarness {
    private static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        List<String> expected = GzdoomRuntimeSpec.REQUIRED_NATIVE_LIBRARY_FILES;
        check("the declared eight-library ELF inventory is valid",
                GzdoomRuntimeSpec.isValidNativeLibraryInventory(expected));

        List<String> sorted = new ArrayList<>(expected);
        Collections.sort(sorted);
        check("the sorted manifest inventory is order-independent",
                GzdoomRuntimeSpec.isValidNativeLibraryInventory(sorted));

        List<String> duplicate = new ArrayList<>(expected);
        duplicate.add(expected.get(0));
        check("duplicate native filenames are rejected",
                !GzdoomRuntimeSpec.isValidNativeLibraryInventory(duplicate));

        List<String> missingCxx = new ArrayList<>(expected);
        missingCxx.remove("libc++_shared.so");
        check("a missing shared C++ runtime is rejected",
                !GzdoomRuntimeSpec.isValidNativeLibraryInventory(missingCxx));

        check("System.loadLibrary tokens are not confused with ELF filenames",
                !GzdoomRuntimeSpec.isValidNativeLibraryInventory(GzdoomRuntimeSpec.REQUIRED_LIBRARIES));

        List<String> withUnexpected = new ArrayList<>(expected);
        withUnexpected.add("libSDL2.so");
        check("unexpected native basenames are rejected",
                !GzdoomRuntimeSpec.isValidNativeLibraryInventory(withUnexpected));

        check("the relocated SDL2 app2012 namespace is explicit",
                "com.oagin.gzdoom.sdl2012.SDLActivity".equals(GzdoomRuntimeSpec.SDL_ACTIVITY_CLASS));
        System.out.println("PASS: GZDoom loader and eight-file ARM64 inventory contracts are distinct and verified.");
    }
}
