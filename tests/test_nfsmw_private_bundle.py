from __future__ import annotations

import hashlib
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_nfsmw_private_arm64_archive as verifier


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class NfsmwPrivateBundleTests(unittest.TestCase):
    def make_bundle(self, root: Path, *, include_extra: bool = False, tamper_manifest: bool = False) -> Path:
        staging = root / "staging"
        payload = staging / "payload"
        payload.mkdir(parents=True)
        library_data = {}
        for name in sorted(verifier.EXPECTED_LIBRARIES):
            data = ("private-test-fixture:" + name).encode("ascii")
            library_data[name] = data
            (payload / name).write_bytes(data)

        readme = (
            "Private NFSMW PC build. This is not yet a playable OAgin Core. "
            "Do not upload to public GitHub Releases or Actions artifacts.\n"
        )
        (staging / "README.txt").write_text(readme, encoding="utf-8")
        manifest = {
            "schemaVersion": 1,
            "engine": "pc",
            "game": "Need for Speed: Most Wanted (2005)",
            "target": "Android arm64-v8a",
            "nativeBuildCompleted": True,
            "native16kAligned": True,
            "androidDeviceSmokeTested": False,
            "publicRedistributionAllowed": False,
            "privateInputDigestsAndPins": {
                "ghidra.analysis.summary.sha256": "a" * 64,
            },
            "nativeLibraries": [
                {"name": name, "sha256": sha(data)}
                for name, data in sorted(library_data.items())
            ],
        }
        if tamper_manifest:
            manifest["native16kAligned"] = False
        (staging / "oagin-nfsmw-pc-arm64.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        if include_extra:
            (staging / "Speed.exe").write_bytes(b"commercial game executable")

        archive = root / "private-bundle.tar.gz"
        with tarfile.open(archive, "w:gz") as bundle:
            bundle.add(staging, arcname=".")
        return archive

    def test_private_bundle_contains_only_expected_native_payload_and_attestation(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = self.make_bundle(Path(temp))
            result = verifier.verify_archive(archive)
            self.assertEqual(result["libraryCount"], 7)
            self.assertEqual(result["privateArchiveSha256"], sha(archive.read_bytes()))

    def test_private_bundle_rejects_embedded_commercial_game_executable(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = self.make_bundle(Path(temp), include_extra=True)
            with self.assertRaisesRegex(verifier.BundleError, "inventory mismatch"):
                verifier.verify_archive(archive)

    def test_private_bundle_rejects_unverified_native_alignment_attestation(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = self.make_bundle(Path(temp), tamper_manifest=True)
            with self.assertRaisesRegex(verifier.BundleError, "16 KB alignment"):
                verifier.verify_archive(archive)


if __name__ == "__main__":
    unittest.main()
