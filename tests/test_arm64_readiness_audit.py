import shutil
import shutil
from pathlib import Path

from tools.audit_android_arm64_readiness import create_report

ROOT = Path(__file__).resolve().parents[1]


def test_runtime_audit_counts_only_actual_verified_arm64_elfs():
    report = create_report(ROOT, None, shutil.which("readelf"))
    quake4_manifest = ROOT / "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json"
    quake4_built = quake4_manifest.is_file()
    expected_count = 12 if quake4_built else 11
    expected_verified = 2 if quake4_built else 1
    assert report["runtimeCount"] == expected_count
    assert report["verifiedRuntimeCount"] == expected_verified
    states = {item["module"]: item["verified"] for item in report["runtimes"]}
    assert states["openjk-runtime"] is True
    if quake4_built:
        assert states["quake4-runtime"] is True
    assert sum(states.values()) == expected_verified


def test_retained_source_archives_all_match_manifest_hashes():
    report = create_report(ROOT, None, shutil.which("readelf"))
    assert len(report["sourceArchives"]) >= 17
    assert report["sourceArchiveIssues"] == []
    assert all(item["verified"] for item in report["sourceArchives"])


def test_quake4_dependency_archive_is_not_misreported_as_engine_source():
    report = create_report(ROOT, None, shutil.which("readelf"))
    candidate = next(item for item in report["additionalCandidates"] if item["name"] == "Quake 4 / OpenQ4")
    assert candidate["state"] == "dependency-source-only"
    assert "not the OpenQ4 engine" in candidate["detail"]
    assert "pinned openQ4 v0.15.0 Git commit" in candidate["detail"]


def test_restricted_wolf3d_source_is_excluded_from_release_manifest():
    report = create_report(ROOT, None, shutil.which("readelf"))
    assert not (ROOT / "third_party/sources/wolf3d-master.zip").exists()
    assert "wolf3d-master.zip" in (ROOT / "third_party/SOURCE_ARCHIVE_MANIFEST.json").read_text()
