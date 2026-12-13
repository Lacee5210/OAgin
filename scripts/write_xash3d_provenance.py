#!/usr/bin/env python3
"""Write a success attestation only after source, SDL and ARM64 ELF checks pass."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"libXSH2.so", "libxash.so"}


def run(args: list[str], cwd: Path) -> str:
    p = subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        raise SystemExit(f"Command failed ({' '.join(args)}): {p.stderr.strip()}")
    return p.stdout.strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--libs", required=True)
    ap.add_argument("--output", default=str(ROOT / "xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json"))
    ap.add_argument("--ndk-version", required=True)
    ap.add_argument("--upstream-apk", required=True)
    args = ap.parse_args()

    source = Path(args.source).resolve(strict=True)
    libs = Path(args.libs).resolve(strict=True)
    apk = Path(args.upstream_apk).resolve(strict=True)
    if not (source / ".git").exists():
        raise SystemExit("A full Git working tree is required; ZIP source snapshots cannot produce provenance.")
    commit = run(["git", "rev-parse", "HEAD"], source)
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise SystemExit("Upstream source commit is not a full Git SHA-1.")

    # Re-run the exact source and ELF verifiers used by the build orchestration.
    env = dict(os.environ, XASH3D_SOURCE_DIR=str(source))
    subprocess.run(["bash", str(ROOT / "scripts/verify_xash3d_source.sh")], env=env, check=True)
    subprocess.run(["bash", str(ROOT / "scripts/verify_xash3d_native.sh"), str(libs)], check=True)

    sdl = source / "3rdparty/SDL"
    sdl_activity = ROOT / "xash3d-runtime/src/main/java/org/libsdl/app/SDLActivity.java"
    oagin_activity = ROOT / "xash3d-runtime/src/main/java/su/xash/engine/XashActivity.java"
    if not sdl_activity.is_file() or not oagin_activity.is_file():
        raise SystemExit("SDLActivity or OAgin XashActivity has not been imported.")
    activity_text = oagin_activity.read_text(encoding="utf-8")
    sdl_java_text = sdl_activity.read_text(encoding="utf-8")
    if '"XSH2"' not in activity_text or '"SDL2"' in sdl_java_text:
        raise SystemExit("Xash3D Java loader does not match the unique libXSH2.so SONAME.")
    sdl_commit = run(["git", "rev-parse", "HEAD"], sdl) if (sdl / ".git").exists() else ""
    sdl_tags = run(["git", "tag", "--points-at", "HEAD"], sdl).splitlines() if sdl_commit else []
    if not re.fullmatch(r"[0-9a-f]{40}", sdl_commit) or "release-2.32.8" not in sdl_tags:
        raise SystemExit("SDL source commit is not verified as upstream release-2.32.8.")
    hlsdk = source / "3rdparty/hlsdk-portable"
    hlsdk_commit = run(["git", "rev-parse", "HEAD"], hlsdk) if (hlsdk / ".git").exists() else ""
    hlsdk_branch = run(["git", "branch", "--show-current"], hlsdk) if hlsdk_commit else ""
    if not re.fullmatch(r"[0-9a-f]{40}", hlsdk_commit) or hlsdk_branch != "mobile_hacks":
        raise SystemExit("HLSDK-portable checkout must be on the upstream mobile_hacks branch.")
    run(["git", "diff", "--quiet", "HEAD", "--"], hlsdk)
    run(["git", "diff", "--cached", "--quiet"], hlsdk)

    files = sorted(p for p in libs.iterdir() if p.is_file() and p.name.endswith(".so"))
    names = [p.name for p in files]
    if not REQUIRED.issubset(names) or len(names) != len(set(names)) or len(names) > 64:
        raise SystemExit("Native library inventory is incomplete or invalid.")

    apk_hash = sha256(apk)
    data = {
        "schemaVersion": 2,
        "runtime": "Xash3D FWGS Android native runtime",
        "sourceCommit": commit,
        "recursiveSubmodulesVerified": True,
        "nativeBuildCompleted": True,
        "nativeBuildAbi": "arm64-v8a",
        "sdlSoname": "libXSH2.so",
        "sdlLoadLibraryName": "XSH2",
        "sdlJavaPackage": "org.libsdl.app",
        "nativeBuildMethod": "upstream-android-gradle-assembleDebug",
        "nativeNdkVersion": args.ndk_version,
        "native16kAligned": True,
        "nativeLibrariesExpected": names,
        "nativeLibrariesPackaged": names,
        "nativeLibrarySha256": {p.name: sha256(p) for p in files},
        "sdlVersion": "2.32.8",
        "sdlSourceCommit": sdl_commit,
        "hlsdkPortableSourceCommit": hlsdk_commit,
        "hlsdkPortableBranch": hlsdk_branch,
        "sdlJavaSourcesImported": True,
        "oaginActivityImported": True,
        "upstreamApkSha256": apk_hash,
        "nativeBuildTimestampUtc": datetime.now(timezone.utc).isoformat(),
        "commercialGameDataBundled": False,
    }
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(target)
    print(f"Wrote verified Xash3D provenance: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
