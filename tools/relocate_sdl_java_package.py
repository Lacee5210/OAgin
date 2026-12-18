#!/usr/bin/env python3
"""Relocate an SDL Android Java package and matching native JNI class names.

The operation is deterministic and fail-closed: Java/Kotlin source paths are
moved with their package, all source references in Java/Kotlin/C/C++/headers
are rewritten, and the old namespace is rejected if any reference survives.
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

SOURCE_EXTENSIONS = {".java", ".kt", ".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".m", ".mm", ".mk", ".cmake", ".txt"}


def package_path(package: str) -> str:
    return package.replace(".", "/")


def rewrite_text(text: str, old: str, new: str) -> str:
    old_path, new_path = package_path(old), package_path(new)
    old_jni_prefix = "Java_" + old.replace(".", "_")
    new_jni_prefix = "Java_" + new.replace(".", "_")
    # JNI symbol names and SDL's SDL_JAVA_PREFIX macro must be rewritten before
    # general package occurrences. SDL 2 uses the macro to build JNI symbols.
    text = re.sub(re.escape(old_jni_prefix) + r"(?=[A-Za-z0-9_])", lambda m: new_jni_prefix, text)
    # SDL2_OpenTouch has mutually exclusive prefixes for both app and app2012:
    # replacing only a complete-word match misses the app2012 branch. Preserve
    # any package suffix (for example 2012) while replacing the common prefix.
    old_macro_prefix = old.replace(".", "_")
    new_macro_prefix = new.replace(".", "_")
    text = re.sub(
        r"(SDL_JAVA_PREFIX\s+)" + re.escape(old_macro_prefix) + r"([A-Za-z0-9_]*)",
        lambda m: m.group(1) + new_macro_prefix + m.group(2),
        text,
    )
    # Java/Kotlin package and import spellings, JNI FindClass/descriptors, and
    # build-time source references. Include app-prefixed subpackages such as
    # org.libsdl.app2012 as well as org.libsdl.app.foo.
    text = re.sub(re.escape(old) + r"(?=[A-Za-z0-9_.]|\b)", lambda m: new, text)
    text = re.sub(re.escape(old_path) + r"(?=[A-Za-z0-9_/]|\b)", lambda m: new_path, text)
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java-root", type=Path, required=True, help="Java/Kotlin root to rewrite and relocate")
    parser.add_argument("--native-root", type=Path, required=True, help="JNI native source root to rewrite")
    parser.add_argument("--extra-java-root", type=Path, action="append", default=[], help="Additional Java/Kotlin root to rewrite")
    parser.add_argument("--extra-native-root", type=Path, action="append", default=[], help="Additional native source root to rewrite and verify")
    parser.add_argument("--from-package", required=True)
    parser.add_argument("--to-package", required=True)
    args = parser.parse_args()

    if not re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*(?:\.[A-Za-z_$][A-Za-z0-9_$]*)+", args.from_package):
        parser.error("--from-package must be a qualified Java package")
    if not re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*(?:\.[A-Za-z_$][A-Za-z0-9_$]*)+", args.to_package):
        parser.error("--to-package must be a qualified Java package")
    extra_native_roots = args.extra_native_root
    roots = [args.java_root, *args.extra_java_root, *extra_native_roots, args.native_root]
    missing = [str(root) for root in roots if not root.is_dir()]
    if missing:
        raise SystemExit("Required source root(s) missing: " + ", ".join(missing))

    changed = 0
    java_roots = [args.java_root, *args.extra_java_root]
    source_roots = [*java_roots, *extra_native_roots, args.native_root]
    for root in source_roots:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SOURCE_EXTENSIONS:
                continue
            try:
                original = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            updated = rewrite_text(original, args.from_package, args.to_package)
            if updated != original:
                path.write_text(updated, encoding="utf-8")
                changed += 1

    # Move source trees whose package paths start with org/libsdl/app. Doing
    # this after rewriting contents keeps Java package declarations aligned.
    old_path = package_path(args.from_package)
    new_path = package_path(args.to_package)
    moved = 0
    old_parts = old_path.split("/")
    new_parts = new_path.split("/")
    for root in java_roots:
        sdl_parent = root.joinpath(*old_parts[:-1])
        if not sdl_parent.is_dir():
            continue
        for old_dir in sorted((p for p in sdl_parent.iterdir() if p.is_dir() and p.name.startswith(old_parts[-1])), key=lambda p: p.name):
            mapped_last = new_parts[-1] + old_dir.name[len(old_parts[-1]):]
            destination = root.joinpath(*new_parts[:-1], mapped_last)
            if destination.exists():
                raise SystemExit(f"Refusing to overwrite relocated SDL package directory: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old_dir), str(destination))
            moved += 1

    leftovers: list[str] = []
    old_forms = (
        args.from_package,
        old_path,
        "Java_" + args.from_package.replace(".", "_"),
        args.from_package.replace(".", "_"),
    )
    for root in source_roots:
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in SOURCE_EXTENSIONS:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if any(token in text for token in old_forms):
                leftovers.append(str(path))
    if leftovers:
        raise SystemExit("Old SDL Java/JNI namespace remains in: " + ", ".join(leftovers[:12]))

    # Verify at least one target package declaration/reference exists in the
    # imported Java sources; a successful no-op would conceal upstream drift.
    target_forms = (args.to_package, new_path)
    found = False
    for root in java_roots:
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.lower() in {".java", ".kt"}:
                text = path.read_text(encoding="utf-8", errors="replace")
                if any(token in text for token in target_forms):
                    found = True
                    break
        if found:
            break
    if not found:
        raise SystemExit(f"No Java/Kotlin source was relocated from {args.from_package}; upstream layout changed.")

    print(f"SDL Java/JNI package relocated: {args.from_package} -> {args.to_package}; {changed} source file(s) patched, {moved} package directory(ies) moved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
