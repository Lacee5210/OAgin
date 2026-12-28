from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from scripts.verify_quake4_source_provenance import (
    EXPECTED_PATCHED_PATHS,
    source_inventory,
    verify,
)


class Quake4SourceProvenanceTests(unittest.TestCase):
    def git(self, root: Path, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def fixture(self, parent: Path) -> tuple[Path, Path, Path, str]:
        clean = parent / "clean-openq4"
        build = parent / "android-openq4"
        clean.mkdir()
        self.git(clean, "init", "-q")
        self.git(clean, "config", "user.name", "OAgin Test")
        self.git(clean, "config", "user.email", "oagin-test@example.invalid")
        (clean / ".gitignore").write_text("/builddir*/\n", encoding="utf-8")

        files = {
            "src/game/LICENSE": "game license\n",
            "src/game/Game.cpp": "int game_source = 1;\n",
            "src/mpgame/LICENSE": "multiplayer license\n",
            "src/mpgame/MpGame.cpp": "int mp_source = 1;\n",
            "LICENSES/QUAKE-4-SDK-EULA.rtf": "{\\rtf1 test}\n",
            "LICENSING.md": "license metadata\n",
            "src/sys/sdl3/sdl3_backend.cpp": "void backend() {}\n",
            "src/ui/RetainedUI.cpp": "bool RetainedUI_ProcessEvent(const sysEvent_s* event) { return event != nullptr; }\n",
            "src/framework/EventLoop.cpp": "void idEventLoop_ProcessEvent() {}\n",
            "src/framework/Session_menu.cpp": "void idSessionLocal_MenuEvent() {}\n",
            "src/framework/Session.h": "class idSession {};\n",
            "src/framework/Session_local.h": "class idSessionLocal {};\n",
            "tools/tests/sdl3_strict_window.py": "STRICT = False\n",
            "tools/tests/sdl3_multidisplay_windowing.py": "MULTI = False\n",
        }
        # The provenance fixture mirrors the repository's complete reviewed
        # Android patch inventory. The real patch targets are present in the
        # build worktree; lightweight placeholders are sufficient here because
        # this test is concerned with path authorization and game-source parity.
        for relative in EXPECTED_PATCHED_PATHS:
            files.setdefault(relative, "// reviewed Android patch fixture\\n")

        for relative, value in files.items():
            path = clean / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding="utf-8")
        self.git(clean, "add", ".")
        self.git(clean, "commit", "-qm", "fixture")
        commit = self.git(clean, "rev-parse", "HEAD").strip()
        self.git(clean, "worktree", "add", "--detach", str(build), commit)

        for relative in EXPECTED_PATCHED_PATHS:
            path = build / relative
            path.write_text(path.read_text(encoding="utf-8") + "// Android patch\n", encoding="utf-8")

        build_dir = build / "builddir/android-arm64-test"
        build_dir.mkdir(parents=True)
        snapshot = source_inventory(build)
        snapshot.update({
            "format": 1,
            "sourceRoot": build.resolve().as_posix(),
            "projectGitCommit": commit,
            "gameLibsGitCommit": commit,
            "projectGitDirty": True,
            "gameLibsGitDirty": True,
        })
        (build_dir / "openq4_game_sources.json").write_text(
            json.dumps(snapshot, indent=2) + "\n",
            encoding="utf-8",
        )
        return clean, build, build_dir, commit

    def test_accepts_clean_pinned_cache_and_exact_android_patch_worktree(self):
        with tempfile.TemporaryDirectory() as temporary:
            clean, build, build_dir, commit = self.fixture(Path(temporary))
            verify(Namespace(
                clean_source=clean,
                patched_source=build,
                build_dir=build_dir,
                expected_project_commit=commit,
            ))

    def test_rejects_an_unreviewed_worktree_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            clean, build, build_dir, commit = self.fixture(Path(temporary))
            (build / "src/sys/extra.cpp").write_text("unexpected\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "changes do not match"):
                verify(Namespace(
                    clean_source=clean,
                    patched_source=build,
                    build_dir=build_dir,
                    expected_project_commit=commit,
                ))

    def test_rejects_changes_to_pristine_provenance_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            clean, build, build_dir, commit = self.fixture(Path(temporary))
            (clean / "unexpected.txt").write_text("dirty\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "pristine openQ4 cache is not clean"):
                verify(Namespace(
                    clean_source=clean,
                    patched_source=build,
                    build_dir=build_dir,
                    expected_project_commit=commit,
                ))

    def test_rejects_unreviewed_game_source_drift_in_build_worktree(self):
        with tempfile.TemporaryDirectory() as temporary:
            clean, build, build_dir, commit = self.fixture(Path(temporary))
            game = build / "src/game/Game.cpp"
            game.write_text("int game_source = 2;\n", encoding="utf-8")
            status = self.git(build, "status", "--porcelain=v1", "--untracked-files=all")
            # This is an additional unreviewed path and must fail before inventory comparison.
            self.assertIn("Game.cpp", status)
            with self.assertRaisesRegex(ValueError, "changes do not match"):
                verify(Namespace(
                    clean_source=clean,
                    patched_source=build,
                    build_dir=build_dir,
                    expected_project_commit=commit,
                ))

    def test_rejects_configured_inventory_from_another_source_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            clean, build, build_dir, commit = self.fixture(Path(temporary))
            path = build_dir / "openq4_game_sources.json"
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            snapshot["sourceRoot"] = clean.as_posix()
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "configured in-tree game source inventory"):
                verify(Namespace(
                    clean_source=clean,
                    patched_source=build,
                    build_dir=build_dir,
                    expected_project_commit=commit,
                ))


if __name__ == "__main__":
    unittest.main()
