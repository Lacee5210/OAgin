from __future__ import annotations

import pathlib
import sys
import unittest
from email.message import Message
from urllib.request import Request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from download_engine_release_artifact import (
    _StripGitHubCredentialsOnCrossOriginRedirect,
    clear_native_output,
)


class EngineArtifactDownloaderRedirectTests(unittest.TestCase):
    def setUp(self) -> None:
        self.handler = _StripGitHubCredentialsOnCrossOriginRedirect()
        self.headers = Message()
        self.headers["Location"] = "https://productionresultssa1.blob.core.windows.net/signed-artifact"

    def test_cross_origin_artifact_redirect_strips_github_bearer_credentials(self) -> None:
        request = Request(
            "https://api.github.com/repos/Lacee5210/OAgin/actions/artifacts/123/zip",
            headers={
                "Authorization": "Bearer do-not-forward",
                "X-GitHub-Api-Version": "2022-11-28",
                "Accept": "application/vnd.github+json",
                "User-Agent": "OAgin-engine-artifact-downloader",
            },
        )
        redirected = self.handler.redirect_request(
            request, None, 302, "Found", self.headers,
            "https://productionresultssa1.blob.core.windows.net/signed-artifact",
        )
        self.assertIsNotNone(redirected)
        redirected_headers = {name.lower(): value for name, value in redirected.header_items()}
        self.assertNotIn("authorization", redirected_headers)
        self.assertNotIn("x-github-api-version", redirected_headers)
        self.assertEqual("application/vnd.github+json", redirected_headers["accept"])
        self.assertEqual("OAgin-engine-artifact-downloader", redirected_headers["user-agent"])

    def test_native_restore_clears_stale_prebuilt_libraries_before_extracting_authoritative_asset(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            native = root / "gzdoom-runtime/src/main/jniLibs/arm64-v8a"
            native.mkdir(parents=True)
            (native / "libstale-upstream.so").write_bytes(b"stale")
            (native / "libalso-stale.so").write_bytes(b"stale")
            (native / "README.txt").write_text("staging note", encoding="utf-8")

            clear_native_output(root, "gzdoom-runtime/src/main/jniLibs/arm64-v8a")

            self.assertTrue(native.is_dir())
            self.assertEqual([], list(native.glob("*.so")))
            self.assertEqual([], list(native.iterdir()))

    def test_same_origin_github_redirect_keeps_authorization(self) -> None:
        request = Request(
            "https://api.github.com/repos/Lacee5210/OAgin/actions/artifacts/123",
            headers={
                "Authorization": "Bearer same-origin-only",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        redirected = self.handler.redirect_request(
            request, None, 307, "Temporary Redirect", self.headers,
            "https://api.github.com/repos/Lacee5210/OAgin/actions/artifacts/123/zip",
        )
        self.assertIsNotNone(redirected)
        redirected_headers = {name.lower(): value for name, value in redirected.header_items()}
        self.assertEqual("Bearer same-origin-only", redirected_headers["authorization"])
        self.assertEqual("2022-11-28", redirected_headers["x-github-api-version"])


if __name__ == "__main__":
    unittest.main()
