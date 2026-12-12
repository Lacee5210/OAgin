"""Shared regression contract for monotonically increasing Android app releases."""
from __future__ import annotations

import re


def assert_app_version_contract(test_case, gradle_text: str) -> None:
    code = re.search(r"(?m)^\s*versionCode\s+(\d+)\b", gradle_text)
    name = re.search(r"""(?m)^\s*versionName\s+['"]([0-9]+\.[0-9]+\.[0-9]+)['"]""", gradle_text)
    test_case.assertIsNotNone(code, "app/build.gradle must declare versionCode")
    test_case.assertIsNotNone(name, "app/build.gradle must declare a semantic versionName")
    test_case.assertGreaterEqual(int(code.group(1)), 45, "Android versionCode must not regress")
    version = tuple(int(part) for part in name.group(1).split("."))
    test_case.assertGreaterEqual(version, (0, 5, 37), "Android versionName must not regress below 0.5.37")
