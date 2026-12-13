from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WindowsArm64BuildSystemTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_ndk_host_resolver_covers_windows_linux_and_macos(self):
        source = self.read("scripts/android_ndk_host.sh")
        self.assertIn('windows-x86_64', source)
        self.assertIn('linux-x86_64', source)
        self.assertIn('darwin-x86_64', source)
        self.assertIn('llvm-readelf$OAGIN_NDK_EXE_SUFFIX', source)
        self.assertIn('clang$OAGIN_NDK_EXE_SUFFIX', source)
        self.assertIn('PATH="$OAGIN_NDK_BIN:$PATH"', source)

    def test_android_build_scripts_do_not_hardcode_linux_prebuilt_paths(self):
        scan_roots = [ROOT / "scripts", ROOT / "tools"]
        offenders = []
        for folder in scan_roots:
            for path in folder.rglob("*.sh"):
                text = path.read_text(encoding="utf-8", errors="replace")
                if "prebuilt/linux-x86_64" in text:
                    offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])

    def test_aggregate_uses_yamagi_script_at_actual_location(self):
        source = self.read("scripts/build_all_arm64_runtimes.sh")
        self.assertIn("bash tools/build_yamagi_android_arm64.sh", source)
        self.assertNotIn("scripts/build_yamagi_android_arm64.sh", source)

    def test_aggregate_supports_native_only_mode(self):
        source = self.read("scripts/build_all_arm64_runtimes.sh")
        self.assertIn('OAGIN_NATIVE_ONLY', source)
        self.assertIn('verify_arm64_runtime_matrix.py --require-all', source)
        self.assertLess(source.index('OAGIN_NATIVE_ONLY'), source.index('Assemble and verify combined ARM64 APK'))

    def test_windows_bootstrap_uses_verified_windows_commandline_tools(self):
        source = self.read("scripts/windows/Bootstrap-OAginWindowsArm64.ps1")
        self.assertIn('commandlinetools-win-15859902_latest.zip', source)
        self.assertIn('90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a', source)
        self.assertIn('android-ndk-r27c-windows.zip', source)
        self.assertIn('android-ndk-r28c-windows.zip', source)
        self.assertIn('android-ndk-r29-windows.zip', source)
        self.assertIn('sdkmanager.bat', source)
        self.assertIn('Get-CimInstance -ClassName Win32_OperatingSystem', source)
        self.assertIn('BuildNumber', source)
        runner = self.read('scripts/windows/Invoke-OAginArm64Build.ps1')
        self.assertIn('Get-CimInstance -ClassName Win32_OperatingSystem', runner)

    def test_windows_bootstrap_pins_official_windows_ndk_archives_and_hashes(self):
        source = self.read("scripts/windows/Bootstrap-OAginWindowsArm64.ps1")
        for value in (
            "android-ndk-r27c-windows.zip", "ac5f7762764b1f15341094e148ad4f847d050c38",
            "android-ndk-r28c-windows.zip", "086bba43ff2f5eb0e387b15c8278bb4e0d89ba1d",
            "android-ndk-r29-windows.zip", "ab3bb30fbb9e6903666d60c55d11e78b04e07472",
        ):
            self.assertIn(value, source)
        self.assertIn("Get-FileHash -Path $archivePath -Algorithm SHA1", source)
        self.assertIn("source.properties", source)
        self.assertNotIn("'ndk;27.2.12479018'", source)

    def test_windows_runner_uses_msys2_and_windows_ndk_without_wsl(self):
        source = self.read("scripts/windows/Invoke-OAginArm64Build.ps1")
        self.assertIn('usr\\bin\\bash.exe', source)
        self.assertIn("'UCRT64'", source)
        self.assertIn('ANDROID_NDK_OPENJK', source)
        self.assertNotIn('wsl.exe', source.lower())

    def test_windows_runner_normalizes_native_paths_and_checks_jdk_21(self):
        source = self.read("scripts/windows/Invoke-OAginArm64Build.ps1")
        self.assertIn('Convert-ToWindowsForwardPath $SdkRoot', source)
        self.assertIn('Convert-ToMsysPath $ProjectRoot', source)
        self.assertIn('function Resolve-Jdk21', source)
        self.assertIn('Test-Path $javac', source)
        self.assertIn("$env:JOBS = [string]$Jobs", source)

    def test_apk_verifiers_search_windows_zipalign_executable(self):
        for relative in ("scripts/verify_openjk_apk.sh", "scripts/verify_fteqw_apk.sh", "scripts/verify_apk_16k.sh"):
            source = self.read(relative)
            self.assertIn('zipalign.exe', source, relative)

    def test_engine_matrix_distinguishes_catalogue_entries_from_builds(self):
        matrix = self.read("docs/WINDOWS11_ARM64_ENGINE_MATRIX.md")
        self.assertIn('| Zandronum | none | Catalogue-only', matrix)
        self.assertIn('| DarkPlaces | none | Catalogue-only', matrix)
        self.assertIn('| id Tech 4 / openQ4 | `scripts/build_openq4_android_arm64.sh` | Isolated Android ARM64/GLES3 build; NDK r30', matrix)
        aggregate = self.read("scripts/build_all_arm64_runtimes.sh")
        for engine_script in (
            "build_fteqw_native.sh", "build_gzdoom_native.sh", "build_xash3d_upstream_android.sh",
            "build_openjk_android.sh", "build_chocolate_doom_android_arm64.sh",
            "build_uhexen2_android_arm64.sh", "build_serioussam_android_arm64.sh",
            "build_quakespasm_android_arm64.sh", "build_ioquake3_android_arm64.sh",
            "build_dhewm3_android_arm64.sh", "tools/build_yamagi_android_arm64.sh", "build_openq4_android_arm64.sh", "build_openq4_android_arm64.sh",
        ):
            self.assertIn(engine_script, aggregate)


if __name__ == "__main__":
    unittest.main()
