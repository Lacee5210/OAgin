import com.oagin.app.engine.ioquake3.Ioquake3RuntimeSpec;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class Ioquake3RuntimeInventoryHarness {
    private static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        List<String> required = Ioquake3RuntimeSpec.REQUIRED_NATIVE_LIBRARIES;
        List<String> withSharedCxx = Arrays.asList(
                Ioquake3RuntimeSpec.ENGINE_SONAME,
                Ioquake3RuntimeSpec.SHARED_CXX_RUNTIME,
                Ioquake3RuntimeSpec.SDL_SONAME);

        check("the two required ioquake3 ELF libraries are accepted",
                Ioquake3RuntimeSpec.isValidNativeLibraryInventory(required));
        check("the unified libc++_shared.so addition is accepted",
                Ioquake3RuntimeSpec.isValidNativeLibraryInventory(withSharedCxx));
        check("manifest order does not affect inventory equality",
                Ioquake3RuntimeSpec.sameNativeLibraryInventory(required, Arrays.asList(
                        Ioquake3RuntimeSpec.ENGINE_SONAME, Ioquake3RuntimeSpec.SDL_SONAME)));
        check("required and optional inventories compare as different sets",
                !Ioquake3RuntimeSpec.sameNativeLibraryInventory(required, withSharedCxx));
        check("missing ioquake3 engine library is rejected",
                !Ioquake3RuntimeSpec.isValidNativeLibraryInventory(
                        Collections.singletonList(Ioquake3RuntimeSpec.SDL_SONAME)));
        check("unsupported native libraries are rejected",
                !Ioquake3RuntimeSpec.isValidNativeLibraryInventory(Arrays.asList(
                        Ioquake3RuntimeSpec.SDL_SONAME, Ioquake3RuntimeSpec.ENGINE_SONAME, "libSDL2.so")));
        check("duplicate native filenames are rejected",
                !Ioquake3RuntimeSpec.isValidNativeLibraryInventory(Arrays.asList(
                        Ioquake3RuntimeSpec.SDL_SONAME, Ioquake3RuntimeSpec.ENGINE_SONAME,
                        Ioquake3RuntimeSpec.SDL_SONAME)));
        System.out.println("PASS: ioquake3 required and optional ARM64 native-library inventories are verified.");
    }
}
