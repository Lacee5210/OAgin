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
        self.assertIn('release_selected = [] if package_only == "true" else [item for item in selected if item["id"] not in ("nfsmw-xbox", "nfsmw-pc")]', workflow)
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
        self.assertIn("server.dll", pc)
        self.assertIn("d3dx9_26.dll", pc)
        self.assertIn("abk_module.py", pc)
        self.assertIn("prepare_server.py", pc)
        self.assertIn("PASS: server.dll and d3dx9_26.dll are valid x86 PE32 modules.", pc)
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


    def test_package_only_release_matrix_is_empty_without_exposing_private_nfsmw_jobs(self):
        workflow = self.read(".github/workflows/android-arm64-per-engine.yml")
        selector = workflow.split("          package_only = \"false\"", 1)[1].split(
            "          print(\"matrix=\"", 1
        )[0]
        self.assertIn('selected = [{"id": "package-only"}]', selector)
        self.assertIn('package_only = "true"', selector)
        self.assertIn(
            'release_selected = [] if package_only == "true" else [item for item in selected if item["id"] not in ("nfsmw-xbox", "nfsmw-pc")]',
            workflow,
        )
        self.assertIn("needs.select-engines.outputs.release_matrix", workflow)
        self.assertIn("if: matrix.id != 'nfsmw-xbox' && matrix.id != 'nfsmw-pc'", workflow)

if __name__ == "__main__":
    unittest.main()
