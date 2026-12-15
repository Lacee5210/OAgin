# OAgin 0.5.57 — DOOM 3 BFG startup diagnostics

- Adds isolated-process logging for the DOOM 3 BFG Android Activity, JNI callback registration, render surface, native library loading, native initialization, native thread startup and shutdown.
- Adds uncaught Java exception logging from the dedicated `:doom3bfg` process to the existing OAgin diagnostic log, with an app-private fallback when shared storage is unavailable.
- Requires a non-zero native thread handle before the Activity marks DOOM 3 BFG as started.
- Resolves BFG startup diagnostic paths from the retained game-root field rather than a local variable from another Activity method.
- Adds a regression test that prevents the native-start method from referencing an out-of-scope game-data variable.
- Expands the package verifier to hash the new diagnostics source and require its DEX class.
- No engine source or native library was rebuilt. The existing independently verified ARM64 engine artifacts are reused by the package-only workflow.

**Device validation is still required.** The 0.5.57 package and static checks do not prove that the commercial game data reaches the menu or that gameplay works on the target phone. Keep the BFG device-smoke-test attestation false until that test is completed.
