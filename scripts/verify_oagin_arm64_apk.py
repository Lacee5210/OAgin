#!/usr/bin/env python3
"""Verify that a merged OAgin APK contains the complete attested ARM64 runtimes."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {
    "GZDoom": "gzdoom-runtime/src/main/assets/oagin-gzdoom-runtime.json",
    "FTEQW": "fteqw-runtime/src/main/assets/fte/oagin-fteqw-runtime.json",
    "Xash3D": "xash3d-runtime/src/main/assets/xash/oagin-xash3d-runtime.json",
    "OpenJK": "openjk-runtime/src/main/assets/openjk/oagin-openjk-runtime.json",
    "Chocolate Doom": "chocolate-doom-runtime/src/main/assets/chocolate/oagin-chocolate-doom-runtime.json",
    "uHexen2": "uhexen2-runtime/src/main/assets/uhexen2/oagin-uhexen2-runtime.json",
    "Serious Sam": "serioussam-runtime/src/main/assets/serioussam/oagin-serioussam-runtime.json",
    "QuakeSpasm": "quakespasm-runtime/src/main/assets/quakespasm/oagin-quakespasm-runtime.json",
    "ioquake3": "ioquake3-runtime/src/main/assets/ioquake3/oagin-ioquake3-runtime.json",
    "dhewm3": "dhewm3-runtime/src/main/assets/dhewm3/oagin-dhewm3-runtime.json",
    "Yamagi Quake II": "yamagi-runtime/src/main/assets/yamagi/oagin-yamagi-runtime.json",
    "Quake 4": "quake4-runtime/src/main/assets/quake4/oagin-quake4-runtime.json",
    "DOOM 3 BFG (native bundle only)": "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json",
    "Return to Castle Wolfenstein": ".cache/rtcw/native-output/arm64-v8a/oagin-rtcw-runtime.json",
}
QUAKE4_EXTRACTED_NATIVE_LIBRARIES = {
    "libOQ4Cxx.so",
    "libSDL3.so",
    "libquake4.so",
    "librenderer-gles_arm64.so",
    "libgame-sp_arm64.so",
    "libgame-mp_arm64.so",
    "libOQ4OpenAL.so",
}
DOOM3BFG_CORE_ONLY_LIBRARIES = {
    "libRBDoom3BFG.so",
    "libq3eloader.so",
}
YAMAGI_CORE_ONLY_LIBRARIES = {
    "libYQ2S.so",
    "libyquake2.so",
    "libref_gles3.so",
    "libgame.so",
}
RTCW_CORE_ONLY_LIBRARIES = {
    "libRTCWSL.so",
    "libRTCWGL.so",
    "libRTCWMain.so",
    "libRTCWCG.so",
    "libRTCWQG.so",
    "libRTCWUI.so",
}
CORE_ONLY_NATIVE_ENGINES = {
    "DOOM 3 BFG (native bundle only)",
    "Yamagi Quake II",
    "Return to Castle Wolfenstein",
}

LIBRARY_DIRS = {
    "GZDoom": "gzdoom-runtime/src/main/jniLibs/arm64-v8a",
    "FTEQW": "fteqw-runtime/src/main/jniLibs/arm64-v8a",
    "Xash3D": "xash3d-runtime/src/main/jniLibs/arm64-v8a",
    "OpenJK": "openjk-runtime/src/main/jniLibs/arm64-v8a",
    "Chocolate Doom": "chocolate-doom-runtime/src/main/jniLibs/arm64-v8a",
    "uHexen2": "uhexen2-runtime/src/main/jniLibs/arm64-v8a",
    "Serious Sam": "serioussam-runtime/src/main/jniLibs/arm64-v8a",
    "QuakeSpasm": "quakespasm-runtime/src/main/jniLibs/arm64-v8a",
    "ioquake3": "ioquake3-runtime/src/main/jniLibs/arm64-v8a",
    "dhewm3": "dhewm3-runtime/src/main/jniLibs/arm64-v8a",
    "Yamagi Quake II": "yamagi-runtime/src/main/jniLibs/arm64-v8a",
    "Quake 4": "quake4-runtime/src/main/jniLibs/arm64-v8a",
    "DOOM 3 BFG (native bundle only)": "doom3bfg-runtime/src/main/jniLibs/arm64-v8a",
    "Return to Castle Wolfenstein": "rtcw-runtime/src/main/jniLibs/arm64-v8a",
}

# The RTCW payload is built into its isolated cache and never copied into the APK host.
NATIVE_LIBRARY_DIRS = dict(LIBRARY_DIRS)
NATIVE_LIBRARY_DIRS["Return to Castle Wolfenstein"] = ".cache/rtcw/native-output/arm64-v8a"


def fail(message: str) -> None:
    raise SystemExit("ERROR: " + message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def select_runtime_manifests(
    root: Path,
    *,
    require_quake4: bool = False,
    require_doom3bfg: bool = False,
) -> dict[str, str]:
    """Select runtime manifests whose native payloads are present in this APK build workspace.

    RTCW's Java/SDL host is part of every combined APK, but its seven native libraries
    are an independently installed Engine Core. The package-verified workflow restores
    the immutable RTCW Core Release into host-module verification paths and mirrors its
    manifest/native inventory into .cache/rtcw for this exclusion audit. The RTCW
    Gradle source sets remain empty for jniLibs/assets, so this staging must never add
    the separately downloadable Core payload to the APK inventory.
    """
    manifests = dict(MANIFESTS)

    quake4_manifest = root / MANIFESTS["Quake 4"]
    if not quake4_manifest.is_file() and not require_quake4:
        manifests.pop("Quake 4")

    bfg_manifest_path = root / MANIFESTS["DOOM 3 BFG (native bundle only)"]
    if not require_doom3bfg:
        if not bfg_manifest_path.is_file():
            manifests.pop("DOOM 3 BFG (native bundle only)")
        else:
            bfg_status = json.loads(bfg_manifest_path.read_text(encoding="utf-8"))
            if bfg_status.get("nativeBuildCompleted") is not True:
                manifests.pop("DOOM 3 BFG (native bundle only)")

    rtcw_manifest_path = root / MANIFESTS["Return to Castle Wolfenstein"]
    if not rtcw_manifest_path.is_file():
        manifests.pop("Return to Castle Wolfenstein")
    else:
        rtcw_status = json.loads(rtcw_manifest_path.read_text(encoding="utf-8"))
        if rtcw_status.get("nativeBuildCompleted") is not True:
            manifests.pop("Return to Castle Wolfenstein")

    return manifests


def read_uleb128(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    for _ in range(5):
        if offset >= len(data):
            raise ValueError("truncated ULEB128 value")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        if not (byte & 0x80):
            return value, offset
        shift += 7
    raise ValueError("oversized ULEB128 value")


def parse_dex_class_hierarchy(data: bytes) -> tuple[dict[str, str | None], set[str], set[str]]:
    """Read DEX class_defs, type descriptors and all DEX string_ids without external tools."""
    if len(data) < 0x70 or data[:4] != b"dex\n" or data[7] != 0:
        raise ValueError("invalid or truncated DEX header")
    file_size, header_size, endian_tag = struct.unpack_from("<III", data, 0x20)
    if file_size != len(data) or header_size != 0x70 or endian_tag != 0x12345678:
        raise ValueError("unsupported DEX header size, file size or byte order")

    string_count, string_offset = struct.unpack_from("<II", data, 0x38)
    type_count, type_offset = struct.unpack_from("<II", data, 0x40)
    class_count, class_offset = struct.unpack_from("<II", data, 0x60)

    def check_section(offset: int, count: int, item_size: int, label: str) -> None:
        if count == 0:
            return
        if offset < 0x70 or offset + count * item_size > len(data):
            raise ValueError(f"{label} table is outside the DEX file")

    check_section(string_offset, string_count, 4, "string_ids")
    check_section(type_offset, type_count, 4, "type_ids")
    check_section(class_offset, class_count, 32, "class_defs")

    strings: list[str] = []
    for index in range(string_count):
        string_data_offset = struct.unpack_from("<I", data, string_offset + index * 4)[0]
        if string_data_offset >= len(data):
            raise ValueError("string_data offset is outside the DEX file")
        _, cursor = read_uleb128(data, string_data_offset)
        end = data.find(b"\0", cursor)
        if end < 0:
            raise ValueError("unterminated DEX string_data item")
        strings.append(data[cursor:end].decode("utf-8", errors="replace"))

    type_descriptors: list[str] = []
    for index in range(type_count):
        descriptor_index = struct.unpack_from("<I", data, type_offset + index * 4)[0]
        if descriptor_index >= len(strings):
            raise ValueError("type_id references a missing DEX string")
        type_descriptors.append(strings[descriptor_index])

    hierarchy: dict[str, str | None] = {}
    for index in range(class_count):
        class_index, _access, superclass_index = struct.unpack_from(
            "<III", data, class_offset + index * 32
        )
        if class_index >= len(type_descriptors):
            raise ValueError("class_def references a missing class type")
        class_descriptor = type_descriptors[class_index]
        if superclass_index == 0xffffffff:
            superclass_descriptor = None
        elif superclass_index < len(type_descriptors):
            superclass_descriptor = type_descriptors[superclass_index]
        else:
            raise ValueError("class_def references a missing superclass type")
        if class_descriptor in hierarchy:
            raise ValueError(f"duplicate class definition in DEX: {class_descriptor}")
        hierarchy[class_descriptor] = superclass_descriptor

    return hierarchy, set(type_descriptors), set(strings)


def verify_gzdoom_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    game_class = "Lcom/msa/freedoom/Game;"
    sdl_activity = "Lcom/oagin/gzdoom/sdl2012/SDLActivity;"
    native_lib = "Lcom/oagin/gzdoom/sdl/NativeLib;"
    old_sdl_activity = "Lorg/libsdl/app2012/SDLActivity;"
    old_sdl_prefix = "Lorg/libsdl/app2012/"
    all_classes: dict[str, str | None] = {}
    all_types: set[str] = set()
    all_strings: set[str] = set()

    for name, blob in dex_blobs:
        try:
            classes, descriptors, strings = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class across DEX files: {descriptor}")
            all_classes[descriptor] = superclass
        all_types.update(descriptors)
        all_strings.update(strings)

    for descriptor in (game_class, sdl_activity, native_lib):
        if descriptor not in all_classes:
            fail("APK is missing the imported GZDoom Android host class: " + descriptor)

    actual_superclass = all_classes[game_class]
    if actual_superclass != sdl_activity:
        fail(
            "GZDoom Game has the wrong direct SDL superclass: "
            f"expected {sdl_activity}, found {actual_superclass!r}. "
            "The SDL package relocation was not applied to Game.kt before DEX compilation."
        )
    if all_classes[sdl_activity] != "Landroid/app/Activity;":
        fail("Relocated GZDoom SDLActivity does not directly extend android.app.Activity.")
    stale_gzdoom_sdl_references = sorted(
        descriptor for descriptor in all_types
        if descriptor == old_sdl_activity or descriptor.startswith(old_sdl_prefix)
    )
    if stale_gzdoom_sdl_references:
        fail("APK still references the upstream org.libsdl.app2012 namespace in DEX types: "
             + ", ".join(stale_gzdoom_sdl_references[:8]))

    # Class.forName()/reflection references are stored as ordinary DEX strings,
    # not necessarily as type_ids. Scan every DEX string_id so an old class name
    # cannot survive while the Game superclass itself is correctly relocated.
    stale_gzdoom_sdl_strings = sorted(
        value for value in all_strings
        if "org.libsdl.app2012" in value or "org/libsdl/app2012" in value
    )
    if stale_gzdoom_sdl_strings:
        fail("APK contains stale upstream GZDoom SDL class-name strings in DEX: "
             + ", ".join(stale_gzdoom_sdl_strings[:8]))

    print("PASS: GZDoom Game directly extends its relocated SDLActivity; no upstream app2012 type or string references remain.")


def verify_quake4_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    activity = "Lcom/oagin/quake4/Quake4Activity;"
    sdl_activity = "Lcom/oagin/quake4/sdl/SDLActivity;"
    all_classes: dict[str, str | None] = {}
    for name, blob in dex_blobs:
        try:
            classes, _, _ = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata while checking Quake 4: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class while checking Quake 4: {descriptor}")
            all_classes[descriptor] = superclass
    if activity not in all_classes:
        fail("APK is missing the Quake 4 Android Activity.")
    if sdl_activity not in all_classes:
        fail("APK is missing the relocated Quake 4 SDL3 Activity.")
    if all_classes[activity] != sdl_activity:
        fail("Quake4Activity does not directly extend the isolated Quake 4 SDL3 Activity.")
    if all_classes[sdl_activity] != "Landroid/app/Activity;":
        fail("Quake 4 SDL3 Activity does not directly extend android.app.Activity.")
    print("PASS: Quake4Activity extends the uniquely namespaced SDL3 host; no DEX class collision detected.")


def verify_doom3bfg_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    activity = "Lcom/oagin/doom3bfg/Doom3BfgActivity;"
    host = "Lcom/oagin/doom3bfg/runtime/Q3EMain;"
    q3e = "Lcom/oagin/doom3bfg/runtime/Q3E;"
    jni = "Lcom/oagin/doom3bfg/runtime/Q3EJNI;"
    callbacks = "Lcom/oagin/doom3bfg/runtime/Q3ECallbackObj;"
    q3e_sdl = "Lcom/oagin/doom3bfg/runtime/sdl/Q3ESDL;"
    sdl = "Lcom/oagin/doom3bfg/runtime/sdl/SDL;"
    sdl_activity = "Lcom/oagin/doom3bfg/runtime/sdl/SDLActivity;"
    sdl_controller = "Lcom/oagin/doom3bfg/runtime/sdl/SDLControllerManager;"
    all_classes: dict[str, str | None] = {}
    for name, blob in dex_blobs:
        try:
            classes, _, _ = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata while checking DOOM 3 BFG: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class while checking DOOM 3 BFG: {descriptor}")
            all_classes[descriptor] = superclass

    required = (activity, host, q3e, jni, callbacks, q3e_sdl, sdl, sdl_activity, sdl_controller)
    missing = [descriptor for descriptor in required if descriptor not in all_classes]
    if missing:
        fail("APK is missing DOOM 3 BFG Android host DEX classes: " + ", ".join(missing))
    if all_classes[activity] != host:
        fail("Doom3BfgActivity does not directly extend the isolated OAgin Q3E host Activity.")
    if all_classes[host] != "Landroid/app/Activity;":
        fail("OAgin Q3EMain does not directly extend android.app.Activity.")
    stale = sorted(
        descriptor for descriptor in all_classes
        if descriptor.startswith("Lcom/n0n3m4/q3e/")
    )
    if stale:
        fail("APK contains stale upstream Q3E DEX classes: " + ", ".join(stale[:8]))
    print("PASS: DOOM 3 BFG Activity/JNI/SDL host classes are present in the OAgin namespace; no stale Q3E DEX classes detected.")


def verify_rtcw_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    launch_activity = "Lcom/oagin/rtcw/RtcwLaunchActivity;"
    sdl_activity = "Lcom/oagin/rtcw/RtcwSdlActivity;"
    namespaced_sdl = "Lcom/oagin/rtcw/sdl/SDLActivity;"
    all_classes: dict[str, str | None] = {}
    for name, blob in dex_blobs:
        try:
            classes, _, _ = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata while checking RTCW: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class while checking RTCW: {descriptor}")
            all_classes[descriptor] = superclass

    required = (launch_activity, sdl_activity, namespaced_sdl)
    missing = [descriptor for descriptor in required if descriptor not in all_classes]
    if missing:
        fail("APK is missing the RTCW Java/SDL host classes: " + ", ".join(missing))
    if all_classes[launch_activity] != "Landroid/app/Activity;":
        fail("RtcwLaunchActivity must directly extend android.app.Activity.")
    if all_classes[sdl_activity] != namespaced_sdl:
        fail("RtcwSdlActivity does not extend the isolated OAgin RTCW SDLActivity.")
    if all_classes[namespaced_sdl] != "Landroid/app/Activity;":
        fail("RTCW namespaced SDLActivity must directly extend android.app.Activity.")
    print("PASS: RTCW launch and SDL Java Activities are in the APK; native RTCW remains Core-only.")


def verify_yamagi_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    activity = "Lcom/oagin/yamagi/YamagiActivity;"
    sdl_activity = "Lcom/oagin/yamagi/sdl/SDLActivity;"
    all_classes: dict[str, str | None] = {}
    for name, blob in dex_blobs:
        try:
            classes, _, _ = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata while checking Yamagi: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class while checking Yamagi: {descriptor}")
            all_classes[descriptor] = superclass
    if activity not in all_classes or sdl_activity not in all_classes:
        fail("APK is missing the Yamagi Activity or its namespaced SDL2 Java host.")
    if all_classes[activity] != sdl_activity:
        fail("YamagiActivity does not directly extend the isolated Yamagi SDLActivity.")
    if all_classes[sdl_activity] != "Landroid/app/Activity;":
        fail("Yamagi SDLActivity does not directly extend android.app.Activity.")
    print("PASS: Yamagi Java/SDL Activity host remains in the APK while native engine libraries are Core-only.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--require-quake4", action="store_true",
                        help="fail unless the dedicated Quake 4 native runtime manifest is present")
    parser.add_argument("--require-doom3bfg", action="store_true",
                        help="require the BFG Java/JNI host and verify that native engine libraries are excluded from the APK")
    parser.add_argument("--require-core-host", action="store_true",
                        help="require the APK-owned liboagin_core_host.so built by the Gradle CMake step")
    args = parser.parse_args()
    apk_path = args.apk.resolve()
    if not apk_path.is_file():
        fail(f"APK not found: {apk_path}")

    expected_files: dict[str, str] = {}
    expected_assets: dict[str, str] = {}
    manifests = select_runtime_manifests(
        ROOT,
        require_quake4=args.require_quake4,
        require_doom3bfg=args.require_doom3bfg,
    )
    for engine, relative in manifests.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"{engine} provenance manifest is missing: {relative}")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for field in ("nativeBuildCompleted", "native16kAligned"):
            if manifest.get(field) is not True:
                fail(f"{engine} manifest does not attest {field}=true")
        if manifest.get("nativeBuildAbi") != "arm64-v8a":
            fail(f"{engine} manifest does not attest arm64-v8a")
        if engine == "DOOM 3 BFG (native bundle only)":
            for field in ("androidLaunchHostIntegrated", "touchControlsIntegrated",
                          "gameDataInspectorIntegrated", "q3eJniNamespaceRelocated"):
                if manifest.get(field) is not True:
                    fail(f"DOOM 3 BFG manifest does not attest {field}=true")
            if manifest.get("q3eJniPackage") != "com.oagin.doom3bfg.runtime":
                fail("DOOM 3 BFG manifest does not attest the OAgin Q3E JNI package.")
            if manifest.get("commercialGameDataBundled") is not False:
                fail("DOOM 3 BFG APK must not contain commercial game data.")
        expected = manifest.get("nativeLibrariesExpected")
        packaged = manifest.get("nativeLibrariesPackaged")
        if not isinstance(expected, list) or not expected or sorted(expected) != sorted(packaged or []):
            fail(f"{engine} manifest expected/packaged native-library inventory is inconsistent")
        hashes = manifest.get("nativeLibrarySha256", {})
        if not isinstance(hashes, dict):
            fail(f"{engine} SHA-256 inventory is missing")
        if sorted(hashes) != sorted(expected):
            fail(f"{engine} SHA-256 inventory does not cover every native library")
        for name in expected:
            if not isinstance(name, str) or not re.fullmatch(r"lib[A-Za-z0-9_+.-]+\.so", name):
                fail(f"{engine} manifest contains an invalid native filename: {name!r}")
            digest_value = hashes.get(name, "") if isinstance(hashes, dict) else ""
            source_library = ROOT / NATIVE_LIBRARY_DIRS[engine] / name
            if not source_library.is_file():
                fail(f"{engine} source native library is missing: {name}")
            source_digest = digest(source_library.read_bytes())
            if not re.fullmatch(r"[0-9a-f]{64}", digest_value or ""):
                fail(f"{engine} manifest has no valid SHA-256 for native library: {name}")
            if digest_value != source_digest:
                fail(f"{engine} source native library checksum differs from its manifest: {name}")
            # BFG's checked native files are the separately downloadable Core payload.
            # Verify their provenance in the build workspace, but never add them to
            # the base APK's expected native-library inventory.
            if engine not in CORE_ONLY_NATIVE_ENGINES:
                previous = expected_files.get(name)
                if previous and previous != source_digest:
                    fail(f"Two runtimes declare different contents for the same native SONAME: {name}")
                expected_files[name] = source_digest

        if engine == "Quake 4":
            if manifest.get("sdlJavaPackage") != "com.oagin.quake4.sdl":
                fail("Quake 4 manifest does not attest its unique SDL3 Java package.")
            if manifest.get("sdlNativeJniPrefix") != "com_oagin_quake4_sdl":
                fail("Quake 4 manifest does not attest its unique SDL3 JNI prefix.")
            if manifest.get("ndkVersion") != "30.0.16248370":
                fail("Quake 4 manifest does not attest the isolated NDK r30 build.")
            if manifest.get("privateCxxSoname") != "libOQ4Cxx.so" or manifest.get("privateCxxIsolatedProcess") != ":quake4":
                fail("Quake 4 private NDK r30 C++ runtime isolation is missing.")
            if manifest.get("singlePlayerAvailable") is not True or manifest.get("multiplayerAvailable") is not True:
                fail("Quake 4 SP/MP support is not attested.")

        asset_items = manifest.get("engineAssets", [])
        if not isinstance(asset_items, list):
            fail(f"{engine} engineAssets inventory is malformed")
        asset_hashes = manifest.get("engineAssetSha256", {})
        if not isinstance(asset_hashes, dict):
            fail(f"{engine} engineAssetSha256 inventory is malformed")
        module_asset_root = ROOT / LIBRARY_DIRS[engine].replace("/jniLibs/arm64-v8a", "/assets")
        for asset in asset_items:
            if not isinstance(asset, str) or not asset or asset.startswith("/") or ".." in Path(asset).parts:
                fail(f"{engine} manifest contains an unsafe engine asset path: {asset!r}")
            apk_asset = "assets/" + asset
            source_asset = module_asset_root / asset
            if not source_asset.is_file():
                fail(f"{engine} source engine asset is missing: {asset}")
            asset_hash = asset_hashes.get(asset, "")
            source_asset_digest = digest(source_asset.read_bytes())
            if asset_hash and asset_hash != source_asset_digest:
                fail(f"{engine} source engine asset checksum differs from its manifest: {asset}")
            if engine == "Quake 4":
                if not re.fullmatch(r"[0-9a-f]{64}", asset_hash or ""):
                    fail(f"Quake 4 Core asset has no valid SHA-256: {asset}")
                if source_asset_digest != asset_hash:
                    fail(f"Quake 4 Core source asset checksum differs from its manifest: {asset}")
                # Keep the source files in the restored Core workspace for provenance checks,
                # but do not add them to the base APK asset inventory.
                continue
            # BFG legal/provenance assets travel inside its Core archive as well.
            if engine == "DOOM 3 BFG (native bundle only)":
                continue
            previous_asset_hash = expected_assets.get(apk_asset, "")
            if previous_asset_hash and source_asset_digest != previous_asset_hash:
                fail(f"Two runtimes provide different content for the same APK asset path: {apk_asset}")
            expected_assets[apk_asset] = source_asset_digest

    # The generic Core Host belongs to the APK, not to an independently downloaded engine Core.
    # Unit fixtures run before Gradle/CMake and intentionally omit this output. The real
    # package workflow passes --require-core-host after assembleDebug, making it mandatory
    # for the published APK without coupling source-only verifier tests to a native build.
    if args.require_core_host:
        host_library_name = "liboagin_core_host.so"
        host_build_root = ROOT / "app/build"
        host_candidates = [
            item for item in host_build_root.rglob(host_library_name)
            if item.is_file() and "arm64-v8a" in item.parts
        ] if host_build_root.is_dir() else []
        merged_candidates = [item for item in host_candidates if "merged_native_libs" in item.parts]
        selected_host_candidates = merged_candidates or host_candidates
        if not selected_host_candidates:
            fail("APK-owned generic Core Host library was not built: liboagin_core_host.so")
        host_hashes = {digest(item.read_bytes()) for item in selected_host_candidates}
        if len(host_hashes) != 1:
            fail("Multiple Core Host native build outputs have different contents.")
        expected_files[host_library_name] = next(iter(host_hashes))

    with zipfile.ZipFile(apk_path) as archive:
        names = set(archive.namelist())
        forbidden_quake4_assets = [
            name for name in names
            if name.startswith("assets/baseoq4/")
            or name.startswith("assets/quake4/")
            or name in {"assets/openq4-package-manifest.txt", "assets/openq4-package-version.txt"}
        ]
        if forbidden_quake4_assets:
            fail(
                "Quake 4 redistributable overlay must be supplied by the Engine Core, not the APK: "
                + ", ".join(sorted(forbidden_quake4_assets)[:20])
            )
        forbidden_bfg_native = {
            "lib/arm64-v8a/" + library for library in DOOM3BFG_CORE_ONLY_LIBRARIES
        }
        forbidden_bfg_payload = sorted(
            name for name in names
            if name in forbidden_bfg_native or name.startswith("assets/doom3bfg/")
        )
        if forbidden_bfg_payload:
            fail(
                "DOOM 3 BFG native binaries and provenance assets must be supplied by the Engine Core, not the APK: "
                + ", ".join(forbidden_bfg_payload[:20])
            )
        forbidden_yamagi_native = sorted(
            "lib/arm64-v8a/" + library
            for library in YAMAGI_CORE_ONLY_LIBRARIES
            if "lib/arm64-v8a/" + library in names
        )
        forbidden_yamagi_payload = sorted(
            name for name in names
            if name in forbidden_yamagi_native or name.startswith("assets/yamagi/")
        )
        if forbidden_yamagi_payload:
            fail(
                "Yamagi native libraries and provenance manifest must be supplied by the Engine Core, not the APK: "
                + ", ".join(forbidden_yamagi_payload[:20])
            )

        forbidden_rtcw_native = {
            "lib/arm64-v8a/" + library for library in RTCW_CORE_ONLY_LIBRARIES
        }
        forbidden_rtcw_payload = sorted(
            name for name in names
            if name in forbidden_rtcw_native or name.startswith("assets/rtcw/")
        )
        if forbidden_rtcw_payload:
            fail(
                "RTCW native libraries and provenance manifest must be supplied by the Engine Core, not the APK: "
                + ", ".join(forbidden_rtcw_payload[:20])
            )
        dex_files = sorted(name for name in names if re.fullmatch(r"classes(?:\d+)?\.dex", name))
        if not dex_files:
            fail("APK contains no DEX bytecode; Android runtime Activities cannot be loaded.")
        dex_blobs = [(name, archive.read(name)) for name in dex_files]
        verify_gzdoom_dex_hierarchy(dex_blobs)
        verify_yamagi_dex_hierarchy(dex_blobs)
        verify_rtcw_dex_hierarchy(dex_blobs)
        if "Quake 4" in manifests:
            verify_quake4_dex_hierarchy(dex_blobs)
        if args.require_doom3bfg or "DOOM 3 BFG (native bundle only)" in manifests:
            verify_doom3bfg_dex_hierarchy(dex_blobs)
            print("PASS: DOOM 3 BFG Java/JNI host is in the APK; its native engine is Core-only.")

        actual_arm64 = sorted(
            name.rsplit("/", 1)[-1]
            for name in names
            if name.startswith("lib/arm64-v8a/") and name.endswith(".so")
        )
        if len(actual_arm64) != len(set(actual_arm64)):
            fail("APK contains duplicate native library basenames")
        missing_libs = sorted(set(expected_files) - set(actual_arm64))
        unexpected_libs = sorted(set(actual_arm64) - set(expected_files))
        if missing_libs:
            fail("APK is missing ARM64 runtime libraries: " + ", ".join(missing_libs))
        if unexpected_libs:
            fail("APK contains undeclared ARM64 runtime libraries: " + ", ".join(unexpected_libs))

        for name, expected_hash in expected_files.items():
            apk_name = "lib/arm64-v8a/" + name
            info = archive.getinfo(apk_name)
            if name in QUAKE4_EXTRACTED_NATIVE_LIBRARIES and info.compress_type != zipfile.ZIP_DEFLATED:
                fail(
                    f"Quake 4 library is not compressed for install-time extraction: {name}. "
                    "openQ4 loads renderer/game modules from nativeLibraryDir using dlopen."
                )
            content = archive.read(apk_name)
            if expected_hash and digest(content) != expected_hash:
                fail(f"APK native library differs from the attested runtime: {name}")

        missing_assets = sorted(set(expected_assets) - names)
        if missing_assets:
            fail("APK is missing runtime support assets: " + ", ".join(missing_assets[:20]))
        for asset_name, expected_hash in expected_assets.items():
            if digest(archive.read(asset_name)) != expected_hash:
                fail(f"APK runtime support asset differs from the imported source: {asset_name}")
        if any(name.startswith("lib/") and name.endswith(".so") and not name.startswith("lib/arm64-v8a/") for name in names):
            fail("APK unexpectedly contains non-ARM64 native libraries")

    print(f"PASS: combined OAgin APK includes {len(expected_files)} declared ARM64 native libraries.")
    print("PASS: Quake 4 redistributable overlay assets are excluded from the APK and supplied by its installed Core.")
    print("PASS: DOOM 3 BFG engine libraries and provenance assets are excluded from the APK and supplied by its installed Core.")
    print("PASS: Yamagi Quake II's four native libraries are excluded from the APK and supplied by its installed Core.")
    print("PASS: RTCW native libraries and provenance assets are excluded from the APK and supplied by its installed Core.")
    print("PASS: native library names and attested checksums match the runtime manifests.")
    print("PASS: no non-ARM64 .so payloads or undeclared native files were packaged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
