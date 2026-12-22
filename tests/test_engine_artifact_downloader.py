from __future__ import annotations

import hashlib
import io
import json
import pathlib
import sys
import tarfile
import unittest
from email.message import Message
from urllib.request import Request
from urllib.error import HTTPError, URLError
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from download_engine_release_artifact import (
    _StripGitHubCredentialsOnCrossOriginRedirect,
    ENGINES,
    clear_native_output,
    extract_tar,
    mirror_rtcw_cache_artifact,
    request_bytes,
    restore_engine_artifact,
    verify_restored,
    RTCW_LIBRARIES,
    RTCW_LICENSES,
)


class EngineArtifactDownloaderRedirectTests(unittest.TestCase):
    def test_doom3bfg_release_artifact_maps_to_its_own_native_bundle_module(self) -> None:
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


    def test_prefer_actions_artifact_skips_existing_release_assets(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temporary:
            with patch("download_engine_release_artifact.Path.cwd", return_value=Path(temporary)), \
                 patch("download_engine_release_artifact.download_release", return_value=b"old-release") as release, \
                 patch("download_engine_release_artifact.download_actions_artifact", return_value=b"native-actions-zip") as actions, \
                 patch("download_engine_release_artifact.clear_native_output") as clear, \
                 patch("download_engine_release_artifact.extract_actions_zip", return_value=4) as extract, \
                 patch("download_engine_release_artifact.verify_restored") as verify:
                restore_engine_artifact(
                    "Lacee5210/OAgin",
                    "yamagi",
                    48358104203,
                    "test-token",
                    prefer_actions_artifact=True,
                )

        release.assert_not_called()
        actions.assert_called_once_with("Lacee5210/OAgin", "yamagi", 48358104203, "test-token")
        clear.assert_called_once()
        extract.assert_called_once_with(
            b"native-actions-zip",
            Path(temporary),
            ENGINES["yamagi"][0],
            ENGINES["yamagi"][1],
        )
        verify.assert_called_once_with(Path(temporary), ENGINES["yamagi"][0], ENGINES["yamagi"][1], 4)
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


    def test_extract_tar_accepts_only_same_path_hardlink_duplicates(self) -> None:
        import io
        import tarfile
        import tempfile

        member_name = "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"
        payload = b'{"schemaVersion":1,"nativeBuildCompleted":true}'

        archive_bytes = io.BytesIO()
        with tarfile.open(fileobj=archive_bytes, mode="w:gz") as archive:
            regular = tarfile.TarInfo(member_name)
            regular.size = len(payload)
            archive.addfile(regular, io.BytesIO(payload))

            duplicate = tarfile.TarInfo(member_name)
            duplicate.type = tarfile.LNKTYPE
            duplicate.linkname = member_name
            archive.addfile(duplicate)

        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            count = extract_tar(
                archive_bytes.getvalue(),
                root,
                "quake4-runtime/src/main/jniLibs/arm64-v8a",
                member_name,
            )
            restored = root / member_name
            self.assertEqual(0, count)
            self.assertEqual(payload, restored.read_bytes())
            self.assertFalse(restored.is_symlink())

    def test_extract_tar_rejects_cross_path_hardlinks(self) -> None:
        import io
        import tarfile
        import tempfile

        source_name = "quake4-runtime/src/main/assets/quake4/LICENSE"
        target_name = "quake4-runtime/src/main/assets/quake4/LICENSING.md"
        payload = b"license"
        archive_bytes = io.BytesIO()
        with tarfile.open(fileobj=archive_bytes, mode="w:gz") as archive:
            regular = tarfile.TarInfo(source_name)
            regular.size = len(payload)
            archive.addfile(regular, io.BytesIO(payload))
            duplicate = tarfile.TarInfo(target_name)
            duplicate.type = tarfile.LNKTYPE
            duplicate.linkname = source_name
            archive.addfile(duplicate)

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(SystemExit):
                extract_tar(
                    archive_bytes.getvalue(),
                    pathlib.Path(temporary),
                    "quake4-runtime/src/main/jniLibs/arm64-v8a",
                    "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json",
                )


    def test_extract_yamagi_release_ignores_only_its_two_pinned_license_notices(self) -> None:
        import io
        import tarfile
        import tempfile

        native_dir = "yamagi-runtime/src/main/jniLibs/arm64-v8a"
        manifest_name = "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"
        license_names = (
            "yamagi-runtime/src/main/assets/yamagi/licenses/YAMAGI-LICENSE",
            "yamagi-runtime/src/main/assets/yamagi/licenses/SDL2-LICENSE.txt",
        )
        native_names = ("libYQ2S.so", "libyquake2.so", "libref_gles3.so", "libgame.so")
        archive_bytes = io.BytesIO()
        with tarfile.open(fileobj=archive_bytes, mode="w:gz") as archive:
            for name in native_names:
                member = tarfile.TarInfo(native_dir + "/" + name)
                member.size = 6
                archive.addfile(member, io.BytesIO(b"native"))
            manifest = tarfile.TarInfo(manifest_name)
            manifest.size = 2
            archive.addfile(manifest, io.BytesIO(b"{}"))
            for name in license_names:
                notice = tarfile.TarInfo(name)
                notice.size = 7
                archive.addfile(notice, io.BytesIO(b"license"))

        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            count = extract_tar(archive_bytes.getvalue(), root, native_dir, manifest_name)
            self.assertEqual(4, count)
            for name in native_names:
                self.assertEqual(b"native", (root / native_dir / name).read_bytes())
            self.assertEqual(b"{}", (root / manifest_name).read_bytes())
            for name in license_names:
                self.assertFalse((root / name).exists())

    def test_extract_yamagi_release_does_not_ignore_link_typed_license_notice(self) -> None:
        import io
        import tarfile
        import tempfile

        native_dir = ENGINES["yamagi"][0]
        manifest_name = ENGINES["yamagi"][1]
        notice_name = "yamagi-runtime/src/main/assets/yamagi/licenses/SDL2-LICENSE.txt"
        archive_bytes = io.BytesIO()
        with tarfile.open(fileobj=archive_bytes, mode="w:gz") as archive:
            link = tarfile.TarInfo(notice_name)
            link.type = tarfile.LNKTYPE
            link.linkname = "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json"
            archive.addfile(link)

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(SystemExit):
                extract_tar(archive_bytes.getvalue(), pathlib.Path(temporary), native_dir, manifest_name)

    def test_extract_yamagi_release_still_rejects_unexpected_license_or_asset_files(self) -> None:
        import io
        import tarfile
        import tempfile

        native_dir = ENGINES["yamagi"][0]
        manifest_name = ENGINES["yamagi"][1]
        unexpected = "yamagi-runtime/src/main/assets/yamagi/licenses/THIRD-PARTY.txt"
        archive_bytes = io.BytesIO()
        with tarfile.open(fileobj=archive_bytes, mode="w:gz") as archive:
            member = tarfile.TarInfo(unexpected)
            member.size = 7
            archive.addfile(member, io.BytesIO(b"license"))

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(SystemExit):
                extract_tar(archive_bytes.getvalue(), pathlib.Path(temporary), native_dir, manifest_name)


    def test_rtcw_release_artifact_maps_to_its_apk_host_module(self) -> None:
        native_dir, manifest = ENGINES["rtcw"]
        self.assertEqual(native_dir, "rtcw-runtime/src/main/jniLibs/arm64-v8a")
        self.assertEqual(manifest, "rtcw-runtime/src/main/assets/rtcw/oagin-rtcw-runtime.json")

    def test_rtcw_release_ustar_is_mapped_verified_and_mirrored_for_apk_exclusion_checks(self) -> None:
        import tempfile
        from pathlib import Path

        library_payloads = {name: ("fixture:" + name).encode("ascii") for name in RTCW_LIBRARIES}
        hashes = {name: hashlib.sha256(payload).hexdigest() for name, payload in library_payloads.items()}
        manifest_data = {
            "schemaVersion": 1, "engineId": "rtcw",
            "upstreamCommit": "a96888bbd3c1ac42e7300d2526c4f71194371ed2",
            "iortcwCommit": "438e7d413b5f7277187c35b032eb0ef9093ae778",
            "sdlCommit": "0aef2c3612294b8ed4fb9626b8426f4c9c835c6d",
            "gl4esCommit": "a025615bc79ac43ec911dced8fe5b8eb45a0b72d",
            "sourceRevision": "3drtcw:a96888bbd3c1ac42e7300d2526c4f71194371ed2",
            "nativeBuildAbi": "arm64-v8a",
            "nativeBuildNdkVersion": "28.2.13676358",
            "nativeBuildNdkVersionRequired": "28.2.13676358",
            "nativeBuildCompleted": True, "native16kAligned": True,
            "androidApi29BuildVerified": True, "androidActivityImported": True,
            "androidSdlHostVerified": True,
            "androidSdlJavaPackageVerified": "com.oagin.rtcw.sdl",
            "sdlSoname": "libRTCWSL.so", "sdlLoadLibraryName": "RTCWSL",
            "sdlJavaPackage": "com.oagin.rtcw.sdl",
            "commercialGameDataBundled": False,
            "nativeLibrariesPackagedVerified": True, "nativeCorePackage": True,
            "nativeCorePackageFormat": "POSIX-USTAR",
            "nativeCorePackageIncludesGameData": False,
            "nativeCorePackageIncludesLicenses": True, "coreBuildNumber": 51065013897,
            "nativeLibrariesExpected": list(RTCW_LIBRARIES),
            "nativeLibrariesPackaged": list(RTCW_LIBRARIES),
            "nativeLibrarySha256": hashes,
        }
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.USTAR_FORMAT) as archive:
            for directory in ("rtcw", "rtcw/arm64-v8a", "rtcw/licenses"):
                info = tarfile.TarInfo(directory + "/")
                info.type = tarfile.DIRTYPE
                archive.addfile(info)
            members = {
                **{f"rtcw/arm64-v8a/{name}": payload for name, payload in library_payloads.items()},
                "rtcw/oagin-rtcw-runtime.json": json.dumps(manifest_data).encode("utf-8"),
                **{f"rtcw/licenses/{name}": ("license:" + name).encode("ascii") for name in RTCW_LICENSES},
            }
            for name, payload in members.items():
                info = tarfile.TarInfo(name)
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            native_dir, manifest = ENGINES["rtcw"]
            count = extract_tar(buffer.getvalue(), root, native_dir, manifest)
            self.assertEqual(len(RTCW_LIBRARIES), count)
            verify_restored(root, native_dir, manifest, count)
            mirror_rtcw_cache_artifact(root, native_dir, manifest)
            cache = root / ".cache/rtcw/native-output/arm64-v8a"
            for name, payload in library_payloads.items():
                self.assertEqual(payload, (root / native_dir / name).read_bytes())
                self.assertEqual(payload, (cache / name).read_bytes())
            self.assertTrue((cache / "oagin-rtcw-runtime.json").is_file())
            self.assertTrue((root / "rtcw-runtime/src/main/assets/rtcw/licenses" / RTCW_LICENSES[0]).is_file())

    def test_rtcw_release_ustar_rejects_unexpected_files_and_links(self) -> None:
        from pathlib import Path
        import tempfile

        cases = (
            (tarfile.REGTYPE, "rtcw/unexpected.bin"),
            (tarfile.SYMTYPE, "rtcw/arm64-v8a/libRTCWSL.so"),
        )
        for member_type, member_name in cases:
            with self.subTest(member_type=member_type), tempfile.TemporaryDirectory() as temporary:
                buffer = io.BytesIO()
                with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.USTAR_FORMAT) as archive:
                    info = tarfile.TarInfo(member_name)
                    info.type = member_type
                    if member_type == tarfile.REGTYPE:
                        payload = b"unexpected"
                        info.size = len(payload)
                        archive.addfile(info, io.BytesIO(payload))
                    else:
                        info.linkname = "rtcw/arm64-v8a/libRTCWSL.so"
                        archive.addfile(info)
                with self.assertRaises(SystemExit):
                    extract_tar(buffer.getvalue(), Path(temporary), *ENGINES["rtcw"])


if __name__ == "__main__":
    unittest.main()
