from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseWorkflowTests(unittest.TestCase):
    def test_release_tag_is_pinned_to_the_exact_build_commit(self) -> None:
        workflow = (ROOT / ".github/workflows/android-arm64-package-verified.yml").read_text(encoding="utf-8")
        self.assertIn("target_commitish: ${{ github.sha }}", workflow)
        self.assertIn("Pin release tag to exact build commit", workflow)
        self.assertIn('git tag --force "${RELEASE_TAG}" "${BUILD_SHA}"', workflow)
        self.assertIn('git push --force origin "refs/tags/${RELEASE_TAG}"', workflow)


if __name__ == "__main__":
    unittest.main()
