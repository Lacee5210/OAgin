#!/usr/bin/env python3
"""Prepare the pinned Hammer of Thyrion source snapshot for OAgin's SDL2 Android port.

The imported SDL2 patch is an upstream experimental patch, not a completed Android
port. This script applies it reproducibly and adds OAgin's bounded -basedir override.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

EXPECTED_ARCHIVE_SHA256 = "4fd8f9e632d69df6cd39d7777d4122af7ceec61f2d309b6bad8c2bb8bda2cb71"
STAMP = ".oagin-sdl2-android-prepared"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_basedir_override(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    marker = "/* OAGIN_ANDROID_BASEDIR_OVERRIDE */"
    if marker in text:
        return
    old = '''static int UNIX_GetBasedir (char *argv0, char *dst, size_t dstsize)
{
	char	*tmp;

	if (getcwd(dst, dstsize - 1) == NULL)
		return -1;

	tmp = dst;
	while (*tmp != 0)
		tmp++;
	while (*tmp == 0 && tmp != dst)
	{
		--tmp;
		if (tmp != dst && *tmp == '/')
			*tmp = 0;
	}

	return 0;
}'''
    new = '''static int UNIX_GetBasedir (char *argv0, char *dst, size_t dstsize)
{
	char	*tmp;
	int	arg;

	/* OAGIN_ANDROID_BASEDIR_OVERRIDE */
	/* OAgin passes an absolute, app-private -basedir to keep game assets
	 * separate from the Activity process working directory. */
	for (arg = 1; arg < host_parms->argc - 1; ++arg)
	{
		if (!strcmp(host_parms->argv[arg], "-basedir"))
		{
			const char *base = host_parms->argv[arg + 1];
			struct stat st;
			size_t length = strlen(base);
			if (length == 0 || length >= dstsize || base[0] != '/')
				return -1;
			if (q_strlcpy(dst, base, dstsize) >= dstsize)
				return -1;
			while (length > 1 && dst[length - 1] == '/') dst[--length] = 0;
			if (stat(dst, &st) != 0 || !S_ISDIR(st.st_mode))
				return -1;
			return 0;
		}
	}

	if (getcwd(dst, dstsize - 1) == NULL)
		return -1;

	tmp = dst;
	while (*tmp != 0)
		tmp++;
	while (*tmp == 0 && tmp != dst)
	{
		--tmp;
		if (tmp != dst && *tmp == '/')
			*tmp = 0;
	}

	return 0;
}'''
    if old not in text:
        raise SystemExit("ERROR: expected upstream UNIX_GetBasedir implementation was not found; refusing an unsafe source patch.")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")



def prepare_sdl_entrypoint(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    marker = "#if defined(OAGIN_SDL_ANDROID_ACTIVITY)\nint SDL_main (int argc, char **argv)"
    if marker in text:
        return
    old = "int main (int argc, char **argv)\n{"
    new = marker + "\n#else\nint main (int argc, char **argv)\n#endif\n{"
    if old not in text:
        raise SystemExit("ERROR: expected uHexen2 SDL entrypoint signature was not found.")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="root of extracted uhexen2-master source")
    parser.add_argument("--archive", type=Path, required=True, help="original pinned source ZIP")
    args = parser.parse_args()
    root = args.root.resolve()
    archive = args.archive.resolve()
    required = [root / "patches/sdl2.patch", root / "engine/hexen2/Makefile", root / "engine/hexen2/sys_unix.c", root / "docs/COPYING"]
    if not all(item.is_file() for item in required):
        raise SystemExit("ERROR: uHexen2 source tree is incomplete.")
    actual_hash = sha256(archive)
    if actual_hash != EXPECTED_ARCHIVE_SHA256:
        raise SystemExit(f"ERROR: uHexen2 source archive checksum mismatch: {actual_hash}")

    stamp = root / STAMP
    if not stamp.is_file():
        patch = subprocess.run(
            ["patch", "--batch", "--forward", "-p1", "-i", str(root / "patches/sdl2.patch")],
            cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if patch.returncode != 0:
            sys.stderr.write(patch.stdout)
            raise SystemExit("ERROR: the upstream experimental SDL2 patch did not apply cleanly.")
        prepare_basedir_override(root / "engine/hexen2/sys_unix.c")
        prepare_sdl_entrypoint(root / "engine/hexen2/sys_unix.c")
        stamp.write_text(
            "sourceArchiveSha256=" + actual_hash + "\n"
            "upstreamPatch=patches/sdl2.patch\n"
            "oaginPatch=UNIX_GetBasedir -basedir override; SDL_main Activity entrypoint\n",
            encoding="utf-8",
        )
    else:
        sys_unix = (root / "engine/hexen2/sys_unix.c").read_text(encoding="utf-8")
        sdl_header = (root / "engine/h2shared/sdl_inc.h").read_text(encoding="utf-8")
        if ("OAGIN_ANDROID_BASEDIR_OVERRIDE" not in sys_unix
                or "<SDL2/SDL.h>" not in sdl_header
                or "OAGIN_SDL_ANDROID_ACTIVITY" not in sys_unix
                or "host_parms->argv[arg]" not in sys_unix):
            raise SystemExit("ERROR: prepared uHexen2 source tree does not match its preparation stamp.")

    print("PASS: pinned uHexen2 source checksum verified; upstream SDL2 patch and OAgin -basedir patch are present.")
    print("NOTE: upstream labels patches/sdl2.patch experimental; this is source preparation, not an Android native build attestation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
