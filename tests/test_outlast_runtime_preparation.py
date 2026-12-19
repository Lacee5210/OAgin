from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OutlastRuntimePreparationTests(unittest.TestCase):
    def read(self, path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8")

    def test_outlast_runtime_is_a_dedicated_arm64_module_but_not_built(self):
        settings = self.read("settings.gradle")
        app = self.read("app/build.gradle")
        module = self.read("outlast-runtime/build.gradle")
        manifest = json.loads(self.read("outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json"))
        self.assertIn("':outlast-runtime'", settings)
        self.assertIn("implementation project(':outlast-runtime')", app)
        self.assertNotIn("ndkVersion", module)
        self.assertIn("minSdk 29", module)
        self.assertIn("abiFilters 'arm64-v8a'", module)
        self.assertEqual(manifest["runtimeState"], "source-prepared")
        self.assertEqual(manifest["architecture"]["host"], "arm64-v8a")
        self.assertEqual(manifest["android"]["ndkVersionRequired"], "27.3.13750724")
        self.assertFalse(manifest["sourceTreeImported"])
        self.assertFalse(manifest["nativeBuildCompleted"])
        self.assertFalse(manifest["androidHostIntegrated"])
        self.assertFalse(manifest["androidDeviceSmokeTested"])
        self.assertEqual(manifest["nativeLibrariesExpected"], ["libmain.so", "libSDL2.so"])
        self.assertEqual(manifest["nativeLibrariesPackaged"], [])
        self.assertEqual(manifest["nativeLibrarySha256"], {})

    def test_registry_keeps_outlast_and_whistleblower_fail_closed(self):
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        self.assertIn('new EngineDescriptor("outlast"', registry)
        self.assertIn('new String[]{"outlast", "outlast-whistleblower"}', registry)
        self.assertIn("license metadata reconciliation", registry)
        self.assertNotIn("new OutlastRuntimeAdapter()", registry)

    def test_catalogue_distinguishes_base_game_from_whistleblower_dlc(self):
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        self.assertIn('game("outlast", "Outlast"', catalog)
        self.assertIn('game("outlast-whistleblower", "Outlast: Whistleblower"', catalog)
        self.assertIn('arr("Binaries/Linux/OLGame.x86_64")', catalog)
        self.assertIn('arr("OLGame/CookedLinuxDLC/GlobalPersistentCookerData.upk")', catalog)
        self.assertIn("Requires the Outlast base game", catalog)
        self.assertIn("complete Whistleblower CookedLinuxDLC tree", catalog)

    def test_source_lock_pins_upstream_commit_license_gate_and_missing_sdl_dependency(self):
        lock = json.loads(self.read("outlast-runtime/src/main/assets/outlast/source-lock.json"))
        self.assertEqual(lock["commit"], "92f2795cac9b265b83dd58441b2623380ec7436d")
        self.assertTrue(lock["upstreamLicense"]["reviewRequired"])
        self.assertEqual(lock["upstreamLicense"]["githubApiSpdx"], "NOASSERTION")
        self.assertFalse(lock["missingBuildInput"]["presentAtPinnedCommit"])
        self.assertEqual(lock["missingBuildInput"]["sha256"],
                         "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165")
        self.assertEqual(lock["missingBuildInput"]["license"]["license"], "zlib")
        self.assertEqual(lock["buildContract"]["rustTarget"], "aarch64-linux-android")

    def test_whistleblower_is_same_runtime_with_additive_data_and_not_claimed_playable(self):
        manifest = json.loads(self.read("outlast-runtime/src/main/assets/outlast/oagin-outlast-runtime.json"))
        base = manifest["gameDataProfiles"]["outlast"]
        dlc = manifest["gameDataProfiles"]["outlast-whistleblower"]
        self.assertIn("Binaries/Linux/OLGame.x86_64", base["requiredMarkers"])
        self.assertEqual(dlc["baseProfileRequired"], "outlast")
        self.assertEqual(dlc["dlcDepot"], 238325)
        self.assertEqual(dlc["dlcPath"], "OLGame/CookedLinuxDLC/")
        self.assertFalse(dlc["launchActivationVerified"])
        self.assertFalse(manifest["networkingSupported"])
        self.assertTrue(manifest["upstreamLibcBridgeSocketPassthrough"])
        self.assertFalse(manifest["oaginNetworkPolicyCompiledOut"])
        self.assertTrue(manifest["nativeHeapPointerTaggingSecurityReviewRequired"])
        self.assertTrue(manifest["upstreamNativeHeapPointerTaggingDisabled"])
        self.assertFalse(manifest["multiplayerSupported"])
        self.assertFalse(manifest["commercialGameDataBundled"])

    def test_outlast_does_not_change_the_active_isolated_engine_selection(self):
        matrix = self.read(".oagin-build-engine-matrix")
        self.assertIn("engine=gzdoom", matrix)
        self.assertNotIn("engine=outlast", matrix)
        self.assertIn("revision=25", matrix)

    def test_documentation_keeps_source_prepared_distinct_from_playable(self):
        doc = self.read("docs/OUTLAST_ANDROID_RUNTIME.md")
        self.assertIn("source-prepared / catalogue-only", doc)
        self.assertIn("not a source port of the proprietary Unreal Engine 3 engine", doc)
        self.assertIn("Whistleblower", doc)
        self.assertIn("Keep device smoke flags false", doc)
