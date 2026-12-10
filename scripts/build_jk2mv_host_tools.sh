#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE=""
OUTPUT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --source) SOURCE="${2:?missing --source value}"; shift 2 ;;
    --output) OUTPUT="${2:?missing --output value}"; shift 2 ;;
    *) echo "ERROR: unknown argument: $1" >&2; exit 2 ;;
  esac
done
[[ -d "$SOURCE/tools/lcc" && -d "$SOURCE/tools/cpp" && -d "$SOURCE/tools/rcc" && -d "$SOURCE/tools/asm" ]] || {
  echo "ERROR: pinned MVSdk tool source tree is incomplete: $SOURCE" >&2; exit 3;
}
command -v cmake >/dev/null || { echo "ERROR: CMake is required to build native-host MVSdk tools." >&2; exit 4; }
command -v python3 >/dev/null || { echo "ERROR: Python 3 is required to generate the host-tools build project." >&2; exit 4; }
[[ -n "$OUTPUT" ]] || { echo "ERROR: --output is required." >&2; exit 2; }

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/oagin-jk2mv-host-tools.XXXXXX")"
cleanup() { rm -rf "$TMP_DIR"; }
trap cleanup EXIT
rm -rf "$OUTPUT"
mkdir -p "$OUTPUT"

python3 - "$SOURCE" "$TMP_DIR/CMakeLists.txt" "$OUTPUT/bin" <<'PYCM'
from pathlib import Path
import sys

source = Path(sys.argv[1]).resolve()
cmake_file = Path(sys.argv[2])
output = Path(sys.argv[3]).resolve()

def q(path):
    return str(path).replace("\\", "/").replace('"', '\\"').replace(";", "\\;")

groups = {
    "q3lcc": ["tools/lcc/bytecode.c", "tools/lcc/lcc.c"],
    "q3cpp": [
        "tools/cpp/cpp.c", "tools/cpp/eval.c", "tools/cpp/getopt.c",
        "tools/cpp/hideset.c", "tools/cpp/include.c", "tools/cpp/lex.c",
        "tools/cpp/macro.c", "tools/cpp/nlist.c", "tools/cpp/tokens.c",
        "tools/cpp/unix.c",
    ],
    "q3rcc": [
        "tools/rcc/alloc.c", "tools/rcc/bytecode.c", "tools/rcc/decl.c",
        "tools/rcc/error.c", "tools/rcc/expr.c", "tools/rcc/init.c",
        "tools/rcc/input.c", "tools/rcc/list.c", "tools/rcc/null.c",
        "tools/rcc/prof.c", "tools/rcc/simp.c", "tools/rcc/string.c",
        "tools/rcc/symbolic.c", "tools/rcc/tree.c", "tools/rcc/bind.c",
        "tools/rcc/dag.c", "tools/rcc/dagcheck.c", "tools/rcc/enode.c",
        "tools/rcc/event.c", "tools/rcc/gen.c", "tools/rcc/inits.c",
        "tools/rcc/lex.c", "tools/rcc/main.c", "tools/rcc/output.c",
        "tools/rcc/profio.c", "tools/rcc/stmt.c", "tools/rcc/sym.c",
        "tools/rcc/trace.c", "tools/rcc/types.c",
    ],
    "q3asm": ["tools/asm/cmdlib.c", "tools/asm/q3asm.c"],
}
lines = [
    "cmake_minimum_required(VERSION 3.22)",
    "project(OAginJK2MVHostTools LANGUAGES C)",
    "set(CMAKE_C_STANDARD 99)",
    "set(CMAKE_C_STANDARD_REQUIRED ON)",
    f'set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "{q(output)}")',
]
for name, files in groups.items():
    resolved = [source / item for item in files]
    missing = [str(path) for path in resolved if not path.is_file()]
    if missing:
        raise SystemExit("ERROR: MVSdk host-tool source missing: " + ", ".join(missing))
    lines.append("add_executable(" + name + " " + " ".join(f'"{q(path)}"' for path in resolved) + ")")
cmake_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
PYCM

cmake -S "$TMP_DIR" -B "$OUTPUT/cmake-build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$OUTPUT/cmake-build" --config Release --parallel "${OAGIN_HOST_TOOL_JOBS:-2}"

for tool in q3lcc q3cpp q3rcc q3asm; do
  executable="$OUTPUT/bin/$tool"
  if [[ "${OSTYPE:-}" == msys* || "${OSTYPE:-}" == cygwin* ]]; then executable="$executable.exe"; fi
  [[ -s "$executable" ]] || { echo "ERROR: native-host tool was not built: $executable" >&2; exit 5; }
done

echo "PASS: MVSdk QVM tools are compiled for the build host (q3lcc, q3cpp, q3rcc, q3asm)."
echo "Host tools: $OUTPUT/bin"
