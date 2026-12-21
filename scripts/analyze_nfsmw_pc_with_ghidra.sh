#!/usr/bin/env bash
# Analyse Speed.exe, the tracked d3d9.dll Mod Loader proxy and dinput8.dll
# input/graphics proxy, plus the optional separate d3dx9_26.dll developer input.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
D3D9_GIT_BLOB="048bf53b756968ce0fda8352fdb304b133fc326b"
D3D9_SIZE=86016
DINPUT8_GIT_BLOB="484d558f7be31ae0bbac91c61e8ee533487d6752"
DINPUT8_SIZE=2208256
RUNNER_ROOT="$(printenv RUNNER_WORKSPACE || true)"
[[ -n "$RUNNER_ROOT" ]] || RUNNER_ROOT="$HOME"
CACHE_ROOT="$(printenv OAGIN_PRIVATE_ENGINE_CACHE_ROOT || true)"
[[ -n "$CACHE_ROOT" ]] || CACHE_ROOT="$RUNNER_ROOT/oagin-private-engine-cache"
INPUT_ROOT="$(printenv OAGIN_NFSMW_PC_INPUT_DIR || true)"
[[ -n "$INPUT_ROOT" ]] || INPUT_ROOT="$RUNNER_ROOT/oagin-private-game-data/nfsmw-pc-reverse-repo"
MARKER="$INPUT_ROOT/.oagin-private-inputs.json"

find_input() {
  local name="$1"
  find "$INPUT_ROOT" -maxdepth 5 -type f -iname "$name" -print -quit 2>/dev/null || true
}

SPEED_EXE="$(printenv OAGIN_NFSMW_PC_SPEED_EXE || true)"
[[ -n "$SPEED_EXE" ]] || SPEED_EXE="$(find_input speed.exe)"
[[ -n "$SPEED_EXE" && -f "$SPEED_EXE" ]] || {
  echo "ERROR: restored PC speed.exe is missing from $INPUT_ROOT." >&2
  exit 2
}

D3D9_DLL="$(printenv OAGIN_NFSMW_PC_D3D9_DLL || true)"
[[ -n "$D3D9_DLL" ]] || D3D9_DLL="$INPUT_ROOT/d3d9.dll"
[[ -s "$D3D9_DLL" ]] || {
  echo "ERROR: the tracked NFSMW d3d9.dll Mod Loader proxy is missing." >&2
  exit 2
}
DINPUT8_DLL="$(printenv OAGIN_NFSMW_PC_DINPUT8_DLL || true)"
[[ -n "$DINPUT8_DLL" ]] || DINPUT8_DLL="$INPUT_ROOT/dinput8.dll"
[[ -s "$DINPUT8_DLL" ]] || {
  echo "ERROR: the tracked NFSMW dinput8.dll input/graphics proxy is missing." >&2
  exit 2
}
[[ -s "$MARKER" ]] || {
  echo "ERROR: the NFSMW v2 private input marker is missing: $MARKER" >&2
  exit 2
}
python3 - "$MARKER" "$SPEED_EXE" "$D3D9_DLL" "$DINPUT8_DLL" <<'PY'
import hashlib, json, pathlib, struct, sys
marker = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
exe = pathlib.Path(sys.argv[2])
d3d9 = pathlib.Path(sys.argv[3])
dinput8 = pathlib.Path(sys.argv[4])
def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
speed_sha = sha256(exe)
if marker.get("sourceRepository") != "Lacee5210/Reverse_enginering":
    raise SystemExit("NFSMW private input marker has the wrong repository identity.")
if marker.get("sourceManifestFormat") != "ReverseEngineeringChunkUpload v2":
    raise SystemExit("NFSMW private input marker does not describe the TXT v2 file manifest.")
if marker.get("speedExeSha256") != speed_sha or speed_sha != "80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c":
    raise SystemExit("Restored speed.exe SHA-256 differs from the supported game input.")
if marker.get("d3d9DllPath") != "d3d9.dll" or marker.get("d3d9DllSizeBytes") != d3d9.stat().st_size:
    raise SystemExit("Tracked d3d9.dll path/size differs from the private restore marker.")
if marker.get("d3d9DllGitBlobSha") != "048bf53b756968ce0fda8352fdb304b133fc326b" or d3d9.stat().st_size != 86016:
    raise SystemExit("Tracked d3d9.dll does not match the reviewed private game build.")
if marker.get("d3d9DllSha256") != sha256(d3d9):
    raise SystemExit("Tracked d3d9.dll SHA-256 differs from the private restore marker.")
if marker.get("d3d9DllArchitecture") != "PE32/I386":
    raise SystemExit("Tracked d3d9.dll is not recorded as PE32/I386.")
data = d3d9.read_bytes()[:4096]
if len(data) < 0x40 or data[:2] != b"MZ":
    raise SystemExit("d3d9.dll does not have a DOS/PE header.")
offset = struct.unpack_from("<I", data, 0x3c)[0]
if offset + 26 > len(data) or data[offset:offset+4] != b"PE\0\0":
    raise SystemExit("d3d9.dll PE header is truncated.")
machine = struct.unpack_from("<H", data, offset + 4)[0]
characteristics = struct.unpack_from("<H", data, offset + 22)[0]
magic = struct.unpack_from("<H", data, offset + 24)[0]
if (machine, magic) != (0x014c, 0x010b) or not (characteristics & 0x2000):
    raise SystemExit("d3d9.dll must be an x86 PE32 DLL.")
dinput8_bytes = dinput8.read_bytes()
dinput8_sha = hashlib.sha256(dinput8_bytes).hexdigest()
if marker.get("dinput8DllPath") != "dinput8.dll" or marker.get("dinput8DllGitBlobSha") != "484d558f7be31ae0bbac91c61e8ee533487d6752" or marker.get("dinput8DllSizeBytes") != 2208256:
    raise SystemExit("Tracked dinput8.dll does not match the reviewed PC game build.")
if marker.get("dinput8DllSha256") != dinput8_sha or marker.get("dinput8DllArchitecture") != "PE32/I386":
    raise SystemExit("Tracked dinput8.dll SHA-256/architecture differs from the private restore marker.")
if len(dinput8_bytes) < 0x40 or dinput8_bytes[:2] != b"MZ":
    raise SystemExit("dinput8.dll does not have a DOS/PE header.")
dinput8_offset = struct.unpack_from("<I", dinput8_bytes, 0x3c)[0]
if dinput8_offset + 26 > len(dinput8_bytes) or dinput8_bytes[dinput8_offset:dinput8_offset+4] != b"PE\0\0":
    raise SystemExit("dinput8.dll PE header is truncated.")
dinput8_machine = struct.unpack_from("<H", dinput8_bytes, dinput8_offset + 4)[0]
dinput8_characteristics = struct.unpack_from("<H", dinput8_bytes, dinput8_offset + 22)[0]
dinput8_magic = struct.unpack_from("<H", dinput8_bytes, dinput8_offset + 24)[0]
if (dinput8_machine, dinput8_magic) != (0x014c, 0x010b) or not (dinput8_characteristics & 0x2000):
    raise SystemExit("dinput8.dll must be an x86 PE32 DLL.")
if not isinstance(marker.get("soundBankCount"), int) or marker["soundBankCount"] < 1:
    raise SystemExit("No restored EA AEMS sound banks are recorded in the private input marker.")
print("Speed.exe SHA-256: " + speed_sha)
print("D3D9 proxy SHA-256: " + sha256(d3d9))
print("DINPUT8 proxy SHA-256: " + dinput8_sha)
PY

D3DX_DLL="$(printenv OAGIN_NFSMW_PC_D3DX_DLL || true)"
[[ -n "$D3DX_DLL" ]] || D3DX_DLL="$(find_input d3dx9_26.dll)"
if [[ -n "$D3DX_DLL" && -f "$D3DX_DLL" ]]; then
  python3 - "$D3DX_DLL" "$MARKER" <<'PY'
import hashlib, pathlib, struct, sys, json
data = pathlib.Path(sys.argv[1]).read_bytes()[:4096]
if len(data) < 0x40 or data[:2] != b"MZ":
    raise SystemExit("d3dx9_26.dll does not have a DOS/PE header.")
offset = struct.unpack_from("<I", data, 0x3c)[0]
if offset + 26 > len(data) or data[offset:offset+4] != b"PE\0\0":
    raise SystemExit("d3dx9_26.dll PE header is truncated.")
machine = struct.unpack_from("<H", data, offset + 4)[0]
characteristics = struct.unpack_from("<H", data, offset + 22)[0]
magic = struct.unpack_from("<H", data, offset + 24)[0]
if (machine, magic) != (0x014c, 0x010b) or not (characteristics & 0x2000):
    raise SystemExit("d3dx9_26.dll must be an x86 PE32 DLL.")
marker = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
digest = hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest()
if marker.get("d3dx9_26DllSha256") != digest:
    raise SystemExit("d3dx9_26.dll SHA-256 differs from the private input marker.")
PY
else
  D3DX_DLL=""
  echo "INFO: no d3dx9_26.dll is present in the current repository upload; continuing with the Speed.exe + d3d9.dll + dinput8.dll Ghidra baseline."
fi

ANALYZE_HEADLESS="$(printenv GHIDRA_ANALYZE_HEADLESS || true)"
if [[ -z "$ANALYZE_HEADLESS" ]] && command -v analyzeHeadless >/dev/null 2>&1; then
  ANALYZE_HEADLESS="$(command -v analyzeHeadless)"
fi
GHIDRA_HOME_VALUE="$(printenv GHIDRA_HOME || true)"
if [[ -z "$ANALYZE_HEADLESS" && -n "$GHIDRA_HOME_VALUE" && -x "$GHIDRA_HOME_VALUE/support/analyzeHeadless" ]]; then
  ANALYZE_HEADLESS="$GHIDRA_HOME_VALUE/support/analyzeHeadless"
fi
if [[ -z "$ANALYZE_HEADLESS" ]]; then
  for candidate in "$HOME"/ghidra_*/support/analyzeHeadless /opt/ghidra*/support/analyzeHeadless /usr/local/ghidra*/support/analyzeHeadless /usr/share/ghidra/support/analyzeHeadless; do
    if [[ -x "$candidate" ]]; then ANALYZE_HEADLESS="$candidate"; break; fi
  done
fi
[[ -n "$ANALYZE_HEADLESS" && -x "$ANALYZE_HEADLESS" ]] || {
  echo "ERROR: Ghidra analyzeHeadless was not found or is not executable." >&2
  exit 2
}

GHIDRA_ROOT="$CACHE_ROOT/nfsmw-pc/ghidra"
PROJECTS="$GHIDRA_ROOT/projects"
REPORTS="$GHIDRA_ROOT/reports"
mkdir -p "$PROJECTS" "$REPORTS"

SPEED_SHA="$(sha256sum "$SPEED_EXE" | awk '{print tolower($1)}')"
D3D9_SHA="$(sha256sum "$D3D9_DLL" | awk '{print tolower($1)}')"
DINPUT8_SHA="$(sha256sum "$DINPUT8_DLL" | awk '{print tolower($1)}')"
if [[ -n "$D3DX_DLL" ]]; then
  D3DX_SHA="$(sha256sum "$D3DX_DLL" | awk '{print tolower($1)}')"
  INPUT_KEY="$(printf '%s\n%s\n%s\n%s\n' "$SPEED_SHA" "$D3D9_SHA" "$DINPUT8_SHA" "$D3DX_SHA" | sha256sum | awk '{print $1}')"
  EXPECTED_SUMMARIES=4
else
  D3DX_SHA="missing"
  INPUT_KEY="$(printf '%s\n%s\n%s\n%s\n' "$SPEED_SHA" "$D3D9_SHA" "$DINPUT8_SHA" "missing-d3dx9_26.dll" | sha256sum | awk '{print $1}')"
  EXPECTED_SUMMARIES=3
fi
PROJECT_KEY="$(printf '%s' "$INPUT_KEY" | cut -c1-16)"
REPORT_DIR="$REPORTS/$INPUT_KEY"
STAMP="$GHIDRA_ROOT/analysis-$INPUT_KEY.sha256"
LOG="$GHIDRA_ROOT/analysis-$INPUT_KEY.log"
SUMMARY_COUNT() {
  find "$REPORT_DIR" -maxdepth 1 -type f -name 'summary_*.json' | wc -l
}

analyze_one() {
  local module="$1"
  local input="$2"
  local project="NFSMW_"$module"_"$PROJECT_KEY
  rm -f "$PROJECTS/$project.gpr"
  rm -rf "$PROJECTS/$project.rep"
  echo "Starting private Ghidra analysis for module class: $module"
  "$ANALYZE_HEADLESS" "$PROJECTS" "$project" \
    -import "$input" \
    -analysisTimeoutPerFile 1800 \
    -scriptPath "$ROOT/scripts/ghidra" \
    -postScript ExportNfsmwProgramSummary.py "$REPORT_DIR" \
    >>"$LOG" 2>&1
}

if [[ -s "$STAMP" && "$(cat "$STAMP")" == "$INPUT_KEY" ]] && [[ "$(SUMMARY_COUNT)" -ge "$EXPECTED_SUMMARIES" ]]; then
  echo "PASS: matching Ghidra analysis cache reused."
else
  mkdir -p "$REPORT_DIR"
  rm -f "$REPORT_DIR"/summary_*.json
  : > "$LOG"
  if ! analyze_one speed "$SPEED_EXE"; then
    echo "ERROR: Ghidra failed to analyse the Speed.exe executable. Private log: $LOG" >&2
    exit 2
  fi
  if ! analyze_one d3d9 "$D3D9_DLL"; then
    echo "ERROR: Ghidra failed to analyse the tracked d3d9.dll Mod Loader proxy. Private log: $LOG" >&2
    exit 2
  fi
  if ! analyze_one dinput8 "$DINPUT8_DLL"; then
    echo "ERROR: Ghidra failed to analyse the tracked dinput8.dll proxy. Private log: $LOG" >&2
    exit 2
  fi
  if [[ -n "$D3DX_DLL" ]]; then
    if ! analyze_one d3dx "$D3DX_DLL"; then
      echo "ERROR: Ghidra failed to analyse the d3dx9_26.dll developer reference. Private log: $LOG" >&2
      exit 2
    fi
  fi
  [[ "$(SUMMARY_COUNT)" -ge "$EXPECTED_SUMMARIES" ]] || {
    echo "ERROR: Ghidra did not export all expected PE32 module summaries. Private log: $LOG" >&2
    exit 2
  }
  printf '%s\n' "$INPUT_KEY" > "$STAMP"
  if [[ -n "$D3DX_DLL" ]]; then
    echo "PASS: Ghidra analysed Speed.exe, d3d9.dll, dinput8.dll and d3dx9_26.dll."
  else
    echo "PASS: Ghidra analysed Speed.exe, d3d9.dll and dinput8.dll; D3DX-specific analysis remains blocked until its separate input is supplied."
  fi
fi

REPORT_SHA256="$(
  find "$REPORT_DIR" -maxdepth 1 -type f -name 'summary_*.json' -print0 |
  sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}'
)"
[[ "$REPORT_SHA256" =~ ^[0-9a-f]{64}$ ]] || {
  echo "ERROR: Ghidra summary inventory could not be hashed." >&2
  exit 2
}
ENV_PATH="$(printenv GITHUB_ENV || true)"
if [[ -n "$ENV_PATH" ]]; then
  printf 'OAGIN_NFSMW_GHIDRA_REPORT_SHA256=%s\n' "$REPORT_SHA256" >> "$ENV_PATH"
fi
echo "Ghidra summary SHA-256: $REPORT_SHA256"
echo "Speed.exe SHA-256: $SPEED_SHA"
echo "D3D9 proxy input: $D3D9_SHA"
echo "DINPUT8 proxy input: $DINPUT8_SHA"
echo "D3DX input: $D3DX_SHA"
echo "Private Ghidra project root: $PROJECTS"
