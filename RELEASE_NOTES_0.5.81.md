# OAgin 0.5.81

- Lock the FTEQW game Activity and its native orientation callback to landscape; older archived `sys_orientation=portrait` settings can no longer rotate the game surface sideways.
- Set `sys_orientation landscape` in the packaged FTE configuration and record the requested orientation, enforced orientation, display rotation, configuration orientation and actual Surface dimensions.
- Keep the existing Quake/FTEQW ARM64 runtime unchanged; no FTEQW native rebuild is required.
- Reorder the DOOM 3 BFG Q3E JNI startup so stdout/stderr are created in the private `base/` directory before environment setup, backtrace registration, engine `dlopen/dlsym` and SDL initialization.
- Add native startup phase markers to the early BFG output streams and Android logcat.
- Validate `GetIDTechAPI` resolution and every required engine callback before calling through the dynamic interface, returning a controlled initialization error instead of dereferencing a missing function pointer.
- Rebuild only the DOOM 3 BFG ARM64 Core with the pinned NDK 28.2.13676358; all other successful engine artifacts, including FTEQW, are reused unchanged.
- Device confirmation is still required: Quake Enhanced must render upright in landscape, and DOOM 3 BFG must pass native initialization, renderer/menu, audio and input checks.
