from __future__ import annotations

import pathlib
import sys
import unittest
from email.message import Message
from urllib.request import Request
from urllib.error import HTTPError, URLError
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from download_engine_release_artifact import (
    _StripGitHubCredentialsOnCrossOriginRedirect,
    clear_native_output,
    request_bytes,
    ENGINES,
)


class EngineArtifactDownloaderRedirectTests(unittest.TestCase):
    def test_doom3bfg_release_artifact_maps_to_its_isolated_runtime(self):
        native_dir, manifest = ENGINES["doom3bfg"]
        self.assertEqual(native_dir, "doom3bfg-runtime/src/main/jniLibs/arm64-v8a")
        self.assertEqual(
            manifest,
            "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json",
        )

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


    def test_request_retries_transient_no_route_to_host_and_succeeds(self) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return b"verified-artifact"

        class Opener:
            def __init__(self):
                self.calls = 0

            def open(self, request, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise URLError(OSError(113, "No route to host"))
                return Response()

        opener = Opener()
        with patch("download_engine_release_artifact.urllib.request.build_opener",
                   return_value=opener), patch("download_engine_release_artifact.time.sleep") as sleep:
            payload = request_bytes("https://api.github.com/repos/example/repo/artifact",
                                    "test-token", "application/vnd.github+json")

        self.assertEqual(b"verified-artifact", payload)
        self.assertEqual(2, opener.calls)
        sleep.assert_called_once_with(2)

    def test_request_retries_temporary_github_server_error(self) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return b"ok"

        class Opener:
            def __init__(self):
                self.calls = 0

            def open(self, request, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise HTTPError(request.full_url, 503, "Service Unavailable",
                                    Message(), None)
                return Response()

        opener = Opener()
        with patch("download_engine_release_artifact.urllib.request.build_opener",
                   return_value=opener), patch("download_engine_release_artifact.time.sleep") as sleep:
            payload = request_bytes("https://api.github.com/repos/example/repo/artifact",
                                    "test-token", "application/vnd.github+json")

        self.assertEqual(b"ok", payload)
        self.assertEqual(2, opener.calls)
        sleep.assert_called_once_with(2)

    def test_request_does_not_retry_permanent_github_client_error(self) -> None:
        class Opener:
            def __init__(self):
                self.calls = 0

            def open(self, request, timeout):
                self.calls += 1
                raise HTTPError(request.full_url, 404, "Not Found", Message(), None)

        opener = Opener()
        with patch("download_engine_release_artifact.urllib.request.build_opener",
                   return_value=opener), patch("download_engine_release_artifact.time.sleep") as sleep:
            with self.assertRaises(HTTPError):
                request_bytes("https://api.github.com/repos/example/repo/missing",
                              "test-token", "application/vnd.github+json")

        self.assertEqual(1, opener.calls)
        sleep.assert_not_called()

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
