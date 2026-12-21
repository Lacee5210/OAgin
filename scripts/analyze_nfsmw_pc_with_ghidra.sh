#!/usr/bin/env bash
# Analyse the restored PC Speed.exe and, when separately supplied, the D3DX9 PE32
# developer reference. A missing D3DX file does not prevent the Speed.exe Ghidra
# baseline; the native static-recomp builder still has a separate hard D3DX gate.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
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
[[ -s "$MARKER" ]] || {
  echo "ERROR: the NFSMW v2 private input marker is missing: $MARKER" >&2
  exit 2
}
python3 - "$MARKER" "$SPEED_EXE" <<'PY'
import hashlib, json, pathlib, sys
marker = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
exe = pathlib.Path(sys.argv[2])
digest = hashlib.sha256(exe.read_bytes()).hexdigest()
if marker.get("sourceRepository") != "Lacee5210/Reverse_enginering":
    raise SystemExit("NFSMW private input marker has the wrong repository identity.")
if marker.get("sourceManifestFormat") != "ReverseEngineeringChunkUpload v2":
    raise SystemExit("NFSMW private input marker does not describe the TXT v2 file manifest.")
if marker.get("speedExeSha256") != digest:
    raise SystemExit("Restored speed.exe SHA-256 differs from the private input marker.")
if digest != "80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c":
    raise SystemExit("Unsupported PC speed.exe build.")
if not isinstance(marker.get("soundBankCount"), int) or marker["soundBankCount"] < 1:
    raise SystemExit("No restored EA AEMS sound banks are recorded in the private input marker.")
print(digest)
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
  echo "INFO: no d3dx9_26.dll is present in the current repository upload; continuing with Speed.exe-only Ghidra baseline."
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
if [[ -n "$D3DX_DLL" ]]; then
  D3DX_SHA="$(sha256sum "$D3DX_DLL" | awk '{print tolower($1)}')"
  INPUT_KEY="$(printf '%s\n%s\n' "$SPEED_SHA" "$D3DX_SHA" | sha256sum | awk '{print $1}')"
  EXPECTED_SUMMARIES=2
else
  D3DX_SHA="missing"
  INPUT_KEY="$(printf '%s\n%s\n' "$SPEED_SHA" "missing-d3dx9_26.dll" | sha256sum | awk '{print $1}')"
  EXPECTED_SUMMARIES=1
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
    echo "ERROR: Ghidra failed to analyse the Speed.exe developer reference. Private log: $LOG" >&2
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
    echo "PASS: Ghidra analysed Speed.exe and d3dx9_26.dll."
  else
    echo "PASS: Ghidra analysed Speed.exe; D3DX-specific analysis remains blocked until its separate input is supplied."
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
echo "D3DX input: $D3DX_SHA"
echo "Private Ghidra project root: $PROJECTS"
