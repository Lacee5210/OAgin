import importlib.util
import pathlib
import tempfile
import unittest
import urllib.error
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/publish_github_release.py"
SPEC = importlib.util.spec_from_file_location("oagin_release_publisher", SCRIPT)
PUBLISHER = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(PUBLISHER)


class FakeResponse:
    def __init__(self, value):
        self.payload = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        import json
        return json.dumps(self.payload).encode("utf-8")


class GitHubReleasePublisherTests(unittest.TestCase):
    def write_assets(self, root: pathlib.Path):
        apk = root / "OAgin-v0.5.46-Android-ARM64-debug.apk"
        apk.write_bytes(b"fake apk package bytes")
        checksum = root / (apk.name + ".sha256")
        import hashlib
        digest = hashlib.sha256(apk.read_bytes()).hexdigest()
        checksum.write_text(f"{digest}  {apk.name}\n", encoding="ascii")
        return apk, checksum

    def test_find_release_reuses_existing_draft_when_tag_endpoint_returns_404(self):
        draft = {
            "id": 1234,
            "tag_name": "v0.5.46",
            "draft": True,
            "upload_url": "https://uploads.github.com/repos/Lacee5210/OAgin/releases/1234/assets{?name,label}",
            "assets": [],
        }
        with mock.patch.object(PUBLISHER, "api_request") as api:
            api.side_effect = [
                urllib.error.HTTPError("url", 404, "Not Found", {}, None),
                [draft],
            ]
            result = PUBLISHER.find_release("token", "https://api.github.com/repos/Lacee5210/OAgin/releases", "v0.5.46")
        self.assertEqual(result["id"], 1234)
        self.assertEqual(api.call_count, 2)

    def test_upload_retries_http_408_using_a_streamed_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk, _checksum = self.write_assets(pathlib.Path(tmp))
            release = {"assets": []}
            uploaded = {"name": apk.name, "size": apk.stat().st_size, "state": "uploaded"}
            error = urllib.error.HTTPError("upload", 408, "Request Timeout", {}, None)
            with mock.patch.object(PUBLISHER, "api_request", return_value=release) as api, \
                 mock.patch.object(PUBLISHER.urllib.request, "urlopen",
                                   side_effect=[error, FakeResponse(uploaded)]) as urlopen, \
                 mock.patch.object(PUBLISHER.time, "sleep") as sleep:
                result = PUBLISHER.upload_asset(
                    "token", "https://api.github.com/repos/Lacee5210/OAgin/releases",
                    1234, "https://uploads.github.com/repos/Lacee5210/OAgin/releases/1234/assets",
                    apk)
            self.assertEqual(result["state"], "uploaded")
            self.assertEqual(urlopen.call_count, 2)
            # Initial check, post-timeout reconciliation, and retry preflight.
            self.assertEqual(api.call_count, 3)
            self.assertGreaterEqual(sleep.call_count, 1)
            request = urlopen.call_args_list[0].args[0]
            self.assertEqual(request.get_header("Content-length"), str(apk.stat().st_size))
            self.assertTrue(hasattr(request.data, "read"))

    def test_upload_does_not_repeat_if_github_completed_asset_before_timeout_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk, _checksum = self.write_assets(pathlib.Path(tmp))
            empty = {"assets": []}
            complete = {"assets": [{
                "id": 99,
                "name": apk.name,
                "size": apk.stat().st_size,
                "state": "uploaded",
            }]}
            error = urllib.error.HTTPError("upload", 408, "Request Timeout", {}, None)
            with mock.patch.object(PUBLISHER, "api_request", side_effect=[empty, complete]) as api, \
                 mock.patch.object(PUBLISHER.urllib.request, "urlopen", side_effect=[error]) as urlopen:
                result = PUBLISHER.upload_asset(
                    "token", "https://api.github.com/repos/Lacee5210/OAgin/releases",
                    1234, "https://uploads.github.com/repos/Lacee5210/OAgin/releases/1234/assets",
                    apk)
            self.assertEqual(result["state"], "uploaded")
            self.assertEqual(urlopen.call_count, 1)
            self.assertEqual(api.call_count, 2)

    def test_upload_removes_incomplete_asset_before_retrying(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk, _checksum = self.write_assets(pathlib.Path(tmp))
            incomplete = {"assets": [{
                "id": 77,
                "name": apk.name,
                "size": 1,
                "state": "uploaded",
            }]}
            complete = {"assets": []}
            response = {"name": apk.name, "size": apk.stat().st_size, "state": "uploaded"}
            error = urllib.error.HTTPError("upload", 408, "Request Timeout", {}, None)
            # First read sees the incomplete asset; DELETE succeeds. The two
            # following reads confirm it is gone after the timeout and before retry.
            with mock.patch.object(PUBLISHER, "api_request", side_effect=[incomplete, {}, {}, {}]) as api, \
                 mock.patch.object(PUBLISHER.urllib.request, "urlopen",
                                   side_effect=[error, FakeResponse(response)]) as urlopen, \
                 mock.patch.object(PUBLISHER.time, "sleep"):
                result = PUBLISHER.upload_asset(
                    "token", "https://api.github.com/repos/Lacee5210/OAgin/releases",
                    1234, "https://uploads.github.com/repos/Lacee5210/OAgin/releases/1234/assets",
                    apk)
            self.assertEqual(result["state"], "uploaded")
            self.assertEqual(urlopen.call_count, 2)
            self.assertIn("/assets/77", api.call_args_list[1].args[1])

    def test_validate_assets_rejects_a_mismatched_checksum_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk, checksum = self.write_assets(pathlib.Path(tmp))
            checksum.write_text("0" * 64 + "  " + apk.name + "\n", encoding="ascii")
            with self.assertRaises(ValueError):
                PUBLISHER.validate_assets(apk, checksum)


    def test_publish_can_create_a_non_latest_prerelease_for_device_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk, checksum = self.write_assets(pathlib.Path(tmp))
            created = {
                "id": 4321,
                "tag_name": "oagin-apk-rc-test",
                "draft": True,
                "upload_url": "https://uploads.github.com/repos/Lacee5210/OAgin/releases/4321/assets{?name,label}",
                "assets": [],
            }
            published = {
                "id": 4321,
                "tag_name": "oagin-apk-rc-test",
                "draft": False,
                "prerelease": True,
                "html_url": "https://github.com/Lacee5210/OAgin/releases/tag/oagin-apk-rc-test",
            }
            with (
                mock.patch.object(PUBLISHER, "find_release", return_value=None),
                mock.patch.object(PUBLISHER, "api_request", side_effect=[created, published]) as api,
                mock.patch.object(PUBLISHER, "upload_asset") as upload,
            ):
                url, digest = PUBLISHER.publish(
                    "Lacee5210/OAgin", "token", "oagin-apk-rc-test",
                    "OAgin 0.5.49 Quake 4 test candidate", "abc123",
                    apk, checksum, prerelease=True, make_latest=False)

            self.assertEqual(url, published["html_url"])
            self.assertEqual(digest, PUBLISHER.validate_assets(apk, checksum))
            self.assertEqual(upload.call_count, 2)
            create_payload = api.call_args_list[0].kwargs["payload"]
            patch_payload = api.call_args_list[1].kwargs["payload"]
            self.assertTrue(create_payload["prerelease"])
            self.assertTrue(create_payload["draft"])
            self.assertTrue(patch_payload["prerelease"])
            self.assertFalse(patch_payload["draft"])
            self.assertEqual(patch_payload["make_latest"], "false")

if __name__ == "__main__":
    unittest.main()
