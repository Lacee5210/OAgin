from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Quake4IntegrationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_per_engine_lfs_materialization_block_has_valid_shell_and_python_syntax(self):
        import ast
        import subprocess
        import textwrap

        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        block = workflow.split(
            "      - name: Materialize and verify exact Git LFS inputs for this commit\n", 1
        )[1].split(
            "\n      - name: Restore Quake 4 tracked sources without deleting incremental caches", 1
        )[0]
        self.assertIn("        run: |\n", block)
        script = textwrap.dedent(block.split("        run: |\n", 1)[1])
        syntax = subprocess.run(
            ["bash", "-n"], input=script, text=True, capture_output=True, check=False
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

        marker = "python3 - <<'PY'\n"
        self.assertEqual(script.count(marker), 1)
        embedded_python = script.split(marker, 1)[1].split("\nPY\n", 1)[0]
        ast.parse(embedded_python)


    def test_quake4_is_a_real_runtime_module_and_release_version_is_bumped(self):
        settings = self.read("settings.gradle")
        app = self.read("app/build.gradle")
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        self.assertIn("':quake4-runtime'", settings)
        self.assertIn("implementation project(':quake4-runtime')", app)
        self.assertIn("versionCode 127", app)
        self.assertIn("versionName '0.5.119'", app)
        self.assertIn("useLegacyPackaging = true", app)
        self.assertIn("new Quake4RuntimeAdapter()", registry)
        self.assertNotIn('descriptor("idtech4"', registry)

    def test_quake4_apk_and_installed_core_native_hashes_are_synchronized_package_only(self):
        import json

        artifact_runs = json.loads(self.read(".oagin-engine-artifact-runs.json"))
        marker = {}
        for line in self.read(".oagin-build-engine-matrix").splitlines():
            key, separator, value = line.partition("=")
            if separator:
                marker[key.strip()] = value.strip()
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        package_workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        version = self.read("app/build.gradle")

        self.assertIn("versionCode 126", version)
        self.assertIn("versionName '0.5.118'", version)
        # The manifest pairing is invariant in both package-only and isolated
        # Quake 4 builds; the matrix marker is intentionally per-run.
        self.assertIn(marker.get("engine"), (
            "package", "quake4", "chocolate-doom", "uhexen2", "serioussam",
            "quakespasm", "ioquake3", "dhewm3", "yamagi", "fteqw", "gzdoom",
            "openjk", "outlast", "rtcw", "doom3bfg", "nfsmw-xbox", "nfsmw-pc",
        ))
        # Follow the verified Core selected by the artifact manifest; Actions run IDs
        # are immutable per build but change whenever a new Core is published.
        self.assertGreater(artifact_runs["quake4"], 0)
        self.assertIn("0.5.119", artifact_runs["package_request"])
        self.assertIn(str(artifact_runs["quake4"]), artifact_runs["package_request"])
        self.assertIn('new File(nativeDir, name)', status)
        self.assertIn('manifest.optJSONObject("nativeLibrarySha256")', status)
        self.assertIn("Restore thirteen independently built ARM64 engine artifacts", package_workflow)
        self.assertIn("scripts/download_engine_release_artifact.py", package_workflow)
        self.assertIn("git clean -ffdx -e /.cache/", package_workflow)
        self.assertIn("Assemble combined ARM64 debug APK", package_workflow)
        self.assertIn("verify_oagin_arm64_apk.py", package_workflow)

    def test_quake4_archives_only_a_confirmed_stale_display_recovery_journal(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        recovery = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4SettingsRecovery.java")
        self.assertIn("Quake4SettingsRecovery.archivePreviousFailedDisplayRecovery(user)", host)
        self.assertIn("QUAKE4_SETTINGS_RECOVERY_ARCHIVED", host)
        self.assertIn("FATAL: Settings display recovery failed:", recovery)
        self.assertIn("FATAL: Settings startup recovery failed:", recovery)
        self.assertIn("renderer startup phase: R_InitOpenGL", recovery)
        self.assertIn("ui-settings-recovery.failed-", recovery)
        self.assertIn("StandardCopyOption.ATOMIC_MOVE", recovery)
        self.assertIn("Files.isSymbolicLink", recovery)
        self.assertIn("openq4.log", recovery)

    def test_quake4_menu_touch_reaches_native_sdl3_without_a_java_overlay_intercept(self):
        sdl = self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLActivity.java")
        surface = self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        coordinates = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java")

        self.assertNotIn("OaginTouchControlsView", sdl)
        self.assertNotIn("mOaginTouchControls", sdl)
        self.assertNotIn("OaginTouchControlsView", host)
        self.assertNotIn("setCursorVisibleForActiveView", sdl)
        self.assertIn("SDLActivity.onNativeTouch(touchDevId, pointerId, action, x, y, p)", surface)
        self.assertIn('setEnvironmentVariable("SDL_TOUCH_MOUSE_EVENTS", "0")', host)
        self.assertIn('setEnvironmentVariable("SDL_MOUSE_TOUCH_EVENTS", "0")', host)
        self.assertIn('setEnvironmentVariable("ALSOFT_DRIVERS", "opensl")', host)
        self.assertIn('"s_useOpenAL", "1"', host)
        self.assertIn('"s_muteUnfocused", "0"', host)
        self.assertIn("SDL_TOUCH_MOUSE_EVENTS=0 SDL_MOUSE_TOUCH_EVENTS=0", host)
        self.assertIn("ALSOFT_DRIVERS=opensl", host)
        self.assertIn('setEnvironmentVariable("SDL_EVENT_LOGGING", "2")', host)
        self.assertIn("QUAKE4_INPUT_AUDIO_POLICY", host)
        self.assertIn('setEnvironmentVariable("ALSOFT_LOGLEVEL", "3")', host)
        self.assertIn('new File(logs, "openal-soft.log").getAbsolutePath()', host)
        self.assertIn("logAndroidAudioDevices()", host)
        self.assertIn("setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);", host)
        self.assertIn("QUAKE4_MEDIA_VOLUME_CONTROL_STREAM", host)
        self.assertIn("QUAKE4_ANDROID_MEDIA_MUTED", host)
        self.assertIn("import com.oagin.quake4.Quake4TouchCoordinates;", surface)
        self.assertIn("getNormalizedSurfaceCoordinate(x, true)", surface)
        self.assertIn("getNormalizedSurfaceCoordinate(y, false)", surface)
        self.assertIn("QUAKE4_SDL_TOUCH_EVENT", surface)
        self.assertIn("Quake4TouchCoordinates.normalize(coordinate, surfaceExtent)", surface)
        self.assertIn("normalization=surface-local", surface)
        self.assertIn("rootView=", surface)
        self.assertIn("surfaceOffsetInRoot=", surface)
        self.assertNotIn("nativeWindow=", surface)
        normalization = surface.split("private float getNormalizedSurfaceCoordinate(", 1)[1].split(
            "private void logOaginTouchEvent(", 1
        )[0]
        self.assertIn("Math.round(horizontal ? mWidth : mHeight)", normalization)
        self.assertNotIn("getRootView()", normalization)
        self.assertNotIn("getLocationOnScreen", normalization)
        self.assertIn('"in_touchscreen", "1"', host)
        self.assertIn('"s_noSound", "0"', host)
        self.assertIn('"s_volume", "0.5"', host)
        self.assertIn("musicStreamVolume=", host)
        self.assertIn("musicStreamMax=", host)
        self.assertIn("musicActive=", host)
        self.assertIn("SDL_EVENT_FINGER_DOWN", self.read("docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md"))
        self.assertIn("patch_quake4_sdl_surface_touch_coords.py", builder)
        self.assertNotIn("patch_quake4_sdl_touch_controls.py", builder)
        self.assertIn("class Quake4TouchCoordinates", coordinates)


    def test_quake4_native_touch_menu_route_is_independent_of_physical_mouse_preference(self):
        import subprocess
        import sys
        import tempfile
        import textwrap

        patcher = ROOT / "tools/patch_quake4_android_touch_menu_route.py"
        patcher_source = patcher.read_text(encoding="utf-8")
        self.assertIn("Session_MenuInputGUI()", patcher_source)
        self.assertIn("MenuInputGUI() const", patcher_source)
        self.assertIn("android-touch-menu-event-consumer-v9", patcher_source)
        self.assertIn("MENU_POINTER_FUNCTION", patcher_source)
        fixture = textwrap.dedent("""
            bool Sys_SDL_IsGameWindowFocused(void) {
                if (s_sdlAppInBackground || !s_sdlVideoReferenceHeld || s_sdlWindow == NULL) {
                    return false;
                }
                const SDL_WindowFlags flags = SDL_GetWindowFlags(s_sdlWindow);
                return (flags & SDL_WINDOW_INPUT_FOCUS) != 0 &&
                    (flags & (SDL_WINDOW_HIDDEN | SDL_WINDOW_MINIMIZED)) == 0;
            }

            static bool SDL3_ShouldRouteMenuMouse(void) {
                if (!s_sdlWindow || !win32.in_mouse.GetBool()
                        || (SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_HIDDEN)) {
                    return false;
                }
                return (session != NULL && session->IsGUIActive())
                        || (console != NULL && console->Active());
            }


            static idUserInterface *SDL3_GetActiveMenuGui(void) {
                if (RetainedUI_IsOpen()) return NULL;
                return ( session != NULL ) ? Session_MenuInputGUI() : NULL;
            }

            static void SDL3_QueueMouseButtonEvent(int key, bool down, int eventTime, bool pollState) {
                if (key == 0) {
                    return;
                }
                if (!SDL3_QueueRetainedKey(key,down,false,4096+key,eventTime))
                    Sys_QueEvent(eventTime, SE_KEY, key, down ? 1 : 0, 0, NULL);
                if (pollState) {
                    SDL3_QueueMouseInput(M_ACTION1 + (key - K_MOUSE1), down ? 1 : 0, eventTime);
                }
            }

            static void SDL3_HandleFingerEvent(const SDL_TouchFingerEvent &event, int eventTime) {
                if (!in_touchscreen.GetBool() || !s_sdlWindow) {
                    return;
                }
                const SDL_WindowID windowId = SDL_GetWindowID(s_sdlWindow);
                if (event.windowID != 0 && windowId != 0 && event.windowID != windowId) {
                    return;
                }
                const bool down = event.type == SDL_EVENT_FINGER_DOWN;
                const bool up = event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED;
                const bool motion = event.type == SDL_EVENT_FINGER_MOTION;
            #if defined(__ANDROID__) && !defined(OPENQ4_SIGMATOUCH)
                const androidTouchPhase_t phase = down ? ANDROID_TOUCH_DOWN :
                    event.type == SDL_EVENT_FINGER_CANCELED ? ANDROID_TOUCH_CANCEL : up ? ANDROID_TOUCH_UP : ANDROID_TOUCH_MOVE;
                if (AndroidTouchControls_HandleFinger(phase, static_cast<long long>(event.touchID),
                        static_cast<long long>(event.fingerID), event.x, event.y)) return;
            #endif
                if (down) {
                    if (s_touchscreenFingerActive) {
                        return;
                    }
                    s_touchscreenFingerActive = true;
                    s_touchscreenFingerId = event.fingerID;
                    s_touchscreenDeviceId = event.touchID;
                } else if (!s_touchscreenFingerActive || event.fingerID != s_touchscreenFingerId || event.touchID != s_touchscreenDeviceId) {
                    return;
                }
                idKeyInput::NotePointerSource(true);
                int windowWidth = SCREEN_WIDTH;
                int windowHeight = SCREEN_HEIGHT;
                (void)SDL_GetWindowSize(s_sdlWindow, &windowWidth, &windowHeight);
                const float windowMouseX = event.x * static_cast<float>(windowWidth);
                const float windowMouseY = event.y * static_cast<float>(windowHeight);
                int dx = 0;
                int dy = 0;
                const bool routed = SDL3_ShouldRouteMenuMouse() && SDL3_SetRoutedCursorFromWindowPosition(windowMouseX, windowMouseY, dx, dy);
                if (motion && routed && !RetainedUI_IsOpen() && !(console && console->Active())) {
                    Sys_QueEvent(eventTime, SE_MOUSE, 0, 0, 0, NULL);
                }
                if (down || up) {
                    const bool acceptsLoadingInput = openQ4_AcceptingLoadingContinueInput();
                    const bool wasPressed = (s_sdlRoutedMouseButtonDownMask & 1u) != 0u;
                    if (routed || acceptsLoadingInput || (up && wasPressed))
                        SDL3_QueueMouseButtonEvent(K_MOUSE1, down, eventTime, routed);
                }
            }
        """).replace("    ", "\t")

        event_loop_fixture = (
            "void idEventLoop::ProcessEvent( sysEvent_t ev ) {\n"
            "\tidScopedEventPayload payload( ev, true );\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "\tif ( ev.evType == SE_KEY ) { idKeyInput::PreliminaryKeyEvent( ev.evValue, ev.evValue2 != 0 ); }\n"
            "\tif ( ev.evType == SE_CONSOLE ) { return; }\n"
            "\telse {\n"
            "\t\tsession->ProcessEvent( &ev );\n"
            "\t}\n"
            "}\n"
        )
        session_menu_fixture = (
            "idUserInterface *idSessionLocal::MenuInputGUI() const {\n"
            "\tif ( guiTest != NULL ) return guiTest;\n"
            "\tif ( guiRetainedHome != NULL && guiActive != NULL && guiActive == guiMainMenu ) return guiRetainedHome;\n"
            "\tif ( RetainedMultiplayerCovers() && guiRetainedMultiplayer != NULL ) return guiRetainedMultiplayer;\n"
            "\treturn guiActive;\n"
            "}\n"
            "idUserInterface *Session_MenuInputGUI( void ) {\n"
            "\treturn sessLocal.MenuInputGUI();\n"
            "}\n"
            "void idSessionLocal::MenuEvent( const sysEvent_t *event ) {\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "\tconst char *menuCommand;\n"
            "\tif ( guiActive == NULL ) {\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( RetainedSubpageEvent( event ) ) {\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( guiRetainedHome != NULL && guiActive == guiMainMenu ) {\n"
            "\t\tif ( RetainedHomeInputBlocked() ) {\n"
            "\t\t\treturn;\n"
            "\t\t}\n"
            "\t\tmenuCommand = guiRetainedHome->HandleEvent( event, common->GetPresentationTime() );\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( RetainedMultiplayerCovers() ) {\n"
            "\t\tidUserInterface *card = guiRetainedMultiplayer;\n"
            "\t\tmenuCommand = card->HandleEvent( event, common->GetPresentationTime() );\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( RetainedControlsKey( event ) ) {\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tmenuCommand = guiActive->HandleEvent( event, common->GetPresentationTime() );\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "}\n"
        )
        session_header_fixture = (
            "class idUserInterface {};\n"
            "idUserInterface * Session_MenuInputGUI( void );\n"
        )
        session_local_header_fixture = (
            "class idSessionLocal {\n"
            "public:\n"
            "\tidUserInterface * MenuInputGUI() const;\n"
            "\tbool RetainedMultiplayerCovers() const;\n"
            "};\n"
        )

        retained_fixture = textwrap.dedent("""
            bool RetainedUI_ProcessEvent(const sysEvent_s* event) {
                const bool transport = event && event->evType == SE_RETAINED_UI;
                retainedUIInput_t decoded;
                const bool ready = RetainedUI_IsOpen() && PreviewInputReady();
                if (!RetainedUI_IsOpen() || !runtime) return transport;
                return true;
            }
        """).replace("    ", "\t")
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-touch-menu-") as temporary:
            root = Path(temporary)
            backend = root / "src/sys/sdl3/sdl3_backend.cpp"
            retained = root / "src/ui/RetainedUI.cpp"
            event_loop = root / "src/framework/EventLoop.cpp"
            session_menu = root / "src/framework/Session_menu.cpp"
            session_header = root / "src/framework/Session.h"
            session_local_header = root / "src/framework/Session_local.h"
            backend.parent.mkdir(parents=True)
            retained.parent.mkdir(parents=True)
            event_loop.parent.mkdir(parents=True, exist_ok=True)
            session_menu.parent.mkdir(parents=True, exist_ok=True)
            session_header.parent.mkdir(parents=True, exist_ok=True)
            backend.write_text(fixture, encoding="utf-8")
            retained.write_text(retained_fixture, encoding="utf-8")
            event_loop.write_text(event_loop_fixture, encoding="utf-8")
            session_menu.write_text(session_menu_fixture, encoding="utf-8")
            session_header.write_text(session_header_fixture, encoding="utf-8")
            session_local_header.write_text(session_local_header_fixture, encoding="utf-8")
            command = [sys.executable, str(patcher), "--source", str(root)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)

            patched = backend.read_text(encoding="utf-8")
            retained_patched = retained.read_text(encoding="utf-8")
            focus_start = patched.index("bool Sys_SDL_IsGameWindowFocused(void) {")
            focus_open = patched.index("{", focus_start)
            focus_depth = 0
            focus_end = None
            for focus_index in range(focus_open, len(patched)):
                if patched[focus_index] == "{":
                    focus_depth += 1
                elif patched[focus_index] == "}":
                    focus_depth -= 1
                    if focus_depth == 0:
                        focus_end = focus_index + 1
                        break
            self.assertIsNotNone(focus_end, "The patched SDL focus function must have balanced braces.")
            focus_function = patched[focus_start:focus_end]
            self.assertEqual(1, patched.count("OAGIN_ANDROID_SURFACE_FOCUS_V1"))
            android_focus = focus_function.split("#if defined(__ANDROID__)", 1)[1].split("#else", 1)[0]
            desktop_focus = focus_function.split("#else", 1)[1].split("#endif", 1)[0]
            self.assertIn("SDL_GetAtomicInt(&s_sdlAppBackgrounded) == 0", android_focus)
            self.assertNotIn("SDL_GetWindowFlags", android_focus)
            android_focus_code = "\n".join(
                line for line in android_focus.splitlines()
                if not line.lstrip().startswith("//")
            )
            self.assertNotIn("SDL_WINDOW_HIDDEN", android_focus_code)
            self.assertIn("SDL_WINDOW_INPUT_FOCUS", desktop_focus)
            self.assertIn("SDL_WINDOW_HIDDEN | SDL_WINDOW_MINIMIZED", desktop_focus)
            mouse = patched.split("static bool SDL3_ShouldRouteMenuMouse(void)", 1)[1].split(
                "static bool SDL3_ShouldRouteMenuTouch(void)", 1
            )[0]
            touch = patched.split("static bool SDL3_ShouldRouteMenuTouch(void)", 1)[1].split(
                "static void SDL3_LogAndroidTouchRoute(", 1
            )[0]
            finger = patched.split("static void SDL3_HandleFingerEvent", 1)[1]

            self.assertIn("!win32.in_mouse.GetBool()", mouse)
            self.assertIn("OAGIN_ANDROID_TOUCH_MENU_ROUTE_V3", touch)
            self.assertNotIn("in_mouse.GetBool()", touch)
            self.assertIn("#if !defined(__ANDROID__)", touch)
            hidden_guard = touch.split("#if !defined(__ANDROID__)", 1)[1].split("#endif", 1)[0]
            self.assertIn("SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_HIDDEN", hidden_guard)
            self.assertNotIn("SDL3_IsLoadingOrInitScreen", patched)
            self.assertIn("session != NULL && session->IsGUIActive()", touch)
            self.assertIn("console != NULL && console->Active()", touch)
            self.assertIn("SDL3_ShouldRouteMenuTouch()", finger)
            self.assertNotIn("SDL3_ShouldRouteMenuMouse()", finger)
            self.assertIn("OAGIN_TOUCH_ROUTE_V3 stage=%s", patched)
            self.assertIn('"click-queued"', finger)
            self.assertIn('"menu-route-rejected"', finger)
            self.assertIn('(SDL3_LogAndroidTouchRoute("click-queued", event, touchRoute, routed, windowMouseX, windowMouseY), SDL3_QueueMouseButtonEvent(', finger)
            self.assertIn("if (routed || acceptsLoadingInput || (up && wasPressed))", finger)
            self.assertNotIn('"click-suppressed"', finger)
            self.assertEqual(1, patched.count("OAGIN_ANDROID_TOUCH_MENU_ROUTE_V3"))
            self.assertEqual(1, patched.count("OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V3"))
            self.assertIn("OAGIN_TOUCH_RETAINED_INPUT_V1", retained_patched)
            self.assertIn("inputSuspended", retained_patched)
            self.assertEqual(1, retained_patched.count("OAGIN_TOUCH_RETAINED_INPUT_V1"))
            self.assertIn("OAGIN_TOUCH_QUEUE_V1", patched)
            self.assertIn("retainedKey ? \"retained-key\" : \"event-loop\"", patched)
            event_loop_patched = event_loop.read_text(encoding="utf-8")
            menu_patched = session_menu.read_text(encoding="utf-8")
            self.assertIn("OAGIN_TOUCH_EVENTLOOP_V2 stage=dequeue", event_loop_patched)
            self.assertIn("OAGIN_TOUCH_EVENTLOOP_V2 stage=session-return down=%d", event_loop_patched)
            self.assertIn("\t\tsession->ProcessEvent( &ev );", event_loop_patched)
            self.assertNotIn(r"\t\tsession->ProcessEvent", event_loop_patched)
            self.assertIn("OAGIN_TOUCH_MENU_V1 stage=%s down=%d", menu_patched)
            self.assertIn('Session_LogAndroidTouchMenuV1("home-handoff-blocked"', menu_patched)
            self.assertIn('Session_LogAndroidTouchMenuV1("legacy-result"', menu_patched)
            self.assertIn('Session_LogAndroidTouchMenuV1("entry"', menu_patched)
            # Four non-entry guards intentionally remain untouched: the real
            # pinned MenuEvent body has multiple identical guard statements.
            self.assertEqual(5, menu_patched.count("if (!NativeInput_SessionCurrent()) return;"))
            self.assertEqual(1, menu_patched.count('Session_LogAndroidTouchMenuV1("entry"'))
            self.assertEqual(1, event_loop_patched.count("OAGIN_ANDROID_TOUCH_EVENTLOOP_DIAGNOSTICS_V2"))
            self.assertEqual(1, menu_patched.count("OAGIN_ANDROID_TOUCH_MENU_DIAGNOSTICS_V1"))
            self.assertIn("Session_MenuInputGUI()", backend.read_text(encoding="utf-8"))
            self.assertNotIn("session->GetActiveGUI()", backend.read_text(encoding="utf-8"))
            self.assertIn("idSessionLocal::MenuInputGUI() const", menu_patched)
            self.assertIn("if ( guiRetainedHome != NULL && guiActive != NULL && guiActive == guiMainMenu )", menu_patched)
            self.assertIn("if ( RetainedMultiplayerCovers() && guiRetainedMultiplayer != NULL )", menu_patched)
            self.assertIn("return sessLocal.MenuInputGUI();", menu_patched)
            session_header_patched = session_header.read_text(encoding="utf-8")
            session_local_header_patched = session_local_header.read_text(encoding="utf-8")
            self.assertTrue(session_header_patched.startswith(session_header_fixture.rstrip()))
            self.assertTrue(session_local_header_patched.startswith(session_local_header_fixture.rstrip()))
            self.assertEqual(1, session_header_patched.count("OAGIN_ANDROID_TOUCH_SESSION_HEADER_V1"))
            self.assertEqual(1, session_local_header_patched.count("OAGIN_ANDROID_TOUCH_SESSION_LOCAL_HEADER_V1"))
            self.assertNotIn("GetMenuInputGUI", session_header_patched + session_local_header_patched)
            self.assertNotIn("virtual idUserInterface *", session_header_patched + session_local_header_patched)



    def test_quake4_android_surface_focus_policy_compiles_and_obeys_activity_lifecycle(self):
        import importlib.util
        import shutil
        import subprocess
        import sys
        import tempfile
        import textwrap

        patcher_path = ROOT / "tools/patch_quake4_android_touch_menu_route.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_focus_policy_patcher", patcher_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        upstream = textwrap.dedent("""
            bool Sys_SDL_IsGameWindowFocused(void) {
                if (s_sdlAppInBackground || !s_sdlVideoReferenceHeld || s_sdlWindow == NULL) {
                    return false;
                }
                const SDL_WindowFlags flags = SDL_GetWindowFlags(s_sdlWindow);
                return (flags & SDL_WINDOW_INPUT_FOCUS) != 0 &&
                    (flags & (SDL_WINDOW_HIDDEN | SDL_WINDOW_MINIMIZED)) == 0;
            }
        """)
        generated = module.transform_android_window_focus(upstream)
        self.assertEqual(generated, module.transform_android_window_focus(generated))
        self.assertEqual(1, generated.count("OAGIN_ANDROID_SURFACE_FOCUS_V1"))

        compiler = shutil.which("clang++") or shutil.which("g++") or shutil.which("c++")
        if compiler is None:
            self.skipTest("No host C++ compiler is installed for the native focus-policy behavior test.")

        support = r"""
#include <cassert>
#include <cstddef>
using SDL_WindowFlags = unsigned int;
static constexpr SDL_WindowFlags SDL_WINDOW_INPUT_FOCUS = 1u;
static constexpr SDL_WindowFlags SDL_WINDOW_HIDDEN = 2u;
static constexpr SDL_WindowFlags SDL_WINDOW_MINIMIZED = 4u;
static bool s_sdlAppInBackground = false;
static bool s_sdlVideoReferenceHeld = true;
static int windowStorage = 1;
static int* s_sdlWindow = &windowStorage;
static int s_sdlAppBackgrounded = 0;
static SDL_WindowFlags currentWindowFlags = 0;
static int SDL_GetAtomicInt(int* value) { return *value; }
static SDL_WindowFlags SDL_GetWindowFlags(int*) { return currentWindowFlags; }
"""
        main = r"""
int main() {
    s_sdlAppInBackground = false;
    s_sdlVideoReferenceHeld = true;
    s_sdlWindow = &windowStorage;
    s_sdlAppBackgrounded = 0;
#if defined(__ANDROID__)
    currentWindowFlags = SDL_WINDOW_HIDDEN;
    assert(Sys_SDL_IsGameWindowFocused());
    currentWindowFlags = SDL_WINDOW_MINIMIZED;
    assert(Sys_SDL_IsGameWindowFocused());
    currentWindowFlags = 0;
    assert(Sys_SDL_IsGameWindowFocused());
    s_sdlAppBackgrounded = 1;
    assert(!Sys_SDL_IsGameWindowFocused());
    s_sdlAppBackgrounded = 0;
    s_sdlAppInBackground = true;
    assert(!Sys_SDL_IsGameWindowFocused());
    s_sdlAppInBackground = false;
    s_sdlVideoReferenceHeld = false;
    assert(!Sys_SDL_IsGameWindowFocused());
    s_sdlVideoReferenceHeld = true;
    s_sdlWindow = nullptr;
    assert(!Sys_SDL_IsGameWindowFocused());
#else
    currentWindowFlags = SDL_WINDOW_INPUT_FOCUS;
    assert(Sys_SDL_IsGameWindowFocused());
    currentWindowFlags = SDL_WINDOW_INPUT_FOCUS | SDL_WINDOW_HIDDEN;
    assert(!Sys_SDL_IsGameWindowFocused());
    currentWindowFlags = SDL_WINDOW_INPUT_FOCUS | SDL_WINDOW_MINIMIZED;
    assert(!Sys_SDL_IsGameWindowFocused());
    currentWindowFlags = 0;
    assert(!Sys_SDL_IsGameWindowFocused());
    s_sdlAppInBackground = true;
    assert(!Sys_SDL_IsGameWindowFocused());
#endif
    return 0;
}
"""
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-focus-") as directory:
            for platform in ("android", "desktop"):
                cpp = Path(directory) / f"focus-{platform}.cpp"
                exe = Path(directory) / f"focus-{platform}"
                defines = ["-D__ANDROID__=1"] if platform == "android" else []
                cpp.write_text(support + "\n" + generated + "\n" + main, encoding="utf-8")
                compiled = subprocess.run(
                    [compiler, "-std=c++17", *defines, str(cpp), "-o", str(exe)],
                    text=True, capture_output=True, check=False,
                )
                self.assertEqual(0, compiled.returncode, compiled.stdout + compiled.stderr)
                executed = subprocess.run([str(exe)], text=True, capture_output=True, check=False)
                self.assertEqual(0, executed.returncode, executed.stdout + executed.stderr)

    def test_quake4_event_loop_patcher_migrates_persistent_v1_cache_and_is_idempotent(self):
        import importlib.util

        patcher_path = ROOT / "tools/patch_quake4_android_touch_menu_route.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_event_loop_patcher", patcher_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        import sys
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        legacy_dispatch = r"""\t\tconst bool sessionHandled = session->ProcessEvent( &ev );
#if defined(__ANDROID__)
\t\tif (oaginTouchMouseKey && common != NULL) {
\t\t\tcommon->Printf("OAGIN_TOUCH_EVENTLOOP_V1 stage=session-return down=%d handled=%d\n", ev.evValue2, sessionHandled ? 1 : 0);
\t\t}
#endif"""
        legacy_source = (
            "void idEventLoop::ProcessEvent( sysEvent_t ev ) {\n"
            "\tidScopedEventPayload payload( ev, true );\n"
            + module.EVENT_LOOP_INSERTION_V1
            + "\n\telse {\n"
            + legacy_dispatch
            + "\n\t}\n}\n"
        )

        migrated = module.transform_event_loop(legacy_source)
        self.assertIn(module.EVENT_LOOP_MARKER, migrated)
        self.assertEqual(1, migrated.count(module.EVENT_LOOP_MARKER))
        self.assertNotIn(module.EVENT_LOOP_MARKER_V1, migrated)
        self.assertIn("OAGIN_TOUCH_EVENTLOOP_V2 stage=dequeue", migrated)
        self.assertIn("OAGIN_TOUCH_EVENTLOOP_V2 stage=session-return down=%d", migrated)
        self.assertIn("\t\tsession->ProcessEvent( &ev );", migrated)
        self.assertNotIn(r"\t\tsession->ProcessEvent", migrated)
        self.assertNotIn("sessionHandled", migrated)
        self.assertEqual(migrated, module.transform_event_loop(migrated))


    def test_quake4_native_touch_patcher_upgrades_persistent_v2_worktree_to_v3(self):
        import subprocess
        import sys
        import tempfile
        import textwrap

        patcher = ROOT / "tools/patch_quake4_android_touch_menu_route.py"
        patcher_source = patcher.read_text(encoding="utf-8")
        self.assertIn("Session_MenuInputGUI()", patcher_source)
        self.assertIn("android-touch-menu-event-consumer-v9", patcher_source)
        fixture = textwrap.dedent("""
            bool Sys_SDL_IsGameWindowFocused(void) {
                if (s_sdlAppInBackground || !s_sdlVideoReferenceHeld || s_sdlWindow == NULL) {
                    return false;
                }
                const SDL_WindowFlags flags = SDL_GetWindowFlags(s_sdlWindow);
                return (flags & SDL_WINDOW_INPUT_FOCUS) != 0 &&
                    (flags & (SDL_WINDOW_HIDDEN | SDL_WINDOW_MINIMIZED)) == 0;
            }

            static bool SDL3_ShouldRouteMenuMouse(void) {
                if (!s_sdlWindow || !win32.in_mouse.GetBool()
                        || (SDL_GetWindowFlags(s_sdlWindow) & SDL_WINDOW_HIDDEN)) {
                    return false;
                }
                return (session != NULL && session->IsGUIActive())
                        || (console != NULL && console->Active());
            }


            static idUserInterface *SDL3_GetActiveMenuGui(void) {
                if (RetainedUI_IsOpen()) return NULL;
                return ( session != NULL ) ? Session_MenuInputGUI() : NULL;
            }

            static void SDL3_QueueMouseButtonEvent(int key, bool down, int eventTime, bool pollState) {
                if (key == 0) {
                    return;
                }
                if (!SDL3_QueueRetainedKey(key,down,false,4096+key,eventTime))
                    Sys_QueEvent(eventTime, SE_KEY, key, down ? 1 : 0, 0, NULL);
                if (pollState) {
                    SDL3_QueueMouseInput(M_ACTION1 + (key - K_MOUSE1), down ? 1 : 0, eventTime);
                }
            }

            static void SDL3_HandleFingerEvent(const SDL_TouchFingerEvent &event, int eventTime) {
                if (!in_touchscreen.GetBool() || !s_sdlWindow) {
                    return;
                }
                const SDL_WindowID windowId = SDL_GetWindowID(s_sdlWindow);
                if (event.windowID != 0 && windowId != 0 && event.windowID != windowId) {
                    return;
                }
                const bool down = event.type == SDL_EVENT_FINGER_DOWN;
                const bool up = event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED;
                const bool motion = event.type == SDL_EVENT_FINGER_MOTION;
            #if defined(__ANDROID__) && !defined(OPENQ4_SIGMATOUCH)
                const androidTouchPhase_t phase = down ? ANDROID_TOUCH_DOWN :
                    event.type == SDL_EVENT_FINGER_CANCELED ? ANDROID_TOUCH_CANCEL : up ? ANDROID_TOUCH_UP : ANDROID_TOUCH_MOVE;
                if (AndroidTouchControls_HandleFinger(phase, static_cast<long long>(event.touchID),
                        static_cast<long long>(event.fingerID), event.x, event.y)) return;
            #endif
                if (down) {
                    if (s_touchscreenFingerActive) {
                        return;
                    }
                    s_touchscreenFingerActive = true;
                    s_touchscreenFingerId = event.fingerID;
                    s_touchscreenDeviceId = event.touchID;
                } else if (!s_touchscreenFingerActive || event.fingerID != s_touchscreenFingerId || event.touchID != s_touchscreenDeviceId) {
                    return;
                }
                idKeyInput::NotePointerSource(true);
                int windowWidth = SCREEN_WIDTH;
                int windowHeight = SCREEN_HEIGHT;
                (void)SDL_GetWindowSize(s_sdlWindow, &windowWidth, &windowHeight);
                const float windowMouseX = event.x * static_cast<float>(windowWidth);
                const float windowMouseY = event.y * static_cast<float>(windowHeight);
                int dx = 0;
                int dy = 0;
                const bool routed = SDL3_ShouldRouteMenuMouse() && SDL3_SetRoutedCursorFromWindowPosition(windowMouseX, windowMouseY, dx, dy);
                if (motion && routed && !RetainedUI_IsOpen() && !(console && console->Active())) {
                    Sys_QueEvent(eventTime, SE_MOUSE, 0, 0, 0, NULL);
                }
                if (down || up) {
                    const bool acceptsLoadingInput = openQ4_AcceptingLoadingContinueInput();
                    const bool wasPressed = (s_sdlRoutedMouseButtonDownMask & 1u) != 0u;
                    if (routed || acceptsLoadingInput || (up && wasPressed))
                        SDL3_QueueMouseButtonEvent(K_MOUSE1, down, eventTime, routed);
                }
            }
        """).replace("    ", "\t")

        event_loop_fixture = (
            "void idEventLoop::ProcessEvent( sysEvent_t ev ) {\n"
            "\tidScopedEventPayload payload( ev, true );\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "\tif ( ev.evType == SE_KEY ) { idKeyInput::PreliminaryKeyEvent( ev.evValue, ev.evValue2 != 0 ); }\n"
            "\tif ( ev.evType == SE_CONSOLE ) { return; }\n"
            "\telse {\n"
            "\t\tsession->ProcessEvent( &ev );\n"
            "\t}\n"
            "}\n"
        )
        session_menu_fixture = (
            "idUserInterface *idSessionLocal::MenuInputGUI() const {\n"
            "\tif ( guiTest != NULL ) return guiTest;\n"
            "\tif ( guiRetainedHome != NULL && guiActive != NULL && guiActive == guiMainMenu ) return guiRetainedHome;\n"
            "\tif ( RetainedMultiplayerCovers() && guiRetainedMultiplayer != NULL ) return guiRetainedMultiplayer;\n"
            "\treturn guiActive;\n"
            "}\n"
            "idUserInterface *Session_MenuInputGUI( void ) {\n"
            "\treturn sessLocal.MenuInputGUI();\n"
            "}\n"
            "void idSessionLocal::MenuEvent( const sysEvent_t *event ) {\n"
            "    if (!NativeInput_SessionCurrent()) return;\n"
            "\tconst char *menuCommand;\n"
            "\tif ( guiActive == NULL ) {\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( RetainedSubpageEvent( event ) ) {\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( guiRetainedHome != NULL && guiActive == guiMainMenu ) {\n"
            "\t\tif ( RetainedHomeInputBlocked() ) {\n"
            "\t\t\treturn;\n"
            "\t\t}\n"
            "\t\tmenuCommand = guiRetainedHome->HandleEvent( event, common->GetPresentationTime() );\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( RetainedMultiplayerCovers() ) {\n"
            "\t\tidUserInterface *card = guiRetainedMultiplayer;\n"
            "\t\tmenuCommand = card->HandleEvent( event, common->GetPresentationTime() );\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tif ( RetainedControlsKey( event ) ) {\n"
            "\t\treturn;\n"
            "\t}\n"
            "\tmenuCommand = guiActive->HandleEvent( event, common->GetPresentationTime() );\n"
            "}\n"
        )
        session_header_fixture = (
            "class idUserInterface {};\n"
            "idUserInterface * Session_MenuInputGUI( void );\n"
        )
        session_local_header_fixture = (
            "class idSessionLocal {\n"
            "public:\n"
            "\tidUserInterface * MenuInputGUI() const;\n"
            "\tbool RetainedMultiplayerCovers() const;\n"
            "};\n"
        )

        retained_fixture = textwrap.dedent("""
            bool RetainedUI_ProcessEvent(const sysEvent_s* event) {
                const bool transport = event && event->evType == SE_RETAINED_UI;
                retainedUIInput_t decoded;
                const bool ready = RetainedUI_IsOpen() && PreviewInputReady();
                if (!RetainedUI_IsOpen() || !runtime) return transport;
                return true;
            }
        """).replace("    ", "\t")
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-touch-v2-upgrade-") as temporary:
            root = Path(temporary)
            backend = root / "src/sys/sdl3/sdl3_backend.cpp"
            retained = root / "src/ui/RetainedUI.cpp"
            event_loop = root / "src/framework/EventLoop.cpp"
            session_menu = root / "src/framework/Session_menu.cpp"
            session_header = root / "src/framework/Session.h"
            session_local_header = root / "src/framework/Session_local.h"
            backend.parent.mkdir(parents=True)
            retained.parent.mkdir(parents=True)
            event_loop.parent.mkdir(parents=True, exist_ok=True)
            session_menu.parent.mkdir(parents=True, exist_ok=True)
            session_header.parent.mkdir(parents=True, exist_ok=True)
            backend.write_text(fixture, encoding="utf-8")
            retained.write_text(retained_fixture, encoding="utf-8")
            event_loop.write_text(event_loop_fixture, encoding="utf-8")
            session_menu.write_text(session_menu_fixture, encoding="utf-8")
            session_header.write_text(session_header_fixture, encoding="utf-8")
            session_local_header.write_text(session_local_header_fixture, encoding="utf-8")
            command = [sys.executable, str(patcher), "--source", str(root)]

            # Establish the current v3 form, then model the exact stale v2
            # markers and obsolete loading guard left by an interrupted build.
            first = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)
            patched_v3 = backend.read_text(encoding="utf-8")
            legacy_v2 = patched_v3.replace(
                "OAGIN_ANDROID_TOUCH_MENU_ROUTE_V3", "OAGIN_ANDROID_TOUCH_MENU_ROUTE_V2"
            ).replace(
                "OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V3", "OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V2"
            ).replace(
                "OAGIN_TOUCH_ROUTE_V3 stage=%s", "OAGIN_TOUCH_ROUTE_V2 stage=%s"
            )
            touch_helper_start = legacy_v2.index("static bool SDL3_ShouldRouteMenuTouch(void)")
            touch_return = legacy_v2.index(
                "return (session != NULL && session->IsGUIActive())", touch_helper_start
            )
            loading_guard = (
                "if (SDL3_IsLoadingOrInitScreen()) {\n"
                "\t\treturn false;\n"
                "\t}\n\t"
            )
            legacy_v2 = (
                legacy_v2[:touch_return]
                + loading_guard
                + legacy_v2[touch_return:]
            )
            legacy_v2 = legacy_v2.replace(
                '"touchCvar=%d mouseCvar=%d gui=%d retained=%d console=%d "',
                '"touchCvar=%d mouseCvar=%d gui=%d retained=%d console=%d loading=%d "',
            )
            legacy_v2 = legacy_v2.replace(
                "console != NULL && console->Active(),\n",
                "console != NULL && console->Active(), SDL3_IsLoadingOrInitScreen(),\n",
            )
            backend.write_text(legacy_v2, encoding="utf-8")

            upgraded = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(0, upgraded.returncode, upgraded.stdout + upgraded.stderr)
            result = backend.read_text(encoding="utf-8")
            self.assertIn("OAGIN_ANDROID_TOUCH_MENU_ROUTE_V3", result)
            self.assertIn("OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V3", result)
            self.assertIn("OAGIN_TOUCH_ROUTE_V3 stage=%s", result)
            self.assertNotIn("OAGIN_ANDROID_TOUCH_MENU_ROUTE_V2", result)
            self.assertNotIn("OAGIN_ANDROID_TOUCH_ROUTE_DIAGNOSTICS_V2", result)
            self.assertNotIn("SDL3_IsLoadingOrInitScreen", result)
            self.assertEqual(1, result.count("SDL3_QueueMouseButtonEvent(K_MOUSE1"))
            again = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(0, again.returncode, again.stdout + again.stderr)
            self.assertEqual(result, backend.read_text(encoding="utf-8"))
            self.assertIn("Session_MenuInputGUI()", result)
            self.assertNotIn("session->GetActiveGUI()", result)
            session_header_patched = session_header.read_text(encoding="utf-8")
            session_local_header_patched = session_local_header.read_text(encoding="utf-8")
            self.assertTrue(session_header_patched.startswith(session_header_fixture.rstrip()))
            self.assertTrue(session_local_header_patched.startswith(session_local_header_fixture.rstrip()))
            self.assertEqual(1, session_header_patched.count("OAGIN_ANDROID_TOUCH_SESSION_HEADER_V1"))
            self.assertEqual(1, session_local_header_patched.count("OAGIN_ANDROID_TOUCH_SESSION_LOCAL_HEADER_V1"))
            self.assertNotIn("GetMenuInputGUI", session_header_patched + session_local_header_patched)
            self.assertNotIn("virtual idUserInterface *", session_header_patched + session_local_header_patched)

    def test_quake4_openal_android_patch_requires_the_actual_open_sl_backend(self):
        import subprocess
        import sys
        import tempfile

        patcher = ROOT / "tools/patch_quake4_openal_android_backend.py"
        fixture = """project(OpenAL
    VERSION 1.25.2
    LANGUAGES C CXX)

option(ALSOFT_BACKEND_OBOE "Enable Oboe backend" ON)
option(ALSOFT_REQUIRE_OBOE "Require Oboe backend" OFF)
option(ALSOFT_BACKEND_OPENSL "Enable OpenSL backend" ON)
option(ALSOFT_REQUIRE_OPENSL "Require OpenSL backend" OFF)

# Check for Oboe (Android) backend
"""
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-openal-") as temporary:
            root = Path(temporary)
            cmake = root / "CMakeLists.txt"
            cmake.write_text(fixture, encoding="utf-8")
            command = [sys.executable, str(patcher), "--source", str(root)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            patched = cmake.read_text(encoding="utf-8")
            self.assertIn("ALSOFT_BACKEND_OBOE OFF CACHE BOOL", patched)
            self.assertIn("ALSOFT_BACKEND_OPENSL ON CACHE BOOL", patched)
            self.assertIn("ALSOFT_REQUIRE_OPENSL ON CACHE BOOL", patched)
            self.assertEqual(1, patched.count("OAGIN_ANDROID_OPENSL_REQUIRED_V1"))

    def test_ghidra_postscript_errors_fail_closed_and_pass_decompiler_into_xref_report(self):
        workflow = self.read(".github/workflows/quake4-renderer-crash-symbolication.yml")
        script = self.read("tools/ghidra/Quake4CrashAddressAnalysis.java")
        self.assertIn("private void printReferences(Function function, DecompInterface decompiler)", script)
        self.assertIn("printReferences(function, decompiler);", script)
        self.assertIn("printCallerExpression(caller, function, decompiler);", script)
        self.assertIn("grep -Fq 'ERROR Quake4CrashAddressAnalysis.java:'", workflow)
        self.assertIn("grep -Fq 'ERROR REPORT SCRIPT ERROR: Quake4CrashAddressAnalysis.java'", workflow)
        self.assertIn("grep -Fq 'The class could not be found'", workflow)
        self.assertNotIn("grep -Eq 'ERROR Quake4CrashAddressAnalysis", workflow)
        self.assertIn("Q4 crash address symbolication complete.", workflow)
        self.assertIn("--- Decompiled caller expression for FUN_003034b8 ---", workflow)

    def test_quake4_android_display_settings_hide_pc_modes_and_preserve_gles_render_scale(self):
        patcher = self.read("tools/patch_quake4_android_display_settings.py")
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        verifier = self.read("scripts/verify_quake4_source_provenance.py")
        self.assertIn('PATCH_ID = "android-activity-managed-display-settings-v3"', patcher)
        self.assertIn('gui->SetStateBool( "androidDisplayManaged", Session_AndroidDisplayManaged() );', patcher)
        self.assertIn('visible ( "gui::androidDisplayManaged" == 0 )', patcher)
        self.assertIn('visible ( "gui::androidDisplayManaged" == 1 )', patcher)
        self.assertIn("r_screenFraction", patcher)
        self.assertIn('UPSTREAM_SCALE_CHOICES = "10%;25%;50%;75%;85%;100%;125%;150%;200%"', patcher)
        self.assertIn('ANDROID_SCALE_CHOICES = "10%;25%;50%;75%;85%;100%"', patcher)
        self.assertIn("set_sys_supersample_android_scale_val", patcher)
        self.assertIn("patch_resolution_scale_controls(source)", patcher)
        self.assertIn('cvarSystem->SetCVarInteger( "r_screenFraction", 100 );', patcher)
        self.assertIn("MSAA Off required", patcher)
        self.assertIn("set_sys_custom_width_val", patcher)
        self.assertIn("set_sys_refresh_val", patcher)
        self.assertIn("set_sys_fullscreen_policy_val", patcher)
        self.assertIn("Session_RetainedSystemEnabled", patcher)
        self.assertIn("replace_in_function_if_needed", patcher)
        self.assertIn("VIDEO_GUI_SIGNATURE", patcher)
        self.assertIn("renderer_supersampling_safety.py", builder)
        self.assertIn("patch_quake4_android_display_settings.py", builder)
        self.assertLess(builder.index("patch_quake4_android_display_settings.py"),
                        builder.index("mesonbuild.mesonmain subprojects download sdl3"))
        self.assertIn('doc["androidDisplaySettingsPatchId"] == "android-activity-managed-display-settings-v3"', builder)
        self.assertIn("content/baseoq4/pak0/guis/menu/settings/system.gui", verifier)
        self.assertIn("content/baseoq4/pak0/strings/hungarian_openq4.lang", verifier)

    def test_quake4_rmlui_wrap_uses_verified_git_commit_and_preserves_openq4_patches(self):
        patcher = self.read("tools/patch_quake4_rmlui_wrap.py")
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        verifier = self.read("scripts/verify_quake4_source_provenance.py")
        self.assertIn('RMLUI_COMMIT = "ba95ffe8bfb6370efb2cdcca927eaad4710c5413"', patcher)
        self.assertIn("[wrap-git]", patcher)
        self.assertIn("directory = RmlUi-6.3", patcher)
        self.assertIn("patch_directory = rmlui", patcher)
        self.assertIn("diff_files = rmlui/projection-geometry.patch", patcher)
        self.assertIn("rmlui/suppressed-presentation-render.patch", patcher)
        self.assertIn("oagin-rmlui-6.3-git-commit-pin-v1", patcher)
        self.assertIn("patch_quake4_rmlui_wrap.py", builder)
        self.assertIn("subprojects download rmlui", builder)
        self.assertIn("RMLUI_ACTUAL_COMMIT", builder)
        self.assertIn('"rmluiSourceCommit": "ba95ffe8bfb6370efb2cdcca927eaad4710c5413"', builder)
        self.assertIn('"rmluiPatchedWrapSha256"', builder)
        self.assertIn("subprojects/rmlui.wrap", verifier)
        self.assertLess(builder.index("patch_quake4_rmlui_wrap.py"),
                        builder.index("subprojects download rmlui"))
        self.assertLess(builder.index("subprojects download rmlui"),
                        builder.index("subprojects download sdl3"))
        self.assertIn("git -C \"$RMLUI_SOURCE\" rev-parse HEAD", builder)

    def test_quake4_builder_runs_only_quake4_touch_and_openal_source_patches_before_build(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        self.assertIn("patch_quake4_android_touch_menu_route.py", builder)
        self.assertIn("patch_quake4_openal_android_backend.py", builder)
        self.assertLess(builder.index("patch_quake4_android_touch_menu_route.py"),
                        builder.index("mesonbuild.mesonmain subprojects download sdl3"))
        self.assertLess(builder.index('OPENAL_SOURCE="$OPENAL_CACHE"'),
                        builder.index("patch_quake4_openal_android_backend.py"))
        self.assertLess(builder.index("patch_quake4_openal_android_backend.py"),
                        builder.index("prepare_android_deps.py"))
        self.assertIn('"androidTouchMenuRoutePatchId": "android-touch-menu-event-consumer-v9"', builder)
        self.assertIn('"patchedOpenQ4RetainedUiSha256"', builder)
        self.assertIn('"patchedOpenQ4EventLoopSha256"', builder)
        self.assertIn('"patchedOpenQ4SessionMenuSha256"', builder)
        self.assertIn('"patchedOpenQ4SessionHeaderSha256"', builder)
        self.assertIn('"patchedOpenQ4SessionLocalHeaderSha256"', builder)
        self.assertIn('doc["androidTouchMenuRoutePatchId"] == "android-touch-menu-event-consumer-v9"', builder)
        # The final artifact-manifest verifier must validate every attested Android/dependency patch path.
        paths_block = builder.split('assert doc["androidPatchedSourceFiles"] == [', 1)[1].split("\\n]", 1)[0]
        self.assertIn('"src/framework/EventLoop.cpp",', paths_block)
        self.assertIn('"src/framework/Session_menu.cpp",', paths_block)
        self.assertIn('"src/framework/Session.h",', paths_block)
        self.assertIn('"src/framework/Session_local.h",', paths_block)
        self.assertIn('"subprojects/rmlui.wrap",', paths_block)
        self.assertIn('"src/ui/RetainedUI.cpp",', builder.split('assert doc["androidPatchedSourceFiles"] == [', 1)[1])
        self.assertIn('"openalAndroidBackendPatchId": "android-opensl-required-v1"', builder)
        self.assertIn('"patchedOpenALCMakeListsSha256"', builder)
        self.assertIn('for cache_name in yarn puppeteer electron electron-builder node-gyp pip go-build appstream thumbnails', builder)
        self.assertIn('if [[ ! "$AVAILABLE_BYTES" =~ ^[0-9]+$ || "$AVAILABLE_BYTES" -lt 3221225472 ]]; then', builder)
        self.assertIn('Do not touch Google,', builder)
        self.assertIn('Hugging Face, yay/AUR, ccache', builder)
        self.assertIn('du -x -h --max-depth=1 "$report_root" 2>/dev/null | sort -h | tail -n 25 || true', builder)
        self.assertNotIn('rm -rf -- "$HOME/.cache"', builder)

    def test_quake4_native_touch_coordinate_patcher_transforms_clean_sdl_source_and_is_idempotent(self):
        import subprocess
        import sys
        import tempfile
        import textwrap

        patcher = ROOT / "tools/patch_quake4_sdl_surface_touch_coords.py"
        fixture = textwrap.dedent("""
            package com.oagin.quake4.sdl;
            import android.view.MotionEvent;
            import android.view.View;
            class SDLSurface extends View {
                protected float mWidth = 1920f;
                protected float mHeight = 1080f;
                private float getNormalizedX(float x)
                {
                    if (mWidth <= 1) {
                        return 0.5f;
                    } else {
                        return (x / (mWidth - 1));
                    }
                }

                private float getNormalizedY(float y)
                {
                    if (mHeight <= 1) {
                        return 0.5f;
                    } else {
                        return (y / (mHeight - 1));
                    }
                }
                public boolean onTouch(View v, MotionEvent event) {
                    int i = 0;
                    float x = 0;
                    float y = 0;
                    x = getNormalizedX(event.getX(i));
                    y = getNormalizedY(event.getY(i));
                    SDLActivity.onNativeTouch(touchDevId, pointerId, action, x, y, p);
                    return true;
                }
            }
        """)
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-native-touch-") as temporary:
            surface = Path(temporary) / "SDLSurface.java"
            surface.write_text(fixture, encoding="utf-8")
            command = [sys.executable, str(patcher), "--surface", str(surface)]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            patched = surface.read_text(encoding="utf-8")
            self.assertIn("OAGIN_QUAKE4_NATIVE_TOUCH_COORDINATES_V1", patched)
            self.assertIn("Quake4TouchCoordinates.normalize(coordinate, surfaceExtent)", patched)
            self.assertIn("QUAKE4_SDL_TOUCH_EVENT", patched)
            self.assertEqual(1, patched.count("import com.oagin.quake4.Quake4TouchCoordinates;"))
            self.assertEqual(1, patched.count("private float getNormalizedSurfaceCoordinate("))
            self.assertEqual(1, patched.count("SDLActivity.onNativeTouch("))
            self.assertEqual(1, patched.count("logOaginTouchEvent(event, i, x, y)"))

    def test_quake4_android_surface_keeps_landscape_and_avoids_sdl_fullscreen_transition(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        manifest = self.read("quake4-runtime/src/main/AndroidManifest.xml")
        self.assertIn("android:screenOrientation=\"sensorLandscape\"", manifest)
        self.assertIn("setOrientationBis(int w, int h, boolean resizable, String hint)", host)
        self.assertIn("runOnUiThread(this::applyLandscapeOrientation)", host)
        self.assertIn("ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE", host)
        self.assertIn("onConfigurationChanged(Configuration configuration)", host)
        self.assertIn('"+set", "r_fullscreen", "0', host)
        self.assertNotIn('"+set", "r_fullscreen", "1', host)
        self.assertIn("rendererFullscreen=false", host)
        self.assertIn("surfaceOwner=AndroidActivity", host)
    def test_quake4_uses_centered_16_by_9_android_gameplay_viewport(self):
        sdl = self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLActivity.java")
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        runtime = self.read("quake4-runtime/build.gradle")
        viewport = self.read("oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginGameViewport.java")
        geometry = self.read("oagin-touchcontrols/src/main/java/com/oagin/touchcontrols/OaginViewportGeometry.java")
        patch_call = 'python3 "$ROOT/tools/patch_sdl_aspect_viewport.py" --activity "$SDL_JAVA/SDLActivity.java"'
        copy_call = 'cp -a "$SDL_JAVA/." "$OUT/java/com/oagin/quake4/sdl/"'
        self.assertIn("import com.oagin.touchcontrols.OaginGameViewport;", sdl)
        self.assertIn("setContentView(new OaginGameViewport(this, mLayout));", sdl)
        self.assertIn("implementation project(':oagin-touchcontrols')", runtime)
        self.assertIn(patch_call, builder)
        self.assertNotIn(patch_call + " --native-aspect", builder)
        self.assertIn("OaginViewportGeometry.fit(availableWidth, availableHeight)", viewport)
        self.assertIn(copy_call, builder)
        self.assertLess(builder.index(patch_call), builder.index(copy_call))
        self.assertIn("OaginViewportGeometry.fitToDisplay(availableWidth, availableHeight)", viewport)
        self.assertIn("return new Size(availableWidth, availableHeight);", geometry)
        self.assertIn("useDisplayAspect ? 0 : Math.max(0, (availableWidth - viewportWidth) / 2)", viewport)
        self.assertIn("useDisplayAspect ? 0 : Math.max(0, (availableHeight - viewportHeight) / 2)", viewport)
        self.assertIn("this(context, content, false)", viewport)
        self.assertIn("width != viewWidth", self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java"))

    def test_quake4_surface_view_has_explicit_exact_viewport_layout_and_runtime_geometry_log(self):
        sdl = self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLActivity.java")
        surface = self.read("quake4-runtime/src/main/java/com/oagin/quake4/sdl/SDLSurface.java")
        diagnostics = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java")
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        patcher = self.read("tools/patch_quake4_sdl_surface_layout.py")
        exact_layout = """RelativeLayout.LayoutParams surfaceLayoutParams = new RelativeLayout.LayoutParams(
                RelativeLayout.LayoutParams.MATCH_PARENT,
                RelativeLayout.LayoutParams.MATCH_PARENT);"""
        self.assertIn(exact_layout, sdl)
        self.assertIn("surfaceLayoutParams.addRule(RelativeLayout.ALIGN_PARENT_START)", sdl)
        self.assertIn("surfaceLayoutParams.addRule(RelativeLayout.ALIGN_PARENT_TOP)", sdl)
        self.assertIn("mLayout.addView(mSurface, surfaceLayoutParams)", sdl)
        self.assertIn("patch_quake4_sdl_surface_layout.py", builder)
        self.assertIn("patch_quake4_sdl_surface_contract.py", builder)
        self.assertLess(builder.index("patch_quake4_sdl_surface_layout.py"),
                        builder.index("patch_sdl_aspect_viewport.py"))
        self.assertLess(builder.index("patch_quake4_sdl_surface_contract.py"),
                        builder.index('cp -a "$SDL_JAVA/." "$OUT/java/com/oagin/quake4/sdl/"'))
        self.assertIn("QUAKE4_SURFACE_GEOMETRY", surface)
        self.assertIn('"buffer=" + width', surface)
        self.assertIn("findOaginGameViewport()", surface)
        self.assertIn("QUAKE4_SURFACE_GEOMETRY_REJECTED", surface)
        self.assertIn("QUAKE4_SURFACE_GEOMETRY_ACCEPTED", surface)
        self.assertIn("hasValidOaginGameDimensions(width, height)", surface)
        self.assertIn("width != viewWidth", surface)
        self.assertNotIn("16.0 / 9.0", surface)
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn("QUAKE4_APP_VERSION", host)
        self.assertIn("app.getLongVersionCode()", host)
        self.assertIn("public final class Quake4ProcessDiagnostics", diagnostics)
        self.assertIn("public static void info(", diagnostics)
        self.assertIn("--diagnostics-source", builder)
        self.assertIn("androidSurfaceContractPatchId", builder)
        self.assertIn('"oagin-sdl3-native-aspect-surface-v2"', builder)
        self.assertIn("androidSurfaceContractPatchSha256", builder)
        self.assertIn("if LEGACY_MARKER in source:", self.read("tools/patch_quake4_sdl_surface_contract.py"))

    def test_quake4_native_engine_logs_are_captured_into_oagin_log_on_pause_and_destroy(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        diagnostics = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java")
        self.assertIn("Quake4ProcessDiagnostics.setEngineLogDirectory(logs)", host)
        pause = host.index("    @Override protected void onPause()")
        pause_super = host.index("        super.onPause();", pause)
        pause_capture = host.index('captureLiveEngineLogs("activity-paused")', pause)
        self.assertLess(pause_super, pause_capture)
        destroy = host.index("    @Override protected void onDestroy()")
        destroy_super = host.index("            super.onDestroy();", destroy)
        destroy_capture = host.index('captureLiveEngineLogs("activity-destroyed")', destroy)
        self.assertLess(destroy_super, destroy_capture)
        self.assertIn('captureLiveEngineLog(userDataDirectory, "baseoq4/logs/openq4.log", stage)', diagnostics)
        self.assertIn('captureLiveEngineLog(userDataDirectory, "logs/openal-soft.log", stage)', diagnostics)
        self.assertIn('new File(engineUserDataDirectory,', diagnostics)
        self.assertIn('"baseoq4/logs/openq4.log"', diagnostics)
        self.assertIn('"logs/openal-soft.log"', diagnostics)
        self.assertIn("verifyNoSymlinksWithinProfile(userDataDirectory, source)", diagnostics)
        self.assertIn("verifyNoSymlinksWithinProfile", diagnostics)
        self.assertIn('"logFile", "2"', host)
        self.assertIn('"logFileName", "logs/openq4.log"', host)
        self.assertIn("QUAKE4_LIVE_ENGINE_LOG_SUMMARY", diagnostics)
        self.assertIn("Files.isSymbolicLink", diagnostics)
        self.assertIn("MAX_LIVE_ENGINE_LOG_BYTES", diagnostics)
        self.assertIn("canonicalDirectory.equals(canonicalSource.getParentFile())", diagnostics)

    def test_quake4_dynamic_modules_are_extracted_for_native_library_dir_dlopen(self):
        app = self.read("app/build.gradle")
        runtime = self.read("quake4-runtime/build.gradle")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")
        self.assertIn("useLegacyPackaging = true", app)
        self.assertIn("useLegacyPackaging = true", runtime)
        # Keep the exported path aligned with the value reported by startup diagnostics.
        self.assertIn("String nativeLibraryDirectory = getApplicationInfo().nativeLibraryDir;", host)
        self.assertIn('setEnvironmentVariable("OPENQ4_NATIVE_LIBS", nativeLibraryDirectory);', host)
        self.assertIn("not extracted into nativeLibraryDir (required for dlopen)", status)
        self.assertNotIn("ZipFile apk = new ZipFile(context.getApplicationInfo().sourceDir)", status)
        self.assertIn("QUAKE4_EXTRACTED_NATIVE_LIBRARIES", verifier)
        self.assertIn("info.compress_type != zipfile.ZIP_DEFLATED", verifier)

    def test_quake4_host_wraps_android_environment_errno_as_io_error(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn("import android.system.ErrnoException;", host)
        self.assertEqual(3, host.count('setEnvironmentVariable("OPENQ4_'))
        self.assertEqual(1, host.count("Os.setenv("))
        self.assertIn("catch (ErrnoException failure)", host)
        self.assertIn("throws IOException", host)
        self.assertIn('Could not set Quake 4 environment variable: " + name, failure)', host)

    def test_quake4_redistributable_overlay_is_core_only_and_not_packaged_in_the_apk(self):
        runtime_gradle = self.read("quake4-runtime/build.gradle")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        storage = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4PackageStorage.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        verifier = self.read("scripts/verify_oagin_arm64_apk.py")

        self.assertIn("assets.srcDirs = []", runtime_gradle)
        self.assertIn("jniLibs.srcDirs = ['src/main/jniLibs']", runtime_gradle)
        self.assertIn("File appFilesDirectory = getFilesDir();", host)
        self.assertIn("Quake4PackageStorage.verifyInstalledCoreContent(appFilesDirectory)", host)
        self.assertNotIn("Quake4PackageStorage.extract(getAssets()", host)
        self.assertIn('"oagin/engine-cores/" + ENGINE_ID', storage)
        self.assertIn("openq4-package-manifest.txt", storage)
        self.assertIn("matches(asset, entry)", storage)
        self.assertIn("EngineCoreInstaller.readInstalled(context, Quake4RuntimeSpec.ENGINE_ID)", status)
        self.assertIn("Download the Quake 4 Core from the CORES tab", status)
        self.assertIn('if engine == "Quake 4":', verifier)
        self.assertIn("do not add them to the base APK asset inventory", verifier)
        self.assertIn('name.startswith("assets/baseoq4/")', verifier)
        self.assertIn('name.startswith("assets/quake4/")', verifier)

    def test_quake4_catalogue_points_at_the_dedicated_engine_and_real_data_marker(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        self.assertIn('"Quake 4", "id Tech 4", "quake4"', catalog)
        self.assertIn('arr("q4base/pak001.pk4")', catalog)
        self.assertNotIn('arr("q4base/pak001.pk4", "q4base/pak000.pk4")', catalog)

    def test_quake4_retail_data_contract_requires_all_22_packages_and_no_external_mods(self):
        spec = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4RuntimeSpec.java")
        plan = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4LaunchPlan.java")
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("for (int i = 1; i <= 22; i++)", spec)
        self.assertIn("MAX_RETAIL_PACKAGES = 128", spec)
        self.assertIn('lower.equals("game000.pk4")', spec)
        self.assertIn('lower.startsWith("gamex")', spec)
        self.assertIn("isIgnoredRetailGameCode", plan)
        self.assertIn('"pak001.pk4"', plan)
        self.assertIn("Quake4RuntimeSpec.isIgnoredRetailGameCode(packageName)", activity)
        self.assertIn("pak023..pak025/q4cmp/zpak files are optional", activity)
        self.assertIn("REQUIRED_RETAIL_PACKAGES", plan)
        self.assertIn("External Quake 4 mods are disabled", plan)
        self.assertIn("ZipFile", plan)
        self.assertIn("replace('\\\\', '/')", plan)
        self.assertIn("entry.isDirectory()", plan)
        self.assertIn("base.listFiles((directory, name)", plan)
        self.assertIn("MAX_RETAIL_PACKAGES", plan)
        self.assertIn("name.toLowerCase(Locale.ROOT).endsWith(\".pk4\")", plan)
        self.assertIn('endsWith(".pk4")', activity)
        self.assertIn('localization zpak files', activity)
        self.assertIn('".."', plan)

    def test_quake4_uses_private_profile_staging_and_separate_sp_mp_launch_modes(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("launchQuake4Profile(launchGameId, launchProfileId, false)", activity)
        self.assertIn("launchQuake4Profile(launchGameId, launchProfileId, true)", activity)
        self.assertIn('getOrCreatePersistentSessionDirectory(\n                        this, "quake4", game.id, profileId)', activity)
        self.assertIn('"game-incoming/q4base/" + required', activity)
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn('new File(getFilesDir(), "oagin/runtime-staging/quake4_quake4")', host)
        self.assertIn('new EngineLaunchRequest("quake4", game.id, incoming', activity)
        self.assertIn("adapter.launch(request, multiplayer)", activity)
        self.assertIn("Quake4RuntimeAdapter.initialize(getApplicationContext())", activity)

    def test_quake4_native_host_isolated_and_fails_closed_until_provenance_is_verified(self):
        manifest = self.read("quake4-runtime/src/main/AndroidManifest.xml")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        status = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4RuntimeStatus.java")
        spec = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4RuntimeSpec.java")
        self.assertIn('android:process=":quake4"', manifest)
        self.assertIn('android:exported="false"', manifest)
        self.assertIn("com.oagin.quake4.sdl.SDLActivity", host)
        self.assertIn('new String[]{"OQ4Cxx", "SDL3", "quake4"}', host)
        self.assertIn("OPENQ4_CONTENT_ROOT", host)
        self.assertIn("public float[] getTouchSetup() { return null; }", host)
        self.assertIn("Quake4RuntimeSpec.REQUIRED_NATIVE_LIBRARIES", status)
        self.assertIn("native16kAligned", status)
        self.assertIn("nativeLibrariesPackagedVerified", status)
        self.assertIn("com.oagin.quake4.sdl", spec)
        self.assertIn("com_oagin_quake4_sdl", spec)

    def test_quake4_builder_pins_sources_and_relocates_both_sdl3_java_and_jni_namespaces(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        verifier = self.read("scripts/verify_quake4_native.py")
        self.assertIn('UPSTREAM_TAG="v0.15.0"', builder)
        self.assertIn("0fc858e6e7ea771859c122249a255a402f9c6363", builder)
        self.assertIn('30.0.16248370', builder)
        self.assertIn("native_reference_count == 0", builder)
        self.assertIn("org_libsdl_app", builder)
        self.assertIn("com_oagin_quake4_sdl", builder)
        self.assertIn("com/oagin/quake4/sdl", builder)
        self.assertIn("com.oagin.quake4.sdl", builder)
        self.assertIn("libOQ4Cxx.so", builder)
        self.assertIn("libOQ4OpenAL.so", builder)
        self.assertIn('"libgame-mp_arm64.so", "libOQ4OpenAL.so"', builder)
        self.assertNotIn('"libgame-mp_arm64.so", "libopenal.so"', builder)
        self.assertIn("patchelf --replace-needed libc++_shared.so libOQ4Cxx.so", builder)
        self.assertIn("patchelf --replace-needed libopenal.so libOQ4OpenAL.so", builder)
        self.assertIn('"libgame-mp_arm64.so", "libOQ4OpenAL.so"', verifier)
        self.assertIn("16 KB PT_LOAD alignment", verifier)
        self.assertIn("libgame-mp_arm64.so", verifier)

    def test_quake4_builder_fetches_full_history_for_stable_version_generation(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        self.assertIn("rev-parse --is-shallow-repository", builder)
        self.assertIn("fetch --unshallow origin", builder)
        self.assertIn("+refs/heads/*:refs/remotes/origin/*", builder)
        self.assertIn("rev-list --count HEAD", builder)
        self.assertNotIn('fetch --depth 1 origin "$UPSTREAM_COMMIT"', builder)

    def test_quake4_native_verifier_uses_the_error_collector_for_openal_conflicts(self):
        verifier = self.read("scripts/verify_quake4_native.py")
        self.assertIn('errors.append(f"{name}: conflicting shared libopenal.so dependency remains")', verifier)
        self.assertNotIn("failures.append(", verifier)

    def test_quake4_engine_artifact_is_built_and_restored_separately(self):
        build_one = self.read("scripts/build_one_android_arm64.sh")
        build_workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        package_workflow = self.read(".github/workflows/android-arm64-package-verified.yml")
        downloader = self.read("scripts/download_engine_release_artifact.py")
        self.assertIn('"oagin-sdl3-native-aspect-surface-v2"', downloader)
        self.assertNotIn('"oagin-sdl3-validated-16-9-surface-v1"', downloader)
        self.assertIn("quake4) EXPECTED_NDK=\"30.0.16248370\"", build_one)
        self.assertIn('bash "$ROOT/scripts/build_quake4_android_arm64.sh"', build_one)
        self.assertIn('"id":"quake4","ndk":"30.0.16248370"', build_workflow)
        self.assertIn("quake4-runtime/src/main/assets/baseoq4", build_workflow)
        pack_step = build_workflow.split("name: Pack verified native runtime for durable Release storage", 1)[1]
        self.assertNotIn('"$ENGINE_MANIFEST" \\n              quake4-runtime/src/main/assets/quake4', pack_step)
        self.assertIn('"quake4": (', downloader)
        self.assertIn("Quake 4 engine asset SHA-256 mismatch", downloader)
        self.assertIn('"quake4": "quake4"', package_workflow)
        self.assertIn("quake4-runtime", package_workflow)
        self.assertIn("shutil.copytree(java_root, java_source_backup)", downloader)
        self.assertIn("finalize_restored_engine_with_apk_host(", downloader)
        overlay_helper = downloader.split("def finalize_restored_engine_with_apk_host(", 1)[1].split("def download_release(", 1)[0]
        self.assertLess(overlay_helper.index("finalize_restored_engine("), overlay_helper.index("apply_quake4_java_host_overlay("))

    def test_quake4_native_aspect_contract_manifest_matches_exact_patcher_and_java_marker(self):
        import hashlib
        import importlib.util
        import tempfile

        downloader_path = ROOT / "scripts/download_engine_release_artifact.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_surface_contract_test", downloader_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        downloader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(downloader)

        patcher_path = ROOT / "tools/patch_quake4_sdl_surface_contract.py"
        patcher_hash = hashlib.sha256(patcher_path.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory(prefix="oagin-q4-surface-contract-") as temporary:
            java_root = Path(temporary)
            surface = java_root / "SDLSurface.java"
            surface.write_text(
                "// OAGIN_QUAKE4_SURFACE_CONTRACT_V2_NATIVE_ASPECT\n"
                "private static boolean hasValidOaginGameDimensions(int width, int height) { return true; }\n",
                encoding="utf-8",
            )
            metadata = {
                "androidSurfaceContractPatchId": "oagin-sdl3-native-aspect-surface-v2",
                "androidSurfaceContractPatchSha256": patcher_hash,
            }
            downloader.verify_quake4_surface_contract(ROOT, metadata, java_root)

            legacy_metadata = dict(metadata)
            legacy_metadata["androidSurfaceContractPatchId"] = "oagin-sdl3-validated-16-9-surface-v1"
            with self.assertRaises(SystemExit):
                downloader.verify_quake4_surface_contract(ROOT, legacy_metadata, java_root)

            wrong_hash_metadata = dict(metadata)
            wrong_hash_metadata["androidSurfaceContractPatchSha256"] = "0" * 64
            with self.assertRaises(SystemExit):
                downloader.verify_quake4_surface_contract(ROOT, wrong_hash_metadata, java_root)

            surface.write_text("// OAGIN_QUAKE4_SURFACE_CONTRACT_V1\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                downloader.verify_quake4_surface_contract(ROOT, metadata, java_root)

    def test_quake4_package_restore_reapplies_checked_out_java_host_after_core_verification(self):
        import importlib.util
        import json
        import shutil
        import tempfile

        downloader_path = ROOT / "scripts/download_engine_release_artifact.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_restore_test", downloader_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        downloader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(downloader)

        with tempfile.TemporaryDirectory(prefix="oagin-q4-host-restore-") as temporary:
            root = Path(temporary)
            source_backup = root / "checked-out-host"
            shutil.copytree(
                ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/sdl",
                source_backup,
            )
            java_root = root / "quake4-runtime/src/main/java/com/oagin/quake4/sdl"
            java_root.mkdir(parents=True)
            (java_root / "SDLActivity.java").write_text("old Core SDLActivity", encoding="utf-8")

            manifest_path = root / "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(json.dumps({
                "sdlJavaPackage": "com.oagin.quake4.sdl",
                "sdlNativeJniPrefix": "com_oagin_quake4_sdl",
                "sdlJavaSourceSha256": "a" * 64,
            }), encoding="utf-8")
            native = root / "quake4-runtime/src/main/jniLibs/arm64-v8a/libquake4.so"
            native.parent.mkdir(parents=True)
            native.write_bytes(b"immutable-native-core")

            downloader.apply_quake4_java_host_overlay(root, source_backup)

            activity = (java_root / "SDLActivity.java").read_text(encoding="utf-8")
            surface = (java_root / "SDLSurface.java").read_text(encoding="utf-8")
            metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
            source_hash = downloader.quake4_sdl_java_source_hash(java_root)
            self.assertNotIn("OaginTouchControlsView", activity)
            self.assertIn("OAGIN_QUAKE4_NATIVE_TOUCH_COORDINATES_V1", surface)
            self.assertIn("SDLActivity.onNativeTouch(", surface)
            self.assertEqual(source_hash, metadata["sdlJavaSourceSha256"])
            self.assertEqual(source_hash, metadata["oaginJavaHostOverlaySourceSha256"])
            self.assertEqual("oagin-quake4-sdl3-native-touch-v1", metadata["oaginJavaHostOverlayPatchId"])
            self.assertEqual(b"immutable-native-core", native.read_bytes())

    def test_quake4_is_included_in_runtime_and_final_apk_provenance_verification(self):
        matrix = self.read("scripts/verify_arm64_runtime_matrix.py")
        apk = self.read("scripts/verify_oagin_arm64_apk.py")
        audit = self.read("tools/audit_android_arm64_readiness.py")
        self.assertIn('"Quake 4": {', matrix)
        self.assertIn("EXTRA_JAVA_PACKAGES = {\"Quake 4\": \"com.oagin.quake4.sdl\"}", matrix)
        self.assertIn("Quake 4 runtime asset checksum mismatch", matrix)
        self.assertIn('"Quake 4": "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"', apk)
        self.assertIn("verify_quake4_dex_hierarchy(dex_blobs)", apk)
        self.assertIn("--require-quake4", apk)
        self.assertIn('"quake4-runtime": "30.0.16248370"', audit)

    def test_runtime_manifest_does_not_claim_a_physical_device_smoke_test(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        self.assertIn('"androidDeviceSmokeTested": False', builder)
        self.assertIn('"commercialGameDataBundled": False', builder)
        self.assertIn('"singlePlayerAvailable": True, "multiplayerAvailable": True', builder)


    def test_quake4_core_overlay_uses_the_pinned_android_fs_cdpath_environment_contract(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        self.assertIn('setEnvironmentVariable("OPENQ4_CONTENT_ROOT", contentRoot.getAbsolutePath());', host)
        self.assertIn("File appFilesDirectory = getFilesDir();", host)
        self.assertIn("Quake4PackageStorage.verifyInstalledCoreContent(appFilesDirectory)", host)
        self.assertNotIn('"fs_cdpath", contentRoot.getAbsolutePath()', host)
        docs = self.read("docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md")
        self.assertIn("OPENQ4_CONTENT_ROOT", docs)
        self.assertIn("Sys_DefaultCDPath()", docs)

    def test_quake4_canonicalizes_android_files_dir_alias_without_weakening_core_link_checks(self):
        storage = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4PackageStorage.java")
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        runtime_gradle = self.read("quake4-runtime/build.gradle")
        self.assertIn("Files.isSymbolicLink(filesDir.toPath())", storage)
        self.assertIn("File canonical = filesDir.getCanonicalFile();", storage)
        self.assertIn("canonicalPrivateRoot(filesDir)", storage)
        self.assertNotIn("checkNoLink(filesDir)", storage)
        self.assertIn("checkNoLink(new File(canonicalRoot, relative))", storage)
        self.assertIn("QUAKE4_PRIVATE_FILES_ROOT", host)
        self.assertIn("testImplementation 'junit:junit:4.13.2'", runtime_gradle)
        unit_test = self.read("quake4-runtime/src/test/java/com/oagin/quake4/Quake4PackageStorageTest.java")
        self.assertIn("canonicalizesSystemManagedParentAliasForFilesDirectory", unit_test)
        self.assertIn("rejectsFilesDirectoryThatIsItselfASymbolicLink", unit_test)

    def test_quake4_sets_process_working_directory_through_the_apk_owned_jni_host(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        native_host = self.read("app/src/main/cpp/oagin_core_host_jni.cpp")
        self.assertIn("setWorkingDirectory(data);", host)
        self.assertIn('System.loadLibrary("oagin_core_host");', host)
        self.assertIn("nativeChdir(path)", host)
        self.assertIn("Could not set Quake 4 process working directory:", host)
        self.assertNotIn("Os.chdir(", host)
        self.assertIn('"+set", "fs_basepath", data.getAbsolutePath()', host)
        self.assertIn("processWorkingDirectory=", host)
        self.assertIn("Java_com_oagin_quake4_Quake4Activity_nativeChdir", native_host)
        self.assertIn("::chdir(path)", native_host)
        self.assertIn("return error_number;", native_host)
        workflow = self.read(".github/workflows/python-regressions.yml")
        self.assertIn(":app:externalNativeBuildDebug", workflow)
        docs = self.read("docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md")
        self.assertIn("Sys_DefaultBasePath()", docs)
        self.assertIn("nativeChdir", docs)
        self.assertIn("liboagin_core_host.so", docs)

    def test_quake4_isolated_sdl_host_records_library_argument_and_native_startup_phases(self):
        host = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4Activity.java")
        diagnostics = self.read("quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java")
        self.assertIn("Quake4ProcessDiagnostics.initialize(this)", host)
        self.assertIn("QUAKE4_NATIVE_LIBRARY_LOAD_START", host)
        self.assertIn("QUAKE4_NATIVE_LIBRARY_LOAD_OK", host)
        self.assertIn("QUAKE4_ARGUMENTS_READY", host)
        self.assertIn("QUAKE4_CORE_CONTENT_VERIFY_START", host)
        self.assertIn("QUAKE4_CORE_CONTENT_VERIFY_OK", host)
        self.assertIn("preparationElapsedMs=", host)
        self.assertIn("elapsedMs=", host)
        self.assertIn("QUAKE4_SDL_MAIN_ENTER", host)
        self.assertIn("QUAKE4_SDL_MAIN_RETURNED", host)
        self.assertIn("QUAKE4_PROCESS_UNCAUGHT_EXCEPTION", diagnostics)
        self.assertIn('new File(logs, "oagin.log")', diagnostics)

    def test_quake4_launcher_captures_isolated_native_process_exit_and_engine_log(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        reporter = self.read("app/src/main/java/com/oagin/app/engine/quake4/Quake4ProcessExitReporter.java")
        self.assertIn("Quake4ProcessExitReporter.capture(this)", activity)
        self.assertIn("ApplicationExitInfo.REASON_CRASH_NATIVE", reporter)
        self.assertIn("getTraceInputStream()", reporter)
        self.assertIn("QUAKE4_NATIVE_TOMBSTONE_SAVED", reporter)
        self.assertIn("openq4.log", reporter)
        self.assertIn("QUAKE4_POST_EXIT_ENGINE_LOG", reporter)



    def test_quake4_standalone_sdl3_jar_compiles_shared_viewport_without_duplicate_runtime_sources(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        patcher = self.read("tools/patch_quake4_sdl_viewport_java_build.py")
        runtime = self.read("quake4-runtime/build.gradle")

        patch_call = (
            'python3 "$ROOT/tools/patch_quake4_sdl_viewport_java_build.py" '
            '--sdl-source "$SDL_SOURCE" '
            '--touchcontrols-source "$ROOT/oagin-touchcontrols/src/main/java/com/oagin/touchcontrols" '
            '--diagnostics-source "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java" '
            '--touch-coordinates-source "$ROOT/quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java"'
        )
        # The builder intentionally uses shell line continuations for readability.
        # Normalize them before comparing, while retaining the complete command
        # and argument-order requirement.
        normalized_builder = " ".join(builder.replace(chr(92) + "\n", " ").split())
        self.assertIn(" ".join(patch_call.split()), normalized_builder)
        self.assertLess(builder.index("patch_sdl_aspect_viewport.py"),
                        builder.index("patch_quake4_sdl_surface_contract.py"))
        self.assertLess(builder.index("patch_quake4_sdl_surface_contract.py"),
                        builder.index("patch_quake4_sdl_viewport_java_build.py"))
        self.assertLess(builder.index("patch_quake4_sdl_viewport_java_build.py"),
                        builder.index("prepare_android_deps.py"))
        self.assertIn("add_jar(SDL3-jar", patcher)
        self.assertIn('sdl_sources = "$" + "{SDL_JAVA_SOURCES}"', patcher)
        self.assertIn('oagin_sources = "$" + "{OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}"', patcher)
        self.assertIn('expected_jar_sources = "SOURCES " + sdl_sources + " " + oagin_sources', patcher)
        self.assertIn("OaginGameViewport.java", patcher)
        self.assertIn("OaginViewportGeometry.java", patcher)
        self.assertIn("SDL_JAVA_SOURCES is not modified", patcher)
        self.assertIn("Quake4ProcessDiagnostics.java", patcher)
        self.assertIn("Quake4TouchCoordinates.java", patcher)
        self.assertIn("--touch-coordinates-source", patcher)
        self.assertIn('"oaginTouchCoordinatesSourceSha256"', builder)
        self.assertIn("android-project/oagin-quake4", patcher)
        self.assertIn("implementation project(':oagin-touchcontrols')", runtime)
        self.assertIn('"oaginViewportJavaSourceSha256": viewport_digest.hexdigest()', builder)
        self.assertIn('"oaginViewportJavaBuildPatchSha256"', builder)
        # Only the SDL host package is copied to the Core; the shared viewport
        # classes remain supplied by the existing Android library dependency.
        self.assertIn('cp -a "$SDL_JAVA/." "$OUT/java/com/oagin/quake4/sdl/"', builder)

    def test_quake4_sdl3_jar_stages_touch_coordinates_class_and_is_idempotent(self):
        import subprocess
        import sys
        import tempfile

        patcher = ROOT / "tools/patch_quake4_sdl_viewport_java_build.py"
        touchcontrols = ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols"
        diagnostics = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java"
        coordinates = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java"

        with tempfile.TemporaryDirectory(prefix="oagin-quake4-sdl3-jar-") as temporary:
            sdl_source = Path(temporary) / "sdl3"
            sdl_source.mkdir()
            cmake = sdl_source / "CMakeLists.txt"
            cmake.write_text(
                "add_jar(SDL3-jar\n"
                "    SOURCES " + chr(36) + "{SDL_JAVA_SOURCES}\n"
                ")\n",
                encoding="utf-8",
            )
            command = [
                sys.executable, str(patcher),
                "--sdl-source", str(sdl_source),
                "--touchcontrols-source", str(touchcontrols),
                "--diagnostics-source", str(diagnostics),
                "--touch-coordinates-source", str(coordinates),
            ]
            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)

            staged = sdl_source / "android-project/oagin-quake4/Quake4TouchCoordinates.java"
            self.assertEqual(coordinates.read_text(encoding="utf-8"), staged.read_text(encoding="utf-8"))
            cmake_text = cmake.read_text(encoding="utf-8")
            self.assertEqual(1, cmake_text.count("Quake4TouchCoordinates.java"))
            expected_sources = (
                "SOURCES " + chr(36) + "{SDL_JAVA_SOURCES} "
                + chr(36) + "{OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}"
            )
            self.assertIn(expected_sources, cmake_text)
            self.assertNotIn("list(APPEND SDL_JAVA_SOURCES", cmake_text)

    def test_quake4_sdl3_jar_migrates_cached_three_helper_patch_without_rebuilding_cache(self):
        import subprocess
        import sys
        import tempfile

        patcher = ROOT / "tools/patch_quake4_sdl_viewport_java_build.py"
        touchcontrols = ROOT / "oagin-touchcontrols/src/main/java/com/oagin/touchcontrols"
        diagnostics = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/Quake4ProcessDiagnostics.java"
        coordinates = ROOT / "quake4-runtime/src/main/java/com/oagin/quake4/Quake4TouchCoordinates.java"

        with tempfile.TemporaryDirectory(prefix="oagin-quake4-sdl3-legacy-cache-") as temporary:
            sdl_source = Path(temporary) / "sdl3"
            sdl_source.mkdir()
            cmake = sdl_source / "CMakeLists.txt"
            prefix = chr(36) + "{SDL3_SOURCE_DIR}/android-project/"
            legacy_sources = (
                prefix + "oagin-touchcontrols/OaginGameViewport.java",
                prefix + "oagin-touchcontrols/OaginViewportGeometry.java",
                prefix + "oagin-quake4/Quake4ProcessDiagnostics.java",
            )
            marker = "# OAgin Quake 4: compile the shared viewport and diagnostics bridge with the SDL3 Android host."
            legacy = (
                marker + "\n"
                "set(OAGIN_QUAKE4_ANDROID_JAVA_SOURCES\n"
                + "".join('  "' + source + '"\n' for source in legacy_sources)
                + ")\n"
                "add_jar(SDL3-jar\n"
                "    SOURCES " + chr(36) + "{SDL_JAVA_SOURCES} "
                + chr(36) + "{OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}\n"
                ")\n"
            )
            cmake.write_text(legacy, encoding="utf-8")
            command = [
                sys.executable, str(patcher),
                "--sdl-source", str(sdl_source),
                "--touchcontrols-source", str(touchcontrols),
                "--diagnostics-source", str(diagnostics),
                "--touch-coordinates-source", str(coordinates),
            ]

            for _ in range(2):
                result = subprocess.run(command, text=True, capture_output=True, check=False)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)

            migrated = cmake.read_text(encoding="utf-8")
            self.assertEqual(1, migrated.count("Quake4TouchCoordinates.java"))
            self.assertEqual(1, migrated.count(marker))
            self.assertIn("Quake4TouchCoordinates.java", migrated)
            self.assertIn(
                "SOURCES " + chr(36) + "{SDL_JAVA_SOURCES} "
                + chr(36) + "{OAGIN_QUAKE4_ANDROID_JAVA_SOURCES}",
                migrated,
            )
            self.assertNotIn("list(APPEND SDL_JAVA_SOURCES", migrated)

    def test_quake4_builder_patches_android_activity_owned_sdl3_window_and_runs_platform_tests(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        patcher = self.read("tools/patch_quake4_android_window_placement.py")
        patch_call = 'python3 "$ROOT/tools/patch_quake4_android_window_placement.py" --source "$SOURCE"'
        self.assertIn('git -C "$CACHE" worktree add --detach "$SOURCE" "$UPSTREAM_COMMIT"', builder)
        self.assertIn(patch_call, builder)
        self.assertIn("python3 tools/tests/sdl3_strict_window.py", builder)
        self.assertIn("python3 tools/tests/sdl3_multidisplay_windowing.py", builder)
        self.assertLess(builder.index(patch_call), builder.index("mesonbuild.mesonmain subprojects download sdl3"))
        self.assertIn("SDL3_IsAndroidActivityWindow", patcher)
        self.assertIn("SDL_SetWindowPosition", patcher)
        self.assertIn("SDL_SetWindowSize", patcher)
        self.assertIn("SDL3_SetWindowFullscreenCompat", patcher)
        self.assertIn("SDL3_SetWindowFullscreenModeCompat", patcher)
        self.assertIn("SDL3_SetFullscreenState( parms.fullScreen || SDL3_IsAndroidActivityWindow() );", patcher)
        self.assertIn("patch_fullscreen_state_assignments(source)", patcher)
        self.assertIn("patch_multidisplay_fullscreen_assertions(source)", patcher)
        self.assertIn("patch_multidisplay_visibility_assertion(source)", patcher)
        self.assertIn("SDL3_SetWindowFullscreenModeCompat( NULL)", patcher)
        self.assertIn("SDL3_SetWindowFullscreenCompat( false)", patcher)
        self.assertIn("SDL3_SetWindowFullscreenCompat( true)", patcher)
        self.assertIn('require_before(screen_parms, "SDL3_SetWindowFullscreenCompat( true)"', patcher)
        self.assertIn("required_fullscreen_assertions = (", patcher)
        self.assertIn("Legacy raw SDL fullscreen-mode assertion remains", patcher)
        self.assertIn('SDL_SetWindowFullscreen(s_sdlWindow, true)', patcher)
        self.assertIn("legacy_old = (", patcher)
        self.assertIn("strict_old = (", patcher)
        self.assertIn("expected one of each", patcher)
        self.assertIn("!androidActivityWindow && before.fullscreen", patcher)
        self.assertIn("AndroidActivitySurface", patcher)
        self.assertIn("AndroidActivityDisplayModes", patcher)
        self.assertIn("android_test + android_display_test + \"static void Failures() {\"", patcher)
        self.assertIn("Android Activity Surface and display-mode regressions", patcher)
        self.assertIn("androidActivityWindow || (parms.fullScreen && !spannedDesktop)", patcher)
        self.assertIn("SDL3_SetWindowVisibilityCompat(true)", patcher)
        self.assertIn("fullscreen startup routes visibility through platform compatibility after mode transition", patcher)
        self.assertIn("align fullscreen visibility ordering assertion with Android compatibility helper", patcher)
        self.assertIn("splash is stacked above the Activity-aware visible render window", patcher)
        self.assertIn("align splash stacking assertion with Android visibility compatibility helper", patcher)
        self.assertIn("legacy_splash_pattern = re.compile(", patcher)
        self.assertIn("whitespace-tolerant expression", patcher)
        self.assertIn("SDL_SetWindowBordered", patcher)
        self.assertIn("android-activity-owned-surface-v9", builder)
        self.assertIn("OAGIN_ANDROID_IGNORE_SAVED_DESKTOP_VISIBILITY_V1", patcher)
        self.assertIn("if (!androidActivityWindow && request->maximized && !SDL_MaximizeWindow(s_sdlWindow))", patcher)
        self.assertIn("if (request->maximized && !SDL_MaximizeWindow(s_sdlWindow))", patcher)
        self.assertIn("auto baselineHidden=Applied(request);", patcher)
        self.assertIn("auto baselineMaximized=Applied(request);", patcher)
        self.assertIn("assert(hidden.hidden==baselineHidden.hidden);", patcher)
        self.assertIn("assert(maximized.maximized==baselineMaximized.maximized);", patcher)
        self.assertIn("androidWindowPlacementPatchSha256", builder)
        self.assertIn("patchedOpenQ4Sdl3BackendSha256", builder)

    def test_quake4_meson_repair_restores_only_a_coredata_referenced_legacy_cross_file(self):
        import subprocess
        import sys
        import tempfile

        helper = ROOT / "tools/repair_quake4_meson_crossfiles.py"
        commit = "0fc858e6e7ea771859c122249a255a402f9c6363"
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-meson-crossfile-") as temporary:
            root = Path(temporary)
            build_dir = root / "build"
            coredata_dir = build_dir / "meson-private"
            temp_root = root / ".tmp"
            legacy = temp_root / f"quake4-openq4-{commit}-51945557030-1" / "arm64.ini"
            cross = root / ".cache/quake4/meson-cross-files/arm64.ini"
            coredata_dir.mkdir(parents=True)
            temp_root.mkdir()
            cross.parent.mkdir(parents=True)
            cross.write_text("[binaries]\\nc = 'clang'\\n", encoding="utf-8")
            # Meson coredata is a pickle; the absolute cross-file path is stored
            # as a plain string. Include an unrelated path to prove the helper
            # only restores this commit's exact OAgin .tmp workspace pattern.
            coredata = b"meson-coredata:" + str(legacy).encode() + b"\\n/tmp/unrelated/arm64.ini"
            (coredata_dir / "coredata.dat").write_bytes(coredata)
            command = [
                sys.executable, str(helper),
                "--build-dir", str(build_dir),
                "--root", str(root),
                "--commit", commit,
                "--cross-file", str(cross),
            ]
            first = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)
            self.assertEqual(cross.read_bytes(), legacy.read_bytes())
            self.assertFalse((root / "tmp/unrelated/arm64.ini").exists())
            second = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(0, second.returncode, second.stdout + second.stderr)
            self.assertEqual(cross.read_bytes(), legacy.read_bytes())

    def test_quake4_builder_uses_persistent_meson_cross_file_and_repairs_legacy_path(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        helper = self.read("tools/repair_quake4_meson_crossfiles.py")
        self.assertIn('CROSS_FILE="$BUILD_CACHE/meson-cross-files/arm64.ini"', builder)
        self.assertIn('python3 tools/build/android_cross.py --ndk "$NDK" --api 24 --out "$CROSS_FILE"', builder)
        self.assertIn('--cross-file "$CROSS_FILE"', builder)
        self.assertIn('python3 "$ROOT/tools/repair_quake4_meson_crossfiles.py"', builder)
        self.assertIn('build_dir / "meson-private" / "coredata.dat"', helper)
        self.assertNotIn('--out "$WORK/arm64.ini"', builder)

    def test_quake4_android_empty_rpath_is_removed_before_native_link_and_attested(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        patcher = self.read("tools/patch_quake4_android_empty_rpath.py")
        patch_call = 'python3 "$ROOT/tools/patch_quake4_android_empty_rpath.py" "$BUILD_DIR/build.ninja"'

        self.assertIn(patch_call, builder)
        self.assertLess(builder.index('bash tools/build/meson_setup.sh setup "$BUILD_DIR"'),
                        builder.index(patch_call))
        self.assertLess(builder.index(patch_call),
                        builder.index('bash tools/build/meson_setup.sh compile -C "$BUILD_DIR"'))
        self.assertIn('TARGET = re.compile(r"^build\\s+libquake4\\.so:")', patcher)
        self.assertIn('link_line.count("-Wl,--start-group") != 1', patcher)
        self.assertIn('link_line.count("-Wl,--end-group") != 1', patcher)
        self.assertIn('link_line.count("-Wl,-rpath,")', patcher)
        self.assertIn("androidEmptyRpathPatchSha256", builder)
        self.assertIn("empty_rpath_patcher", builder)
        # This is a generated-link-command correction, not an engine-source or global linker change.
        self.assertIn("libquake4.so", patcher)
        self.assertIn("nativeLibraryDir", self.read("docs/QUAKE4_OPENQ4_ANDROID_RUNTIME.md"))

    def test_quake4_native_build_uses_pristine_provenance_cache_and_bounded_patch_worktree(self):
        builder = self.read("scripts/build_quake4_android_arm64.sh")
        verifier = self.read("scripts/verify_quake4_source_provenance.py")

        self.assertIn('git -C "$CACHE" worktree add --detach "$SOURCE" "$UPSTREAM_COMMIT"', builder)
        self.assertIn('BUILD_CACHE="$ROOT/.cache/quake4-android-arm64-$UPSTREAM_COMMIT"', builder)
        self.assertIn('SOURCE="$BUILD_CACHE/openq4-source"', builder)
        self.assertIn('git -C "$CACHE" worktree list --porcelain', builder)
        self.assertIn('flock -n 9', builder)
        self.assertIn('CACHE_STATUS="$(git -C "$CACHE" status --porcelain=v1 --untracked-files=all)"', builder)
        self.assertIn('python3 "$ROOT/tools/patch_quake4_android_window_placement.py" --source "$SOURCE"', builder)
        self.assertIn('SDL_SOURCE="$SOURCE/subprojects/$SDL_DIR"', builder)
        self.assertIn('DEPS_ROOT="$BUILD_CACHE/android-deps"', builder)
        self.assertIn('OPENAL_CACHE="$BUILD_CACHE/openal-soft-$OPENAL_VERSION"', builder)
        self.assertIn('BUILD_DIR="$SOURCE/builddir/android-arm64-oagin"', builder)
        self.assertIn('Removing stale per-run Quake 4 workspace', builder)
        self.assertIn('Removing interrupted Quake 4 install-stage duplicate', builder)
        self.assertIn('At least 3 GiB of free space is required for the Quake 4 source/build workspace', builder)
        self.assertIn('Repairing incomplete Quake 4 source checkout', builder)
        self.assertIn('"$status_code" == " M" && "$changed_path" == content/baseoq4/*', builder)
        self.assertIn('restore them from the pin', builder)
        self.assertIn('rm -rf -- "$STAGE"', builder)
        self.assertIn('setup --reconfigure "$BUILD_DIR"', builder)
        self.assertIn('--clean-source "$CACHE" --patched-source "$SOURCE" --build-dir "$BUILD_DIR"', builder)
        self.assertIn('if git -C "$CACHE" worktree list --porcelain | grep -Fqx "worktree $SOURCE"; then', builder)
        self.assertIn('git -C "$CACHE" worktree remove --force "$SOURCE"', builder)
        self.assertIn('native_reference_count == 0 and relocated_reference_count == 0', builder)
        self.assertIn("EXPECTED_PATCHED_PATHS = {", verifier)
        self.assertIn("src/sys/sdl3/sdl3_backend.cpp", verifier)
        self.assertIn("src/ui/RetainedUI.cpp", verifier)
        self.assertIn("src/sys/sdl3/sdl3_backend.cpp|src/ui/RetainedUI.cpp|src/framework/EventLoop.cpp|src/framework/Session_menu.cpp|src/framework/Session.h|src/framework/Session_local.h|subprojects/rmlui.wrap|tools/tests/sdl3_strict_window.py|tools/tests/sdl3_multidisplay_windowing.py", builder)
        self.assertIn('git -C "$SOURCE" restore --source="$UPSTREAM_COMMIT" --worktree -- "${PATCHED_SOURCE_FILES[@]}"', builder)
        self.assertIn("Restored the twenty-two reviewed Quake 4 patch targets to pinned upstream", builder)
        self.assertIn("src/framework/EventLoop.cpp", verifier)
        self.assertIn("src/framework/Session_menu.cpp", verifier)
        self.assertIn("src/framework/Session.h", verifier)
        self.assertIn("src/framework/Session_local.h", verifier)
        self.assertIn("subprojects/rmlui.wrap", verifier)
        self.assertIn("tools/tests/sdl3_strict_window.py", verifier)
        self.assertIn("tools/tests/sdl3_multidisplay_windowing.py", verifier)
        self.assertIn("content/baseoq4/pak0/guis/menu/settings/system.gui", verifier)
        self.assertIn("content/baseoq4/pak0/strings/hungarian_openq4.lang", verifier)
        self.assertIn("Android patch worktree changed src/game or src/mpgame source contents", verifier)
        self.assertIn('"androidPatchedSourceSha256"', builder)
        self.assertIn('"androidPatchedSourceFiles"', builder)
        self.assertIn('"buildCacheMode": "persistent-incremental-worktree"', builder)

    def test_quake4_runner_materializes_only_the_shared_regression_lfs_inputs(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        helper = self.read("scripts/prepare_quake4_lfs_inputs.py")
        required = (
            "third_party/sources/chocolate-doom-master.zip",
            "third_party/sources/dhewm3-master.zip",
            "third_party/sources/SDL2-2.32.10.tar.gz",
            "third_party/sources/openal-soft-1.25.2.tar.gz",
            "third_party/sources/quake2-8.70.zip",
            "third_party/sources/uhexen2-master.zip",
            "third_party/sources/ioq3-main.zip",
        )
        for path in required:
            self.assertIn(path, workflow)
            self.assertIn(path, helper)
        self.assertIn('git lfs fetch origin "$fetch_ref" --include="$Q4_LFS_INCLUDE" --exclude=""', workflow)
        self.assertIn('git lfs checkout "${Q4_LFS_REQUIRED[@]}"', workflow)
        self.assertIn("scripts/prepare_quake4_lfs_inputs.py --root", workflow)
        self.assertIn('run_git(root, "lfs", "ls-files", "--long")', helper)
        self.assertIn('"LocalMediaDir="', helper)
        self.assertIn('Git LFS uses an external/shared media directory', helper)
        self.assertIn('may_prune_media = media_dir == expected_media_dir', helper)
        self.assertIn("git lfs fsck --objects", workflow)

    def test_quake4_lfs_pruner_parses_full_object_ids_and_rejects_unsafe_paths(self):
        import importlib.util
        helper_path = ROOT / "scripts/prepare_quake4_lfs_inputs.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_lfs_inputs", helper_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        import sys
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        oid = "a" * 64
        entries = module.parse_lfs_listing(f"{oid} * third_party/sources/example.zip\n")
        self.assertEqual(entries["third_party/sources/example.zip"].oid, oid)
        self.assertEqual(entries["third_party/sources/example.zip"].state, "*")
        with self.assertRaises(ValueError):
            module.parse_lfs_listing(f"{oid} * ../outside.zip\n")

    def test_quake4_lfs_git_directory_strips_git_cli_newline(self):
        import importlib.util
        import tempfile
        from unittest import mock

        helper_path = ROOT / "scripts/prepare_quake4_lfs_inputs.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_lfs_gitdir", helper_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        import sys
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        with tempfile.TemporaryDirectory(prefix="oagin-quake4-lfs-gitdir-") as temp:
            root = Path(temp)
            git_dir = root / ".git"
            git_dir.mkdir()
            # Git CLI output is newline-terminated; a literal backslash-n is not.
            with mock.patch.object(module, "run_git", return_value=f"{git_dir}\n"):
                self.assertEqual(module.repository_git_dir(root), git_dir.resolve())

        with mock.patch.object(module, "run_git", return_value="\n"):
            with self.assertRaisesRegex(ValueError, "empty path"):
                module.repository_git_dir(Path(tempfile.gettempdir()))

    def test_quake4_lfs_pruner_never_follows_sharded_cache_symlinks(self):
        import importlib.util
        import tempfile
        helper_path = ROOT / "scripts/prepare_quake4_lfs_inputs.py"
        spec = importlib.util.spec_from_file_location("oagin_quake4_lfs_symlink_test", helper_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        import sys
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)

        oid = "b" * 64
        with tempfile.TemporaryDirectory(prefix="oagin-quake4-lfs-") as temp:
            root = Path(temp)
            media = root / "media"
            outside = root / "outside"
            media.mkdir()
            outside.mkdir()
            (outside / oid).write_bytes(b"do not delete")
            (media / oid[:2]).symlink_to(outside, target_is_directory=True)
            entries = {"example": module.LfsEntry(oid, "*", "example")}
            with self.assertRaises(ValueError):
                module.prune_unneeded_media(media, entries, set())
            self.assertEqual((outside / oid).read_bytes(), b"do not delete")

    def test_quake4_native_build_preserves_diagnostics_after_a_failed_build(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("Preserve Quake 4 build diagnostics", workflow)
        self.assertIn('tail -n 160 "$LOG"', workflow)
        self.assertIn('oagin-native-diagnostics/quake4', workflow)
        self.assertIn("Recover previous Quake 4 build logs before retry", workflow)
        self.assertIn('if [[ -f "$candidate" ]] && { [[ -z "$LATEST_LOG" ]] || [[ "$candidate" -nt "$LATEST_LOG" ]]; }; then', workflow)
        self.assertNotIn('ls -1t "${PRIOR_LOGS[@]}" | head -n1', workflow)
        self.assertIn("recovered-before-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT.log", workflow)
        self.assertIn('tail -n 180 "$DEST"', workflow)
        self.assertIn("clean: ${{ matrix.id != 'doom3bfg' && matrix.id != 'rtcw' && matrix.id != 'quake4' }}", workflow)
        self.assertIn("Restore Quake 4 tracked sources without deleting incremental caches", workflow)
        self.assertIn('git reset --hard "$GITHUB_SHA"', workflow)
        self.assertIn('.cache/quake4-android-arm64-0fc858e6e7ea771859c122249a255a402f9c6363', workflow)


    def test_package_only_selector_completes_without_an_empty_matrix_failure(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        outputs = workflow.split("  select-engines:\n", 1)[1].split("    steps:", 1)[0]
        selector = workflow.split('elif choice == "package":', 1)[1].split("\n          else:", 1)[0]
        handoff = workflow.split("  package-only-handoff:", 1)[1].split("\n  build-engine:", 1)[0]

        self.assertIn("package_only: ${{ steps.select.outputs.package_only }}", outputs)
        self.assertIn('selected = [{"id": "package-only"}]', selector)
        self.assertIn('package_only = "true"', selector)
        self.assertIn('release_selected = [] if package_only == "true"', workflow)
        self.assertIn('print("package_only=" + package_only)', workflow)
        self.assertIn("needs: select-engines", handoff)
        self.assertIn("outputs.package_only == 'true'", handoff)
        self.assertIn("no native engine builder is selected", handoff)
        self.assertNotIn("build_one_android_arm64.sh", handoff)

        build_job = workflow.split("  build-engine:" + chr(10), 1)[1].split(chr(10) + "  publish-engine-release:", 1)[0]
        self.assertIn("outputs.package_only != 'true'", build_job)
        self.assertIn("matrix: ${{ fromJSON(needs.select-engines.outputs.matrix) }}", build_job)


if __name__ == "__main__":
    unittest.main()
