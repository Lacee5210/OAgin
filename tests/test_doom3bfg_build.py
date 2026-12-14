from __future__ import annotations

import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Doom3BfgBuildRetryTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_build_uses_home_cache_and_preserves_matching_native_build_tree(self):
        script = self.read("scripts/build_doom3bfg_android_arm64.sh")
        self.assertIn('${HOME}/.cache/oagin/doom3bfg', script)
        self.assertIn("Reusing persistent DOOM 3 BFG CMake/Ninja cache", script)
        self.assertIn('if [[ ! -f "$CONFIG_STAMP" || "$(cat "$CONFIG_STAMP")" != "$EXPECTED_CONFIG" ]]', script)
        self.assertNotIn('rm -rf "$BUILD_DIR" "$NATIVE_DIR"', script)
        self.assertIn('printf \'%s\' "$EXPECTED_CONFIG" > "$CONFIG_STAMP"', script)

    def test_build_does_not_find_ndk_readelf_only_by_regular_file_type(self):
        script = self.read("scripts/build_doom3bfg_android_arm64.sh")
        self.assertIn('for candidate in "$NDK"/toolchains/llvm/prebuilt/*/bin/llvm-readelf', script)
        self.assertNotIn('find "$NDK/toolchains/llvm/prebuilt" -type f -name llvm-readelf', script)
        self.assertIn('[[ -n "$READELF" && -x "$READELF" ]]', script)

    def test_ndk_readelf_helper_finds_regular_binary(self):
        with tempfile.TemporaryDirectory(prefix="oagin-bfg-ndk-") as temp:
            ndk = pathlib.Path(temp)
            tool = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
            tool.parent.mkdir(parents=True)
            tool.write_text("#!/usr/bin/env bash\necho synthetic-readelf\n", encoding="utf-8")
            tool.chmod(0o755)
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/find_ndk_llvm_readelf.sh"), str(ndk)],
                text=True, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), str(tool))

    def test_ndk_readelf_helper_accepts_symlinked_llvm_tool(self):
        with tempfile.TemporaryDirectory(prefix="oagin-bfg-ndk-link-") as temp:
            ndk = pathlib.Path(temp)
            bin_dir = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin"
            bin_dir.mkdir(parents=True)
            real_tool = bin_dir / "llvm-readelf.real"
            real_tool.write_text("#!/usr/bin/env bash\necho synthetic-readelf\n", encoding="utf-8")
            real_tool.chmod(0o755)
            tool_link = bin_dir / "llvm-readelf"
            tool_link.symlink_to(real_tool.name)
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/find_ndk_llvm_readelf.sh"), str(ndk)],
                text=True, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), str(tool_link))
            self.assertTrue(os.access(tool_link, os.X_OK))


if __name__ == "__main__":
    unittest.main()
