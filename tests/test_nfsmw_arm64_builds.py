import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

class NfsmwBuildContractTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_build_ids_are_independent_and_not_all_pending(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        dispatcher = self.read("scripts/build_one_android_arm64.sh")
        self.assertIn("- nfsmw-xbox", workflow)
        self.assertIn("- nfsmw-pc", workflow)
        self.assertIn('elif choice in ("nfsmw-xbox", "nfsmw-pc")', workflow)
        self.assertIn('nfsmw-xbox)', dispatcher)
        self.assertIn('nfsmw-pc)', dispatcher)
        engines_start = workflow.index("engines = [")
        engines_end = workflow.index("]", engines_start)
        normal_matrix = workflow[engines_start:engines_end]
        self.assertNotIn('"id":"nfsmw-xbox"', normal_matrix)
        self.assertNotIn('"id":"nfsmw-pc"', normal_matrix)

    def test_private_game_data_never_enters_public_release_jobs(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("matrix.id != 'nfsmw-xbox' && matrix.id != 'nfsmw-pc'", workflow)
        self.assertIn("no public Release upload", workflow)
        self.assertIn('release_selected = [item for item in selected if item["id"] not in ("nfsmw-xbox", "nfsmw-pc")]', workflow)
        self.assertIn("needs.select-engines.outputs.release_matrix", workflow)
        self.assertIn("if: matrix.id != 'nfsmw-xbox' && matrix.id != 'nfsmw-pc'", workflow)
        self.assertIn("oagin-private-game-data", self.read("scripts/build_nfsmw_xbox_android_arm64.sh"))
        self.assertIn("oagin-private-game-data", self.read("scripts/build_nfsmw_pc_android_arm64.sh"))

    def test_build_scripts_pin_expected_game_images_and_toolchains(self):
        xbox = self.read("scripts/build_nfsmw_xbox_android_arm64.sh")
        pc = self.read("scripts/build_nfsmw_pc_android_arm64.sh")
        self.assertIn("f636a16af04171089f879a4bed646e185c734233", xbox)
        self.assertIn("28.2.13676358", xbox)
        self.assertIn("80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c", pc)
        self.assertIn("28.2.13676358", pc)
        self.assertNotIn("server.dll", pc)
        self.assertIn("d3d9.dll", pc)
        self.assertIn("D3D9_INPUT", pc)
        self.assertIn("d3d9DllSha256", pc)
        self.assertIn("dinput8.dll", pc)
        self.assertIn("DINPUT8_INPUT", pc)
        self.assertIn("dinput8DllSha256", pc)
        self.assertIn('"d3d9Sha256": sys.argv[3]', pc)
        self.assertIn('"dinput8Sha256": sys.argv[4]', pc)
        self.assertIn('d3d9.dll.sha256=$ACTUAL_D3D9_SHA', pc)
        self.assertIn('d3d9.dll.gitblob=$D3D9_GIT_BLOB', pc)
        self.assertIn('dinput8.dll.sha256=$ACTUAL_DINPUT8_SHA', pc)
        self.assertIn('dinput8.dll.gitblob=$DINPUT8_GIT_BLOB', pc)
        self.assertIn("d3dx9_26.dll", pc)
        self.assertIn("d3dx9_26DllSha256", pc)
        self.assertIn("abk_module.py", pc)
        self.assertNotIn("prepare_server.py", pc)
        self.assertIn("embed_nfsmw_pc_images.py", pc)
        self.assertIn("prepare_nfsmw_self_contained_runtime.py", pc)
        self.assertIn("PASS: d3dx9_26.dll is a valid x86 PE32 developer reference.", pc)
        self.assertIn("--reuse-generated", xbox)

    def test_each_builder_uses_the_shared_ndk_host_resolver(self):
        for relative in (
            "scripts/build_nfsmw_xbox_android_arm64.sh",
            "scripts/build_nfsmw_pc_android_arm64.sh",
        ):
            source = self.read(relative)
            self.assertIn('source "$ROOT/scripts/android_ndk_host.sh"', source)
            self.assertIn('oagin_ndk_init "$NDK"', source)
            self.assertIn('OAGIN_NDK_READELF', source)
            self.assertNotIn("prebuilt/linux-x86_64", source)
        pc = self.read("scripts/build_nfsmw_pc_android_arm64.sh")
        self.assertIn("OAGIN_NDK_CXX_RUNTIME", pc)

    def test_verifier_accepts_only_16k_aarch64_shared_objects(self):
        sys.path.insert(0, str(SCRIPTS))
        import verify_nfsmw_arm64_bundle as verifier
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            library = folder / "libmain.so"
            library.write_bytes(b"not-a-real-elf-but-readelf-is-mocked")
            fake = folder / "llvm-readelf"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys\n"
                "arg = sys.argv[1]\n"
                "if arg == '-h':\n"
                " print('Class: ELF64\\\\nData: 2\\'s complement, little endian\\\\nType: DYN (Shared object file)\\\\nMachine: AArch64')\n"
                "elif arg == '-lW':\n"
                " print('LOAD 0x0 0x0 0x0 0x1000 0x1000 R E 0x' + ('1000' if os.getenv('BADALIGN') else '4000'))\n"
                "elif arg == '-d':\n"
                " print('(SONAME) Library soname: [libmain.so]')\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            good = verifier.inspect(library, str(fake))
            self.assertEqual(good["ptLoadAlignments"], ["0x4000"])
            with patch.dict(os.environ, {"BADALIGN": "1"}):
                with self.assertRaises(ValueError):
                    verifier.inspect(library, str(fake))

    def test_verifier_required_inventory_separates_the_two_ports(self):
        sys.path.insert(0, str(SCRIPTS))
        import verify_nfsmw_arm64_bundle as verifier
        self.assertIn("libSDL3.so", verifier.REQUIRED["xbox"])
        self.assertIn("libnfsmw_android.so", verifier.REQUIRED["pc"])
        self.assertNotIn("libmain.so", verifier.REQUIRED["pc"])
        self.assertIn('"privateInputDigestsAndPins": inputs', self.read("scripts/verify_nfsmw_arm64_bundle.py"))

    def test_dispatcher_invokes_exactly_one_nfsmw_builder(self):
        dispatcher = self.read("scripts/build_one_android_arm64.sh")
        self.assertIn('nfsmw-xbox)\n    bash "$ROOT/scripts/build_nfsmw_xbox_android_arm64.sh"', dispatcher)
        self.assertIn('nfsmw-pc)\n    bash "$ROOT/scripts/build_nfsmw_pc_android_arm64.sh"', dispatcher)


    def test_pc_private_upload_restore_and_ghidra_run_only_for_pc_build(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        checkout = workflow.split(
            "name: Checkout complete source without implicit LFS smudging", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("fetch-depth: ${{ (matrix.id == 'nfsmw-pc' || matrix.id == 'nfsmw-xbox') && 1 || 0 }}", checkout)
        self.assertIn("git lfs checkout third_party/sources", workflow)
        source_lfs = workflow.split(
            "name: Materialize regression-required source archives for private NFSMW build", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("if: matrix.id == 'nfsmw-xbox' || matrix.id == 'nfsmw-pc'", source_lfs)
        self.assertIn('git lfs fetch --include="third_party/sources/*" origin "$fetch_ref"', source_lfs)
        self.assertIn("git lfs checkout third_party/sources", source_lfs)
        self.assertLess(
            workflow.index("Materialize regression-required source archives for private NFSMW build"),
            workflow.index("Run project regression suite before native compilation"),
        )
        restore = self.read("scripts/restore_nfsmw_pc_private_inputs.py")
        ghidra = self.read("scripts/analyze_nfsmw_pc_with_ghidra.sh")
        exporter = self.read("scripts/ghidra/ExportNfsmwProgramSummary.py")
        embed = self.read("scripts/embed_nfsmw_pc_images.py")
        patcher = self.read("scripts/prepare_nfsmw_self_contained_runtime.py")
        restore_step = workflow.split(
            "name: Restore private NFSMW PC build inputs and analyse with Ghidra", 1
        )[1].split("\n      - name:", 1)[0]
        private_build_step = workflow.split(
            "name: Build private NFSMW PC ARM64 engine", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("if: matrix.id == 'nfsmw-pc'", restore_step)
        self.assertIn("REVERSE_ENGINEERING_READ_TOKEN", restore_step)
        self.assertIn("OAGIN_RELEASE_TOKEN", restore_step)
        self.assertIn("python3 scripts/restore_nfsmw_pc_private_inputs.py", restore_step)
        self.assertIn("bash scripts/analyze_nfsmw_pc_with_ghidra.sh", restore_step)
        self.assertIn("nfsmw-pc-reverse-repo", private_build_step)
        self.assertIn("OAGIN_NFSMW_PC_SPEED_EXE", private_build_step)
        self.assertIn("OAGIN_NFSMW_PC_D3D9_DLL", private_build_step)
        self.assertIn("OAGIN_NFSMW_PC_DINPUT8_DLL", private_build_step)
        self.assertIn("OAGIN_NFSMW_PC_D3DX_DLL", private_build_step)
        self.assertLess(
            workflow.index("Restore private NFSMW PC build inputs and analyse with Ghidra"),
            workflow.index("Build private NFSMW PC ARM64 engine"),
        )
        self.assertIn('MANIFEST_PATH = "RE_UPLOAD_MANIFEST.txt"', restore)
        self.assertIn("EXPECTED_NFSMW_FILES", restore)
        self.assertIn("EXPECTED_TOTAL_PARTS = 47", restore)
        self.assertIn("EXPECTED_DIRECT_TREE_FILE_COUNT = 3_433", restore)
        self.assertIn("EXPECTED_DIRECT_TREE_BYTES = 1_449_111_529", restore)
        self.assertIn("restore_tracked_game_tree", restore)
        self.assertIn("trackedGameTreeInventorySha256", restore)
        self.assertIn("serverDllRestored", restore)
        self.assertIn("sourceManifestGitBlobSha", restore)
        self.assertIn("SPEED_GIT_BLOB", restore)
        self.assertIn("soundBankCount", restore)
        self.assertIn("list_sound_bank_blobs", restore)
        self.assertIn("missingBuildInputs", restore)
        self.assertIn("80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c", restore)
        self.assertIn("d3dx9_26.dll", restore)
        self.assertIn("D3D9_PATH", restore)
        self.assertIn("D3D9_GIT_BLOB", restore)
        self.assertIn("d3d9DllSha256", restore)
        self.assertIn("DINPUT8_PATH", restore)
        self.assertIn("DINPUT8_GIT_BLOB", restore)
        self.assertIn("dinput8DllSha256", restore)
        self.assertIn("SOUND/", restore)
        self.assertIn("commercialGameDataBundledInBuild", restore)
        self.assertNotIn("upload-artifact", restore)
        self.assertIn('if: success() && matrix.id != \'nfsmw-xbox\' && matrix.id != \'nfsmw-pc\'', workflow)
        self.assertIn("analyzeHeadless", ghidra)
        self.assertIn("-analysisTimeoutPerFile 1800", ghidra)
        self.assertIn('CACHE_ROOT="$RUNNER_ROOT/oagin-private-engine-cache"', ghidra)
        self.assertIn('GHIDRA_ROOT="$CACHE_ROOT/nfsmw-pc/ghidra"', ghidra)
        self.assertIn("getFunctions(True)", exporter)
        self.assertIn("getCallingConventionName()", exporter)
        self.assertIn("Speed.exe + d3d9.dll + dinput8.dll Ghidra baseline", ghidra)
        self.assertIn("OAGIN_NFSMW_PC_D3D9_DLL", ghidra)
        self.assertIn("OAGIN_NFSMW_PC_DINPUT8_DLL", ghidra)
        self.assertIn("analyze_one d3d9", ghidra)
        self.assertIn("analyze_one dinput8", ghidra)
        self.assertIn("d3d9DllSha256", ghidra)
        self.assertIn("dinput8DllSha256", ghidra)
        self.assertIn("missing-d3dx9_26.dll", ghidra)
        self.assertIn("D3DX-specific analysis remains blocked", ghidra)
        self.assertNotIn("SERVER_DLL", ghidra)
        self.assertIn('"serverDllRequiredForSinglePlayer": False', restore)
        self.assertNotIn("server.dll", restore.split('print("server.dll:', 1)[0])
        self.assertNotIn("server.dll", workflow)
        self.assertIn("nfsmwEmbeddedSpeedPe()", patcher)
        self.assertIn("nfsmwEmbeddedD3dxPe()", patcher)
        self.assertIn("NFSMW LAN hosting disabled", patcher)
        self.assertIn("gameRoot_", patcher)
        self.assertIn("SPEED_EXE_SHA256", embed)
        self.assertIn("zlib.compress", embed)
        archive_verifier = self.read("scripts/verify_nfsmw_private_arm64_archive.py")
        verify_step = workflow.split(
            "name: Verify private NFSMW PC bundle and checksum (no upload)", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("sha256sum --check", verify_step)
        self.assertIn("verify_nfsmw_private_arm64_archive.py", verify_step)
        self.assertIn("no upload was performed", verify_step)
        self.assertIn("ghidra.analysis.summary.sha256", archive_verifier)
        self.assertIn("EXPECTED_FILES", archive_verifier)
        self.assertIn("publicRedistributionAllowed", archive_verifier)

    def test_pc_arm64_manifest_is_bound_to_ghidra_analysis_and_stays_private(self):
        pc = self.read("scripts/build_nfsmw_pc_android_arm64.sh")
        verifier = self.read("scripts/verify_nfsmw_arm64_bundle.py")
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        self.assertIn("OAGIN_NFSMW_GHIDRA_REPORT_SHA256", pc)
        self.assertIn("ghidraAnalysisSummarySha256", pc)
        self.assertIn("ghidra.analysis.summary.sha256=", pc)
        self.assertIn("PRIVATE_ARCHIVE=", pc)
        self.assertIn("PRIVATE_BUNDLE_SHA256=", pc)
        self.assertNotIn("PC_SERVER_DLL_SHA256", pc)
        self.assertNotIn("SERVER_DLL", pc)
        self.assertNotIn("server.dll", pc)
        self.assertIn(".oagin-private-inputs.json", pc)
        self.assertIn("Private NFSMW input provenance mismatch", pc)
        self.assertIn("OAGIN_NFSMW_PC_SPEED_EXE", workflow)
        self.assertIn("OAGIN_NFSMW_PC_D3D9_DLL", workflow)
        self.assertIn("OAGIN_NFSMW_PC_DINPUT8_DLL", workflow)
        self.assertIn("OAGIN_NFSMW_PC_D3DX_DLL", workflow)
        self.assertIn('python3 "$ROOT/scripts/verify_nfsmw_private_arm64_archive.py" --archive "$PRIVATE_ARCHIVE"', pc)
        self.assertIn('"$PRIVATE_LOG" 2>&1', workflow)
        self.assertIn('"publicRedistributionAllowed": False', verifier)
        self.assertIn('"androidDeviceSmokeTested": False', verifier)
        private_step = workflow.split(
            "name: Report private NFS native build outputs (no public Release upload)", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertIn("intentionally not uploaded to public Releases", private_step)
        self.assertIn("matrix.id != 'nfsmw-xbox' && matrix.id != 'nfsmw-pc'", workflow)

if __name__ == "__main__":
    unittest.main()
