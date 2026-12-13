#!/usr/bin/env python3
"""Record one independently completed ARM64 engine Release run for APK reuse."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE_KEYS = {
    "chocolate-doom": "chocolate_doom",
    "uhexen2": "uhexen2",
    "serioussam": "serioussam",
    "quakespasm": "quakespasm",
    "ioquake3": "ioquake3",
    "dhewm3": "dhewm3",
    "yamagi": "yamagi",
    "fteqw": "fteqw",
    "gzdoom": "gzdoom",
    "openjk": "openjk",
    "openq4": "openq4",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=sorted(ENGINE_KEYS), required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--manifest", type=Path, default=ROOT / ".oagin-engine-artifact-runs.json")
    args = parser.parse_args()
    if args.run_id <= 0:
        parser.error("--run-id must be a positive GitHub Actions run ID")
    path = args.manifest.resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("Engine artifact run manifest must be a JSON object.")
    key = ENGINE_KEYS[args.engine]
    data[key] = args.run_id
    revision = data.get("revision", 0)
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 0:
        raise SystemExit("Engine artifact manifest revision must be a non-negative integer.")
    data["revision"] = revision + 1
    data["package_request"] = f"{args.engine}-arm64-run-{args.run_id}"
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"PASS: recorded {args.engine} artifact workflow run {args.run_id}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
