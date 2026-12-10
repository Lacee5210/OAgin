from __future__ import annotations
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SeriousSamIntegrationTests(unittest.TestCase):
    def read(self, rel: str) -> str:
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_module_is_included_and_linked_into_app(self):
        self.assertIn(":serioussam-runtime", self.read("settings.gradle"))
        self.assertIn("implementation project(':serioussam-runtime')", self.read("app/build.gradle"))
        self.assertIn("versionCode 37", self.read("app/build.gradle"))
        self.assertIn("versionName '0.5.29'", self.read("app/build.gradle"))

    def test_engine_registry_uses_runtime_adapter_not_metadata_descriptor(self):
        source = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        self.assertIn("new SeriousSamRuntimeAdapter()", source)
        self.assertNotRegex(source, r'descriptor\("serioussam"')

    def test_adapter_is_initialized_and_status_is_shown(self):
        source = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("SeriousSamRuntimeAdapter.initialize(getApplicationContext())", source)
        self.assertIn("launchSeriousSamProfile(launchGameId, launchProfileId)", source)
        self.assertIn("SeriousSamRuntimeStatus", source)
        self.assertIn("Serious Sam Classic: The Second Encounter", source)

    def test_complete_gro_inventory_is_declared(self):
        spec = self.read("app/src/main/java/com/oagin/app/engine/serioussam/SeriousSamRuntimeSpec.java")
        expected = ["SE1_00.gro", "SE1_00_Extra.gro", "SE1_00_ExtraTools.gro", "SE1_00_Levels.gro",
                    "SE1_00_Logo.gro", "SE1_00_Music.gro", "1_04_patch.gro", "1_07_tools.gro"]
        for name in expected:
            self.assertIn('"' + name + '"', spec)
        self.assertEqual(spec.count('".gro"'), 0)

    def test_runtime_manifest_is_fail_closed_and_does_not_bundle_game_data(self):
        path = ROOT / "serioussam-runtime/src/main/assets/serioussam/oagin-serioussam-runtime.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(data["nativeBuildCompleted"])
        self.assertFalse(data["native16kAligned"])
        self.assertFalse(data["commercialGameDataBundled"])
        self.assertEqual(data["nativeBuildAbi"], "arm64-v8a")
        self.assertEqual(data["jniPackage"], "com.oagin.serioussam")
        self.assertEqual(set(data["nativeLibrariesExpected"]), {"libSeriousSamOagin.so", "libc++_shared.so"})

    def test_no_commercial_game_archives_or_private_signing_keys_in_module(self):
        module = ROOT / "serioussam-runtime"
        forbidden = [p for p in module.rglob("*") if p.is_file() and p.suffix.lower() in {".gro", ".jks", ".keystore", ".p12"}]
        self.assertEqual(forbidden, [])

    def test_release_workspace_excludes_commercial_gro_and_private_signing_keys(self):
        forbidden_extensions = {".gro", ".jks", ".keystore", ".p12"}
        forbidden = [p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower() in forbidden_extensions]
        self.assertEqual(forbidden, [])
        self.assertFalse((ROOT / "third_party/serious-sam-source").exists())

    def test_surface_lifecycle_releases_native_window_references_and_does_not_exit_app_process(self):
        native = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/AndroidBindings/bindings.cpp")
        self.assertIn("ANativeWindow_acquire(window)", native)
        self.assertIn("ANativeWindow_release(window)", native)
        self.assertIn("ANativeWindow_release(previous)", native)
        self.assertIn("g_javaWM->DetachCurrentThread()", native)
        self.assertNotIn("exit(0)", native)

    def test_activity_back_and_destroy_request_engine_quit_before_finishing(self):
        activity = self.read("serioussam-runtime/src/main/java/com/oagin/serioussam/SeriousSamActivity.java")
        surface = self.read("serioussam-runtime/src/main/java/com/oagin/serioussam/SeriousSamSurface.java")
        events = self.read("serioussam-runtime/src/main/java/com/oagin/serioussam/NativeEvents.java")
        self.assertIn("@Override public void onBackPressed()", activity)
        self.assertIn('if (event.getAction() == KeyEvent.ACTION_UP) requestEngineQuit();', activity)
        self.assertIn("requestEngineQuit();", activity[activity.index("@Override protected void onDestroy()") :])
        self.assertIn('activity.executeShell("Quit();");', surface)
        self.assertIn("activity.markNativeEngineExited();", events)
        self.assertIn("private volatile boolean nativeEngineExited", activity)
        self.assertIn("private boolean nativeQuitRequested", activity)

    def test_serioussam_jni_namespace_is_consistent(self):
        native = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/AndroidBindings/bindings.cpp")
        java = self.read("serioussam-runtime/src/main/java/com/oagin/serioussam/SeriousSamSurface.java")
        activity = self.read("serioussam-runtime/src/main/java/com/oagin/serioussam/SeriousSamActivity.java")
        self.assertIn('com/oagin/serioussam/NativeEvents', native)
        self.assertIn('GetStaticMethodID(g_NativeEvents, "requestExit", "()V")', native)
        self.assertIn('public static void requestExit()', self.read("serioussam-runtime/src/main/java/com/oagin/serioussam/NativeEvents.java"))
        self.assertNotIn('exit(0)', native)
        self.assertIn('return nullptr;', native)
        for method in ["nInitialize", "nSetSurface", "nOnStart", "nOnStop"]:
            self.assertIn("Java_com_oagin_serioussam_SeriousSamSurface_" + method, native)
            self.assertIn("native void " + method, java)
        for method in ["setAxisValue", "shiftAxisValue", "nDispatchKeyEvent", "nShellExecute", "nConfirmEditText", "nCancelEditText"]:
            self.assertIn("Java_com_oagin_serioussam_SeriousSamActivity_" + method, native)
            self.assertIn("native void " + method, activity)

    def test_lp64_port_keeps_serialized_scalars_32_bit(self):
        base = "serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Types.h"
        header = self.read(base)
        adapters = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/AndroidAdapters/android-adapters.h")
        self.assertIn("typedef std::int32_t       SLONG", header)
        self.assertIn("typedef std::uint32_t      ULONG", header)
        self.assertIn("typedef std::int32_t INDEX", header)
        self.assertIn("sizeof(INDEX) == 4", header)
        self.assertIn("sizeof(void *) == 8", adapters)
        self.assertNotIn("sizeof(void *) == 4", adapters)

    def test_pointer_values_are_not_stored_in_32_bit_engine_scalars(self):
        base = "serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine"
        files = [
            "Base/Lists.cpp", "Templates/BSP.cpp", "Templates/BSP.h", "Math/ObjectSector.cpp",
            "Math/Object3D_CSG.cpp", "Sound/SoundObject.cpp", "Sound/SoundObject.h",
            "Entities/Entity.cpp", "Entities/Entity.h", "Network/SessionState.cpp", "Network/SessionState.h",
        ]
        joined = "\n".join(self.read(f"{base}/{item}") for item in files)
        self.assertIn("std::uintptr_t", joined)
        self.assertNotRegex(joined, r"reinterpret_cast\s*<\s*ULONG\s*>")
        self.assertNotRegex(joined, r"\(ULONG\)\s*&")
        self.assertIn("std::map<BSPNode", joined)

    def test_android_adapter_uses_the_canonical_engine_rotl_implementation(self):
        adapters = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/AndroidAdapters/commons.cpp")
        types = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Types.h")
        self.assertIn("inline ULONG _rotl(ULONG ul, int bits)", types)
        self.assertIn("_rotl is already defined inline", adapters)
        self.assertNotIn("unsigned int _rotl(", adapters)
        self.assertNotIn("ULONG _rotl(", adapters)

    def test_lp64_stream_operators_do_not_duplicate_bool_and_slong(self):
        stream = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Stream.h")
        self.assertIn("operator>>(SLONG &sl)", stream)
        self.assertIn("operator<<(const SLONG &sl)", stream)
        self.assertNotIn("operator>>(BOOL", stream)
        self.assertNotIn("operator<<(const BOOL", stream)
        self.assertIn("BOOL aliases the 32-bit SLONG type on Android", stream)

    def test_animation_clamp_arguments_use_matching_32_bit_types(self):
        anim = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Anim.cpp")
        self.assertIn("ClampUp(aoOther.ao_iCurrentAnim, ctAnims-INDEX(1))", anim)
        self.assertIn("ClampUp(aoOther.ao_iLastAnim, ctAnims-INDEX(1))", anim)
        self.assertIn("Clamp(SLONG(fFrameNow), SLONG(0), SLONG(pOA0->oa_NumberOfFrames-1))", anim)
        self.assertIn("Clamp(iFrameNext, INDEX(0), INDEX(pOA0->oa_NumberOfFrames-1))", anim)
        self.assertNotIn("ctAnims-1L", anim)
        self.assertNotIn("  0L, pOA0->oa_NumberOfFrames-1L", anim)


    def test_console_clamps_use_explicit_32_bit_index_types(self):
        console = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Console.cpp")
        self.assertIn("Clamp(con_iLastLines, INDEX(0), INDEX(CONSOLE_MAXLASTLINES))", console)
        self.assertIn("ClampUp(con_ctLinesPrinted+INDEX(1), con_ctLines)", console)
        self.assertNotIn("0L, (INDEX)CONSOLE_MAXLASTLINES", console)
        self.assertNotIn("con_ctLinesPrinted+1L", console)

    def test_color_gamma_clamp_uses_ulong_limit_on_lp64(self):
        color = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Color.cpp")
        self.assertEqual(color.count("static_cast<ULONG>(255)"), 3)
        self.assertNotIn("255UL", color)
        self.assertIn("typedef std::uint32_t      ULONG", self.read(
            "serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Types.h"
        ))

    def test_depth_check_clamp_uses_index_bounds_on_lp64(self):
        depth = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/DepthCheck.cpp")
        self.assertIn("Clamp( gap_iOptimizeDepthReads, INDEX(0), INDEX(2))", depth)
        self.assertNotIn("0L, 2L", depth)

    def test_drawport_clamps_and_blending_alpha_use_fixed_width_types(self):
        drawport = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/DrawPort.cpp")
        self.assertEqual(drawport.count("Clamp( ogl_iFinish, INDEX(0), INDEX(3))"), 2)
        self.assertEqual(drawport.count("Clamp( d3d_iFinish, INDEX(0), INDEX(3))"), 2)
        self.assertIn("Clamp( (INDEX)(chrCurrent-'0'), INDEX(0), INDEX(9))", drawport)
        self.assertIn("ClampUp( dp_ulBlendingA, static_cast<ULONG>(255))", drawport)
        self.assertNotIn("0L, 3L", drawport)
        self.assertNotIn("255UL", drawport)

    def test_drawport_raster_pointer_crc_preserves_full_lp64_pointer(self):
        drawport = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/DrawPort.cpp")
        self.assertIn("#include <cstdint>", drawport)
        self.assertIn("const std::uintptr_t rasterAddress = reinterpret_cast<std::uintptr_t>(dp_Raster);", drawport)
        self.assertIn("#if UINTPTR_MAX > UINT32_MAX", drawport)
        self.assertIn("rasterAddress >> 32", drawport)
        self.assertNotIn("(ULONG)dp_Raster", drawport)

    def test_fog_pixel_clamps_use_fixed_width_pix_bounds(self):
        fog = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Fog_internal.h")
        self.assertIn("Clamp( pixT, PIX(0), _fog_pixSizeH-PIX(1))", fog)
        self.assertIn("_fog_pixSizeL-PIX(1)", fog)
        self.assertIn("_haze_pixSize-PIX(1)", fog)
        self.assertNotIn("0L", fog)
        self.assertNotIn("1L", fog)

    def test_drawport_renderscene_clamps_use_fixed_width_types(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/DrawPort_RenderScene.cpp")
        for channel in ("R", "G", "B"):
            self.assertIn(f"ClampUp( ((ULONG)ub{channel})<<1, static_cast<ULONG>(255))", source)
        self.assertIn("Clamp( ogl_iMaxBurstSize, INDEX(0), INDEX(9999))", source)
        self.assertIn("Clamp( d3d_iMaxBurstSize, INDEX(0), INDEX(9999))", source)
        self.assertIn("Clamp( wld_iDetailRemovingBias, INDEX(-9), INDEX(9))", source)
        self.assertIn("Clamp( gap_iUseTextureUnits, INDEX(1), ctMaxUsableTexUnits)", source)
        self.assertNotIn("255UL", source)
        self.assertNotIn("0L, 9999L", source)
        self.assertNotIn("-9L, +9L", source)

    def test_fog_texture_clamps_use_fixed_width_index_and_slong_types(self):
        fog = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Fog.cpp")
        self.assertIn("Clamp( tex_iFogSize, INDEX(4), INDEX(8))", fog)
        self.assertIn("ClampUp( _fog_fp.fp_iSizeH, INDEX(1)<<tex_iFogSize)", fog)
        self.assertIn("ClampUp( _fog_fp.fp_iSizeL, INDEX(1)<<tex_iFogSize)", fog)
        self.assertIn("Clamp( FloatToInt(fT), SLONG(0), SLONG(255))", fog)
        self.assertNotIn("4L, 8L", fog)
        self.assertNotIn("1L<<tex_iFogSize", fog)
        self.assertNotIn("0L, 255L", fog)

    def test_opengl_texture_unit_and_tbuffer_clamps_use_index_types(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Gfx_OpenGL.cpp")
        self.assertIn("Min( INDEX(GFX_MAXTEXUNITS), gl_ctRealTextureUnits)", source)
        self.assertEqual(source.count("Clamp( ogl_iTBufferEffect, INDEX(0), INDEX(2))"), 2)
        self.assertNotIn("Clamp( ogl_iTBufferEffect, 0L, 2L)", source)

    def test_graphics_library_numeric_clamps_use_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/GfxLibrary.cpp")
        expected = (
            "Clamp( ogl_iTBufferEffect, INDEX(0), INDEX(2))",
            "Clamp(   gfx_iHueShift, INDEX(0), INDEX(359))",
            "Clamp(   shd_iHueShift, INDEX(0), INDEX(359))",
            "Clamp( mdl_bFineQuality, INDEX(0), INDEX(1))",
            "Clamp( gap_iDithering, INDEX(0), INDEX(2))",
            "Clamp( gap_iSwapInterval, INDEX(0), INDEX(4))",
            "Clamp( gap_iOptimizeClipping, INDEX(0), INDEX(2))",
            "Clamp( gfx_iProbeSize, INDEX(1), INDEX(16384))",
            "Clamp( gfx_iLevels, INDEX(2), INDEX(256))",
            "ClampUp( iVal, INDEX(0xFF00))",
        )
        for marker in expected:
            self.assertIn(marker, source)
        self.assertNotIn("ogl_iTBufferEffect, 0L, 2L", source)
        self.assertNotIn("gfx_iHueShift, 0L, 359L", source)
        self.assertNotIn("mdl_bFineQuality, 0L, 1L", source)
        self.assertNotIn("gfx_iLevels, 2L", source)

    def test_graphics_wrapper_texture_limits_use_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Gfx_wrapper.cpp")
        self.assertEqual(source.count("Clamp( iMagTex, INDEX(0), INDEX(2))"), 2)
        self.assertEqual(source.count("Clamp( iMinTex, INDEX(1), INDEX(2))"), 2)
        self.assertEqual(source.count("Clamp( iMinMip, INDEX(0), INDEX(2))"), 2)
        self.assertIn("Clamp( iAnisotropyDegree, INDEX(1), _pGfx->gl_iMaxTextureAnisotropy)", source)
        self.assertIn("Clamp( iLevel, INDEX(0), _pGfx->gl_iMaxTessellationLevel)", source)
        self.assertNotIn("iMagTex, 0L, 2L", source)
        self.assertNotIn("iMinTex, 1L, 2L", source)
        self.assertIn("#include <stdint.h>", source)
        self.assertIn("reinterpret_cast<const void *>(static_cast<uintptr_t>(offset))", source)
        self.assertNotIn("(void *) offset", source)

    def test_graphics_texture_filter_clamp_uses_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Graphics.cpp")
        self.assertIn("iFilter = Clamp( iFilter, INDEX(-6), INDEX(6));", source)
        self.assertNotIn("iFilter = Clamp( iFilter, -6L, 6L);", source)

    def test_shader_lighting_clamps_use_slong_bounds(self):
        shader = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Shader.cpp")
        self.assertEqual(shader.count("ClampUp(slar,SLONG(127))"), 2)
        self.assertEqual(shader.count("ClampUp(slag,SLONG(127))"), 2)
        self.assertEqual(shader.count("ClampUp(slab,SLONG(127))"), 2)
        for channel in ("r", "g", "b"):
            self.assertEqual(shader.count(f"ub.{channel} * ("), 2)
        self.assertEqual(shader.count(",SLONG(255))"), 6)
        self.assertNotIn("127L", shader)
        self.assertNotIn(",255L)", shader)

    def test_shadow_map_mip_clamps_use_index_bounds(self):
        shadow = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/ShadowMap.cpp")
        self.assertIn("Min( sm_iLastMipLevel, sm_iFirstCachedMipLevel-INDEX(1))", shadow)
        self.assertIn("Max( shd_iStaticSize-INDEX(2), INDEX(5))", shadow)
        self.assertIn("Clamp( shd_iStaticSize, INDEX(5), INDEX(8))", shadow)
        self.assertNotIn("sm_iFirstCachedMipLevel-1L", shadow)
        self.assertNotIn("Clamp( shd_iStaticSize, 5L, 8L)", shadow)

    def test_stereo_and_texture_clamps_use_fixed_width_index_bounds(self):
        base = "serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/"
        stereo = self.read(base + "Stereo.cpp")
        self.assertIn("Clamp( gfx_iStereoOffset, INDEX(-100), INDEX(100))", stereo)
        self.assertNotIn("-100L, +100L", stereo)
        texture = self.read(base + "Texture.cpp")
        expected = (
            "Clamp( iTC, INDEX(0), INDEX(4))",
            "Clamp( tex_iNormalSize,    INDEX(5), INDEX(11))",
            "Clamp( tex_iAnimationSize, INDEX(5), INDEX(9))",
            "Clamp( tex_iFiltering, INDEX(-6), INDEX(6))",
            "Clamp( tex_iDithering, INDEX(0), INDEX(10))",
            "Clamp( tex_iEffectSize, INDEX(4), INDEX(8))",
            "Clamp( tex_iEffectFiltering, INDEX(-6), INDEX(6))",
        )
        for marker in expected:
            self.assertIn(marker, texture)
        for legacy in ("0L, 4L", "5L, 11L", "5L,  9L", "-6L, +6L", "0L, 10L", "4L, 8L"):
            self.assertNotIn(legacy, texture)

    def test_animated_texture_handles_use_distinct_pointer_field_on_lp64(self):
        texture = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Texture.cpp")
        self.assertEqual(texture.count("td_pulObjects["), 6)
        self.assertNotIn("((ULONG*)td_ulObject)[", texture)
        self.assertIn("ulTexObject = td_pulObjects[iFrameNo]", texture)
        self.assertIn("gfxSetTexture( td_pulObjects[iFr], td_tpLocal)", texture)
        self.assertIn("(td_ctFrames>1 && td_pulObjects==NULL)", texture)
        self.assertIn("(td_ctFrames<=1 && td_ulObject==NONE)", texture)
        self.assertIn("td_pulObjects = NULL;", texture)
        self.assertIn("td_ulObject = NONE;", texture)
        header = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Texture.h")
        self.assertIn("ULONG *td_pulObjects;", header)
        self.assertIn("ULONG  td_ulObject;", header)
        self.assertNotIn("union {", header[header.index("td_ulProbeObject"):header.index("td_pulFrames")])

    def test_texture_effects_fire_pixel_clamp_uses_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/TextureEffects.cpp")
        self.assertIn("Clamp( _pubDrawBuffer[pixLoc] +iHeight, INDEX(0), INDEX(255))", source)
        self.assertNotIn("Clamp( _pubDrawBuffer[pixLoc] +iHeight, 0L, 255L)", source)

    def test_sound_decoder_and_mixer_clamps_use_slong_bounds(self):
        base = "serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Sound/"
        decoder = self.read(base + "SoundDecoder.cpp")
        self.assertIn("ClampDn(pogg->ogg_slSize-slCurrentPos, SLONG(0))", decoder)
        self.assertNotIn("ClampDn(pogg->ogg_slSize-slCurrentPos, 0L)", decoder)
        mixer = self.read(base + "SoundMixer.cpp")
        self.assertIn("Clamp( slSample, SLONG(-0x7FFF), SLONG(0x7FFF))", mixer)
        self.assertNotIn("Clamp( slSample, -0x7FFFL, +0x7FFFL)", mixer)
        library = self.read(base + "SoundLibrary.cpp")
        for marker in (
            "Clamp( snd_iDevice, INDEX(-1), INDEX(15))",
            "Clamp( snd_iInterface, INDEX(0), INDEX(2))",
            "Clamp( snd_iDevice, INDEX(-1), (INDEX)(sl.sl_ctWaveDevices-1))",
        ):
            self.assertIn(marker, library)
        self.assertNotIn("Clamp( snd_iDevice, -1L, 15L)", library)
        self.assertNotIn("Clamp( snd_iInterface, 0L, 2L)", library)
        self.assertNotIn("Clamp( snd_iDevice, -1L, (INDEX)(sl.sl_ctWaveDevices-1))", library)

    def test_entity_clear_to_default_handles_bool_index_alias_safely(self):
        header = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Entities/EntityProperties.h")
        self.assertIn("#include <type_traits>", header)
        self.assertIn("std::is_same<T, BOOL>::value && !std::is_same<T, INDEX>::value", header)
        self.assertIn("ClearToDefault(INDEX &i) { i = 0; }", header)
        self.assertNotIn("ClearToDefault(BOOL &b)", header)
        self.assertIn("ClearToDefault(T &b) { b = FALSE; }", header)

    def test_model_vertex_index_pointer_serialization_is_lp64_safe(self):
        model = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Models/Model.cpp")
        self.assertIn("#include <cstdint>", model)
        self.assertIn("static_cast<INDEX>(reinterpret_cast<std::uintptr_t>(mpv_ptvTransformedVertex))", model)
        self.assertIn("static_cast<INDEX>(reinterpret_cast<std::uintptr_t>(mpv_ptvTextureVertex))", model)
        self.assertIn("reinterpret_cast<struct TransformedVertexData *>(static_cast<std::uintptr_t>(itmp))", model)
        self.assertIn("reinterpret_cast<ModelTextureVertex *>(static_cast<std::uintptr_t>(itmp))", model)
        self.assertIn("reinterpret_cast<struct TransformedVertexData *>(static_cast<std::uintptr_t>(j))", model)
        self.assertIn("reinterpret_cast<ModelTextureVertex *>(static_cast<std::uintptr_t>(j))", model)
        self.assertNotIn("(INDEX) mpv_ptvTransformedVertex", model)
        self.assertNotIn("(INDEX) mpv_ptvTextureVertex", model)
        self.assertNotIn("(INDEX) it2.Current().mpv_ptv", model)
        self.assertNotIn("0L, md_acbCollisionBox.Count()-1L", model)

    def test_render_model_view_clamps_use_slong_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Models/RenderModel_View.cpp")
        self.assertIn("Clamp( (SLONG)pswMipCol[iMipVx], SLONG(0), SLONG(255))", source)
        for marker in (
            "ClampUp( _slAR, SLONG(127))",
            "ClampUp( _slAG, SLONG(127))",
            "ClampUp( _slAB, SLONG(127))",
        ):
            self.assertIn(marker, source)
        specular_clamps = [line for line in source.splitlines() if "ClampUp(" in line and "colMdlSpec.gfxcol.ub." in line]
        self.assertEqual(len(specular_clamps), 9)
        for line in specular_clamps:
            self.assertIn("SLONG(255)", line)
        for legacy in ("0L, 255L", "_slAR, 127L", "_slAG, 127L", "_slAB, 127L", ">> 8, 255L"):
            self.assertNotIn(legacy, source)

    def test_light_render_and_model_color_clamps_use_native_integer_bounds(self):
        layer = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Light/LayerMixer.cpp")
        self.assertIn(")+PIX(1)", layer)
        self.assertIn("Clamp( shd_iDithering, INDEX(0), INDEX(5))", layer)
        self.assertIn("Clamp( shd_iFiltering, INDEX(0), INDEX(6))", layer)
        render = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Rendering/Render.cpp")
        self.assertIn("Clamp( ogl_iFinish, INDEX(0), INDEX(3))", render)
        self.assertIn("Clamp( d3d_iFinish, INDEX(0), INDEX(3))", render)
        models = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Rendering/RenderModels.cpp")
        self.assertEqual(models.count("SLONG(0), SLONG(255)"), 12)
        glare_clamps = [line for line in models.splitlines() if "ClampUp( FloatToInt(fGlare" in line]
        self.assertEqual(len(glare_clamps), 3)
        for line in glare_clamps:
            self.assertIn("SLONG(255)", line)
        self.assertIn("Clamp( mdl_iShadowQuality, INDEX(0), INDEX(3))", models)
        self.assertIn("Clamp( gfx_iLensFlareQuality, INDEX(0), INDEX(3))", models)
        for legacy in ("0L, 255L", "0L, 3L", "0L, 5L", "0L, +6L", ", 255L)"):
            self.assertNotIn(legacy, layer + render + models)

    def test_zlib_sizes_use_native_uLongf_without_pointer_aliasing(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Network/Compression.cpp")
        self.assertIn("#include <limits>", source)
        self.assertEqual(source.count("uLongf zDstSize = static_cast<uLongf>(slDstSize);"), 2)
        self.assertEqual(source.count("&zDstSize"), 2)
        self.assertEqual(source.count("static_cast<uLong>(slSrcSize)"), 2)
        self.assertEqual(source.count("std::numeric_limits<SLONG>::max()"), 2)
        self.assertNotIn("(ULONG *)&slDstSize", source)

    def test_terrain_and_ska_clamps_use_native_index_and_slong_bounds(self):
        terrain = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Terrain/Terrain.cpp")
        self.assertIn("ClampDn(iNewWidth-iOldWidth,INDEX(0))", terrain)
        self.assertIn("ClampDn(iOldWidth-iNewWidth,INDEX(0))", terrain)
        self.assertIn("ClampDn( ptdSrc->GetPixWidth() /iTiling, PIX(1))", terrain)
        self.assertIn("Clamp(psi->si_pixShadowU,PIX(0),GetShadingMapWidth()-PIX(2))", terrain)
        editing = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Terrain/TerrainEditing.cpp")
        self.assertIn("Clamp(rcExtract.rc_iLeft   , INDEX(0), ptrTerrain->tr_pixHeightMapWidth)", editing)
        self.assertEqual(editing.count("Clamp(pixY,PIX(0),pixMaxHeight-PIX(1))"), 3)
        self.assertEqual(editing.count("Clamp(pixX,PIX(0),pixMaxWidth-PIX(1))"), 3)
        terrain_misc = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Terrain/TerrainMisc.cpp")
        self.assertEqual(terrain_misc.count("SLONG(255))"), 6)
        self.assertEqual(terrain_misc.count("SLONG(127))"), 3)
        ska_model = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Ska/ModelInstance.cpp")
        self.assertEqual(ska_model.count("Clamp(iCollisionBox, INDEX(0), mi_cbAABox.Count()-INDEX(1))"), 2)
        ska_render = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Ska/RMRender.cpp")
        self.assertIn("ClampUp(iCurentFrame+INDEX(1),an.an_iFrames-INDEX(1))", ska_render)
        self.assertIn("ClampUp(iPosFrameIndex+INDEX(1),be.be_apPos.Count()-INDEX(1))", ska_render)

    def test_network_module_clamps_use_index_bounds(self):
        player = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Network/PlayerSource.cpp")
        self.assertIn("Clamp(cli_iSendBehind, INDEX(0), INDEX(3))", player)
        server = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Network/Server.cpp")
        for marker in (
            "Clamp(ctMinBytes, INDEX(0), INDEX(1000))",
            "Clamp(ctMaxBytes, INDEX(0), INDEX(1000))",
            "ClampDn(INDEX(srv_fServerStep), INDEX(1))",
            "ClampDn(net_iVIPReserve-GetVIPPlayersCount(), INDEX(0))",
            "ClampDn(net_iVIPReserve-GetVIPClientsCount(), INDEX(0))",
            "ClampDn(ctMaxAllowedPlayers-ctMaxAllowedVIPPlayers, INDEX(0))",
            "ClampDn(ctMaxAllowedClients-ctMaxAllowedVIPClients, INDEX(0))",
        ):
            self.assertIn(marker, server)

    def test_fixint_constructors_avoid_lp64_duplicate_overloads(self):
        header = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Math/FixInt.h")
        self.assertIn("#include <type_traits>", header)
        self.assertIn("std::is_same<T, signed int>::value && !std::is_same<T, SLONG>::value", header)
        self.assertIn("std::is_same<T, unsigned int>::value && !std::is_same<T, ULONG>::value", header)
        self.assertNotIn("FixInt<iInt, iFrac>(signed int si)", header)
        self.assertNotIn("FixInt<iInt, iFrac>(unsigned int ui)", header)

    def test_brush_shadow_and_input_clamps_use_native_bounds(self):
        shadows = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Brushes/BrushShadows.cpp")
        self.assertIn("ClampDn( pixSizeU>>iMipAdj, PIX(1))", shadows)
        self.assertIn("ClampDn( pixSizeV>>iMipAdj, PIX(1))", shadows)
        self.assertEqual(shadows.count("sm_pixPolygonSizeU+PIX(16)"), 3)
        self.assertEqual(shadows.count("sm_pixPolygonSizeV+PIX(16)"), 3)
        self.assertIn("Clamp( shd_iForceFlats, INDEX(0), INDEX(2))", shadows)
        for channel in ("slR", "slG", "slB"):
            self.assertIn(f"Clamp( {channel}, SLONG(0), SLONG(255))", shadows)
        input_source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Input.cpp")
        self.assertIn("Clamp( inp_i2ndMousePort, INDEX(0), INDEX(4))", input_source)

    def test_session_state_selects_numeric_client_init_overload(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Network/SessionState.cpp")
        self.assertIn("_cmiComm.Client_Init_t(ULONG(0));", source)
        self.assertNotIn("_cmiComm.Client_Init_t(0UL);", source)

    def test_render_models_glare_clamp_uses_ulong_bound(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Rendering/RenderModels.cpp")
        self.assertIn("ClampUp( NormFloatToByte(fGlare), ULONG(255))", source)
        self.assertNotIn("ClampUp( NormFloatToByte(fGlare), 255UL)", source)

    def test_graphics_library_hue_and_direct3d_clamps_use_fixed_width_bounds(self):
        gfx = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/GfxLibrary.cpp")
        self.assertIn("Clamp( SLONG((gfx_iHueShift+shd_iHueShift)*255/359), SLONG(0), SLONG(255))", gfx)
        self.assertIn("Clamp( SLONG((gfx_iHueShift+tex_iHueShift)*255/359), SLONG(0), SLONG(255))", gfx)
        d3d = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Graphics/Gfx_Direct3D.cpp")
        self.assertIn("Clamp( slSize, SLONG(64), SLONG(4096))", d3d)
        self.assertIn("ClampUp( ctVertices, INDEX(65535))", d3d)
        self.assertIn("ClampUp( ctIndices, INDEX(65535))", d3d)
        self.assertIn("Clamp( d3d_iVertexRangeTreshold, INDEX(0), INDEX(9999))", d3d)

    def test_android_thread_id_fallback_uses_kernel_tid_without_pthread_truncation(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/Engine/Base/Synchronization_win32_fallback.cpp")
        self.assertIn("#include <sys/syscall.h>", source)
        self.assertIn("#include <unistd.h>", source)
        self.assertIn("syscall(SYS_gettid)", source)
        self.assertNotIn("sizeof(pthread_t) == sizeof(DWORD)", source)
        self.assertNotIn("(DWORD) pthread_self()", source)

    def test_entities_mp_hud_clamps_use_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/EntitiesMP/Common/HUD.cpp")
        for marker in (
            "Clamp( hud_iSortPlayers, INDEX(-1), INDEX(6))",
            "Clamp( (INDEX)eKey, INDEX(0), INDEX(3))",
            "ClampDn( (INDEX)ceil( penPlayer->GetHealth()), INDEX(0))",
            "ClampDn( (INDEX)ceil( penPlayer->m_fArmor),    INDEX(0))",
        ):
            self.assertIn(marker, source)
        for legacy in ("-1L, 6L", "0L, 3L", "penPlayer->GetHealth()), 0L", "penPlayer->m_fArmor),    0L"):
            self.assertNotIn(legacy, source)

    def test_entities_mp_particle_clamps_and_pointer_seeds_are_lp64_safe(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/EntitiesMP/Common/Particles.cpp")
        self.assertIn("#include <cstdint>", source)
        self.assertEqual(source.count("ClampUp(FloatToInt(fT*8192.0f), SLONG(8191))"), 2)
        self.assertIn("ClampUp(FloatToInt(fT*2048.0f), SLONG(2047))", source)
        self.assertEqual(source.count("reinterpret_cast<std::uintptr_t>(pvPos1)"), 2)
        self.assertEqual(source.count("uPositionSeed % static_cast<std::uintptr_t>(CT_MAX_PARTICLES_TABLE)"), 2)
        self.assertNotIn("ClampUp(FloatToInt(fT*8192.0f),8191L)", source)
        self.assertNotIn("ClampUp(FloatToInt(fT*2048.0f),2047L)", source)
        self.assertNotIn("INDEX(pvPos1)", source)

    def test_player_render_callback_flags_preserve_pointer_width_on_lp64(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/EntitiesMP/Player.es")
        self.assertIn("#include <cstdint>", source)
        self.assertIn("const std::uintptr_t renderFlags = reinterpret_cast<std::uintptr_t>(pvUserData);", source)
        self.assertIn("renderFlags & static_cast<std::uintptr_t>(GRV_SHOWEXTRAS)", source)
        self.assertNotIn("ULONG(pvUserData)", source)

    def test_computer_game_mp_clamps_use_fixed_width_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/GameMP/Computer.cpp")
        for marker in (
            "ClampDn(INDEX(0), ctMessages-_ctMessagesOnScreen)",
            "Clamp(_iWantedFirstMessageOnScreen, INDEX(0), iMaxFirst)",
            "_iWantedFirstMessageOnScreen+_ctMessagesOnScreen-INDEX(1)",
            "Max(_pixSizeI, _pixSizeJ*PIX(2))",
            "Clamp(_vpixMouse(1), PIX(0), dpComp.GetWidth())",
            "Clamp(_vpixMouse(2), PIX(0), dpComp.GetHeight())",
        ):
            self.assertIn(marker, source)
        for legacy in ("ClampDn(0L, ctMessages-", "Clamp(_iWantedFirstMessageOnScreen, 0L", "_pixSizeJ*2L", "_vpixMouse(1), 0L", "_vpixMouse(2), 0L"):
            self.assertNotIn(legacy, source)

    def test_console_scroll_clamps_use_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/GameMP/Console.cpp")
        self.assertEqual(source.count("ClampDn( con_iFirstLine, INDEX(1))"), 2)
        self.assertNotIn("ClampDn( con_iFirstLine, 1L)", source)

    def test_build_uses_ndk_cmake_static_link_and_16k_alignment(self):
        script = self.read("scripts/build_serioussam_android_arm64.sh")
        self.assertIn("28.2.13676358", script)
        self.assertIn("ANDROID_ABI=arm64-v8a", script)
        self.assertIn("STATIC_LINKING=ON", script)
        self.assertIn("-z,max-page-size=16384", script)
        self.assertIn("verify_serioussam_runtime.py", script)

    def test_gro_importer_validates_zip_entries_and_rejects_traversal(self):
        plan = self.read("app/src/main/java/com/oagin/app/engine/serioussam/SeriousSamLaunchPlan.java")
        self.assertIn("new ZipFile(file)", plan)
        self.assertIn('"..".equals(part)', plan)
        self.assertIn("200_000", plan)
        self.assertIn("MAX_GRO_EXPANDED_BYTES", plan)
        self.assertIn("MAX_GRO_ENTRIES", plan)
        self.assertIn("normalizedNames", plan)
        self.assertIn("MAX_GRO_EXPANDED_BYTES - expandedBytes", plan)
        self.assertIn("Data/ resource tree", plan)

    def test_runtime_library_audit_checks_jni_and_native_dependencies(self):
        verifier = self.read("scripts/verify_serioussam_runtime.py")
        self.assertIn("JNI_OnLoad", verifier)
        self.assertIn("DT_NEEDED", verifier)
        self.assertIn("AArch64", verifier)
        self.assertIn("0x4000", verifier)
        self.assertIn("--attest", verifier)

    def test_runtime_matrix_and_all_engine_build_include_serioussam(self):
        matrix = self.read("scripts/verify_arm64_runtime_matrix.py")
        build = self.read("scripts/build_all_arm64_runtimes.sh")
        self.assertIn('"Serious Sam"', matrix)
        self.assertIn('"serioussam-runtime"', matrix)
        self.assertIn("[7/11] Serious Sam", build)
        self.assertIn("verify_serioussam_apk.py", build)

    def test_gro_asset_copy_uses_profile_private_home(self):
        installer = self.read("app/src/main/java/com/oagin/app/engine/serioussam/SeriousSamRuntimeInstaller.java")
        adapter = self.read("app/src/main/java/com/oagin/app/engine/serioussam/SeriousSamRuntimeAdapter.java")
        self.assertIn("copyAtomic(source, new File(plan.homeDirectory", installer)
        self.assertIn("Scripts/Menu", installer)
        self.assertIn("Scripts/NetSettings", installer)
        self.assertIn("EXTRA_HOME_DIRECTORY", adapter)

    def test_cmake_7z_extraction_uses_autodetection_not_gzip_flag(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/cmake/unpack.cmake")
        self.assertIn("-E tar xvf", source)
        self.assertNotIn("-E tar xzf", source)



    def test_game_mp_game_clamps_use_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/GameMP/Game.cpp")
        for marker in (
            "Clamp( dem_iProfileRate, INDEX(0), INDEX(60))",
            "Clamp( hud_iStats, INDEX(0), INDEX(2))",
            "Clamp(iCount, INDEX(1), INDEX(4))",
            "Clamp(gam_iObserverConfig, INDEX(0), INDEX(4))",
            "ClampDn(gam_iObserverOffset, INDEX(0))",
            "ClampDn(ctObservers, INDEX(1))",
        ):
            self.assertIn(marker, source)
        self.assertEqual(source.count("Clamp( dem_iProfileRate, INDEX(0), INDEX(60))"), 2)
        for legacy in (
            "Clamp( dem_iProfileRate, 0L, 60L)",
            "Clamp( hud_iStats, 0L, 2L)",
            "Clamp(iCount, 1L, 4L)",
            "Clamp(gam_iObserverConfig, 0L, 4L)",
            "ClampDn(gam_iObserverOffset, 0L)",
            "ClampDn(ctObservers, 1L)",
        ):
            self.assertNotIn(legacy, source)


    def test_game_mp_session_property_clamps_use_index_bounds(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/GameMP/SessionProperties.cpp")
        for marker in (
            "Clamp(INDEX(gam_iStartMode), INDEX(-1), INDEX(2))",
            "Clamp(INDEX(iDifficulty), INDEX(-1), INDEX(3))",
            "Clamp( gam_iBlood, INDEX(0), INDEX(3))",
        ):
            self.assertIn(marker, source)
        self.assertEqual(source.count("Clamp( gam_iBlood, INDEX(0), INDEX(3))"), 2)
        for legacy in (
            "Clamp(INDEX(gam_iStartMode), -1L, 2L)",
            "Clamp(INDEX(iDifficulty), -1L, 3L)",
            "Clamp( gam_iBlood, 0L, 3L)",
        ):
            self.assertNotIn(legacy, source)


    def test_serioussam_gui_component_clamps_use_index_bounds(self):
        button = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/SeriousSam/GUI/Components/MGButton.cpp")
        edit = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/SeriousSam/GUI/Components/MGEdit.cpp")
        server_list = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/SeriousSam/GUI/Components/MGServerList.cpp")
        trigger = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/SeriousSam/GUI/Components/MGTrigger.cpp")

        self.assertIn("ClampDn(box.Size()(1) / (pdp->dp_pixTextCharSpacing + pdp->dp_FontData->fd_pixCharWidth), INDEX(1))", button)
        self.assertIn("Clamp(mg_iCursorPos, INDEX(0), ctFullLen)", edit)
        for marker in (
            "Clamp(mg_iSelected, INDEX(0), ClampDn(ctSessions - INDEX(1), INDEX(0)))",
            "Clamp(mg_iFirstOnScreen, INDEX(0), ClampDn(ctSessions - mg_ctOnScreen, INDEX(0)))",
            "ClampUp(mg_iSelected, ClampDn(ctSessions - mg_ctOnScreen - INDEX(1), INDEX(0)))",
            "ClampDn(mg_iSelected - mg_ctOnScreen + INDEX(1), INDEX(0))",
            "Clamp(iWantedLine, INDEX(0), ClampDn(ctSessions - mg_ctOnScreen, INDEX(0)))",
            "Clamp(mg_iSelected, mg_iFirstOnScreen, mg_iFirstOnScreen + mg_ctOnScreen - INDEX(1))",
        ):
            self.assertIn(marker, server_list)
        self.assertIn("Clamp(mg_iSelected, INDEX(0), mg_ctTexts - INDEX(1))", trigger)

        self.assertNotIn("ClampDn(box.Size()(1) / (pdp->dp_pixTextCharSpacing + pdp->dp_FontData->fd_pixCharWidth), 1L)", button)
        self.assertNotIn("Clamp(mg_iCursorPos, 0L, ctFullLen)", edit)
        for legacy in (
            "Clamp(mg_iSelected, 0L, ClampDn(ctSessions - 1L, 0L))",
            "Clamp(mg_iFirstOnScreen, 0L, ClampDn(ctSessions - mg_ctOnScreen, 0L))",
            "ClampUp(mg_iSelected, ClampDn(ctSessions - mg_ctOnScreen - 1L, 0L))",
            "ClampDn(mg_iSelected - mg_ctOnScreen + 1L, 0L)",
            "Clamp(iWantedLine, 0L, ClampDn(ctSessions - mg_ctOnScreen, 0L))",
            "Clamp(mg_iSelected, mg_iFirstOnScreen, mg_iFirstOnScreen + mg_ctOnScreen - 1L)",
        ):
            self.assertNotIn(legacy, server_list)
        self.assertNotIn("Clamp(mg_iSelected, 0L, mg_ctTexts - 1L)", trigger)


    def test_high_score_difficulty_sentinel_switches_on_integer(self):
        source = self.read("serioussam-runtime/src/main/jni/SeriousSam/Serious-Engine/Sources/SeriousSam/GUI/Components/MGHighScore.cpp")
        self.assertIn("switch ((INDEX)_pGame->gm_ahseHighScores[i].hse_gdDifficulty)", source)
        self.assertIn("case -100:", source)
        self.assertNotIn("case (CSessionProperties::GameDifficulty) - 100:", source)

if __name__ == "__main__":
    unittest.main()
