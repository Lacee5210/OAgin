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
    "DOOM 3 BFG": "doom3bfg-runtime/src/main/assets/doom3bfg/oagin-doom3bfg-runtime.json",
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
DOOM3BFG_EXTRACTED_NATIVE_LIBRARIES = {
    "libRBDoom3BFG.so",
    "libq3eloader.so",
    "libc++_shared.so",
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
    "DOOM 3 BFG": "doom3bfg-runtime/src/main/jniLibs/arm64-v8a",
}


def fail(message: str) -> None:
    raise SystemExit("ERROR: " + message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def parse_dex_class_hierarchy(data: bytes) -> tuple[dict[str, str | None], set[str]]:
    """Read DEX class_defs and direct superclass descriptors without external tools."""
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

    return hierarchy, set(type_descriptors)


def verify_gzdoom_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    game_class = "Lcom/msa/freedoom/Game;"
    sdl_activity = "Lcom/oagin/gzdoom/sdl2012/SDLActivity;"
    native_lib = "Lcom/oagin/gzdoom/sdl/NativeLib;"
    old_sdl_activity = "Lorg/libsdl/app2012/SDLActivity;"
    old_sdl_prefix = "Lorg/libsdl/app2012/"
    all_classes: dict[str, str | None] = {}
    all_types: set[str] = set()

    for name, blob in dex_blobs:
        # A class name passed to Class.forName()/reflection is stored as a DEX
        # string, not necessarily as a type_id. Scan raw DEX bytes as well as
        # descriptors so a lazy Activity path cannot retain the old namespace.
        if b"org.libsdl.app2012" in blob or b"org/libsdl/app2012" in blob:
            fail(f"{name} contains a stale upstream org.libsdl.app2012 DEX string reference")
        try:
            classes, descriptors = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class across DEX files: {descriptor}")
            all_classes[descriptor] = superclass
        all_types.update(descriptors)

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
        fail("APK still references the upstream org.libsdl.app2012 namespace: "
             + ", ".join(stale_gzdoom_sdl_references[:8]))

    print("PASS: GZDoom Game directly extends its relocated SDLActivity; no upstream app2012 DEX references remain.")


def verify_gzdoom_native_sdl_namespace(native_blob: bytes, source_name: str = "libGZDM.so") -> None:
    """Require SDL JNI registration to target the relocated Activity packaged in DEX."""
    legacy_tokens = (
        b"org/libsdl/app2012/SDLActivity",
        b"org.libsdl.app2012.SDLActivity",
        b"org/libsdl/app2012/SDLAudioManager",
        b"org.libsdl.app2012.SDLAudioManager",
        b"org_libsdl_app2012",
        b"Java_org_libsdl_app2012_",
    )
    stale = [token.decode("ascii") for token in legacy_tokens if token in native_blob]
    if stale:
        fail(f"{source_name} contains stale upstream SDL JNI class lookup(s): " + ", ".join(stale))
    expected = (
        b"com/oagin/gzdoom/sdl2012/SDLActivity",
        b"Java_com_oagin_gzdoom_sdl2012_",
    )
    missing = [token.decode("ascii") for token in expected if token not in native_blob]
    if missing:
        fail(
            f"{source_name} is missing relocated SDL JNI class/symbol token(s): "
            + ", ".join(missing)
            + ". The NDK artifact may have been built from the unpatched upstream JNI tree."
        )
    print("PASS: GZDoom native SDL JNI class and symbols use the OAgin namespace.")


def verify_quake4_dex_hierarchy(dex_blobs: list[tuple[str, bytes]]) -> None:
    activity = "Lcom/oagin/quake4/Quake4Activity;"
    sdl_activity = "Lcom/oagin/quake4/sdl/SDLActivity;"
    all_classes: dict[str, str | None] = {}
    for name, blob in dex_blobs:
        try:
            classes, _ = parse_dex_class_hierarchy(blob)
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
    diagnostics = "Lcom/oagin/doom3bfg/Doom3BfgDiagnostics;"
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
            classes, _ = parse_dex_class_hierarchy(blob)
        except (ValueError, struct.error) as error:
            fail(f"{name} has malformed DEX class metadata while checking DOOM 3 BFG: {error}")
        for descriptor, superclass in classes.items():
            if descriptor in all_classes:
                fail(f"APK defines a duplicate class while checking DOOM 3 BFG: {descriptor}")
            all_classes[descriptor] = superclass

    required = (activity, diagnostics, host, q3e, jni, callbacks, q3e_sdl, sdl, sdl_activity, sdl_controller)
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--require-quake4", action="store_true",
                        help="fail unless the dedicated Quake 4 native runtime manifest is present")
    parser.add_argument("--require-doom3bfg", action="store_true",
                        help="fail unless the verified DOOM 3 BFG native-only bundle is present")
    args = parser.parse_args()
    apk_path = args.apk.resolve()
    if not apk_path.is_file():
        fail(f"APK not found: {apk_path}")

    expected_files: dict[str, str] = {}
    expected_assets: dict[str, str] = {}
    manifests = dict(MANIFESTS)
    quake4_manifest = ROOT / MANIFESTS["Quake 4"]
    if not quake4_manifest.is_file() and not args.require_quake4:
        manifests.pop("Quake 4")
    bfg_manifest_path = ROOT / MANIFESTS["DOOM 3 BFG"]
    if not args.require_doom3bfg:
        if not bfg_manifest_path.is_file():
            manifests.pop("DOOM 3 BFG")
        else:
            bfg_status = json.loads(bfg_manifest_path.read_text(encoding="utf-8"))
            if bfg_status.get("nativeBuildCompleted") is not True:
                manifests.pop("DOOM 3 BFG")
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
            source_library = ROOT / LIBRARY_DIRS[engine] / name
            if not source_library.is_file():
                fail(f"{engine} source native library is missing: {name}")
            source_digest = digest(source_library.read_bytes())
            if not re.fullmatch(r"[0-9a-f]{64}", digest_value or ""):
                fail(f"{engine} manifest has no valid SHA-256 for native library: {name}")
            if digest_value != source_digest:
                fail(f"{engine} source native library checksum differs from its manifest: {name}")
            previous = expected_files.get(name)
            if previous and previous != source_digest:
                fail(f"Two runtimes declare different contents for the same native SONAME: {name}")
            expected_files[name] = source_digest

        if engine == "DOOM 3 BFG":
            for field in ("androidLaunchHostIntegrated", "androidTouchControlsIntegrated",
                          "gameDataInspectorIntegrated"):
                if manifest.get(field) is not True:
                    fail(f"DOOM 3 BFG manifest does not attest {field}=true")
            if manifest.get("androidDeviceSmokeTested") is not False:
                fail("DOOM 3 BFG device smoke test must remain pending until a physical-device run")
            host_files = manifest.get("androidHostJavaFiles")
            host_hash = manifest.get("androidHostJavaSha256")
            if not isinstance(host_files, list) or not host_files or not re.fullmatch(r"[0-9a-f]{64}", str(host_hash or "")):
                fail("DOOM 3 BFG Android host source provenance is missing")
            host_digest = hashlib.sha256()
            for relative_host_path in sorted(host_files):
                if (not isinstance(relative_host_path, str) or relative_host_path.startswith("/")
                        or ".." in Path(relative_host_path).parts):
                    fail(f"DOOM 3 BFG host manifest contains an unsafe source path: {relative_host_path!r}")
                host_path = ROOT / "doom3bfg-runtime" / relative_host_path
                if not host_path.is_file():
                    fail(f"DOOM 3 BFG host source is missing: {relative_host_path}")
                host_digest.update(relative_host_path.encode("utf-8") + b"\0")
                host_digest.update(host_path.read_bytes() + b"\0")
            if host_digest.hexdigest() != host_hash:
                fail("DOOM 3 BFG host source SHA-256 differs from its manifest")
            manifest_asset = "assets/doom3bfg/oagin-doom3bfg-runtime.json"
            expected_assets[manifest_asset] = digest(path.read_bytes())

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
            previous_asset_hash = expected_assets.get(apk_asset, "")
            if previous_asset_hash and source_asset_digest != previous_asset_hash:
                fail(f"Two runtimes provide different content for the same APK asset path: {apk_asset}")
            expected_assets[apk_asset] = source_asset_digest

    with zipfile.ZipFile(apk_path) as archive:
        names = set(archive.namelist())
        dex_files = sorted(name for name in names if re.fullmatch(r"classes(?:\d+)?\.dex", name))
        if not dex_files:
            fail("APK contains no DEX bytecode; Android runtime Activities cannot be loaded.")
        dex_blobs = [(name, archive.read(name)) for name in dex_files]
        verify_gzdoom_dex_hierarchy(dex_blobs)
        gzdoom_sdl_elf = "lib/arm64-v8a/libGZDM.so"
        if gzdoom_sdl_elf not in names:
            fail("APK is missing libGZDM.so, which owns the GZDoom SDL JNI registration.")
        verify_gzdoom_native_sdl_namespace(archive.read(gzdoom_sdl_elf), gzdoom_sdl_elf)
        if "Quake 4" in manifests:
            verify_quake4_dex_hierarchy(dex_blobs)
        if "DOOM 3 BFG" in manifests:
            verify_doom3bfg_dex_hierarchy(dex_blobs)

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
            if name in DOOM3BFG_EXTRACTED_NATIVE_LIBRARIES and info.compress_type != zipfile.ZIP_DEFLATED:
                fail(
                    f"DOOM 3 BFG library is not compressed for install-time extraction: {name}. "
                    "The Q3E loader resolves the BFG engine from Android's native library directory."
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
    print("PASS: native library names and attested checksums match the runtime manifests.")
    print("PASS: no non-ARM64 .so payloads or undeclared native files were packaged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
