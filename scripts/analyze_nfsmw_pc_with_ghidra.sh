#!/usr/bin/env bash
# Run Ghidra headless analysis on the owner-supplied PC game modules.
# Ghidra projects, decompilation reports and logs stay in the private runner cache.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNNER_ROOT="$(printenv RUNNER_WORKSPACE || true)"
[[ -n "$RUNNER_ROOT" ]] || RUNNER_ROOT="$HOME"
CACHE_ROOT="$(printenv OAGIN_PRIVATE_ENGINE_CACHE_ROOT || true)"
[[ -n "$CACHE_ROOT" ]] || CACHE_ROOT="$RUNNER_ROOT/oagin-private-engine-cache"
INPUT_ROOT="$(printenv OAGIN_NFSMW_PC_INPUT_DIR || true)"
[[ -n "$INPUT_ROOT" ]] || INPUT_ROOT="$RUNNER_ROOT/oagin-private-game-data/nfsmw-pc-reverse-repo"

find_input() {
  local name="$1"
  find "$INPUT_ROOT" -maxdepth 4 -type f -iname "$name" -print -quit 2>/dev/null || true
}

SPEED_EXE="$(printenv OAGIN_NFSMW_PC_SPEED_EXE || true)"
[[ -n "$SPEED_EXE" ]] || SPEED_EXE="$(find_input speed.exe)"
SERVER_DLL="$(printenv OAGIN_NFSMW_PC_SERVER_DLL || true)"
[[ -n "$SERVER_DLL" ]] || SERVER_DLL="$(find_input server.dll)"
D3DX_DLL="$(printenv OAGIN_NFSMW_PC_D3DX_DLL || true)"
[[ -n "$D3DX_DLL" ]] || D3DX_DLL="$(find_input d3dx9_26.dll)"
for required in "$SPEED_EXE" "$SERVER_DLL" "$D3DX_DLL"; do
  [[ -n "$required" && -f "$required" ]] || {
    echo "ERROR: all three verified PC PE32 inputs must be restored before Ghidra analysis." >&2
    exit 2
  }
done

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
if [[ -z "$ANALYZE_HEADLESS" ]]; then
  echo "ERROR: Ghidra analyzeHeadless was not found. Set GHIDRA_HOME or GHIDRA_ANALYZE_HEADLESS on the self-hosted runner." >&2
  exit 2
fi
[[ -x "$ANALYZE_HEADLESS" ]] || {
  echo "ERROR: configured Ghidra headless executable is not executable." >&2
  exit 2
}

GHIDRA_ROOT="$CACHE_ROOT/nfsmw-pc/ghidra"
PROJECTS="$GHIDRA_ROOT/projects"
REPORTS="$GHIDRA_ROOT/reports"
mkdir -p "$PROJECTS" "$REPORTS"

INPUT_KEY="$(
  sha256sum "$SPEED_EXE" "$SERVER_DLL" "$D3DX_DLL" |
  sha256sum | awk '{print $1}'
)"
PROJECT_NAME="NFSMW_PC_${INPUT_KEY:0:20}"
REPORT_DIR="$REPORTS/$INPUT_KEY"
STAMP="$GHIDRA_ROOT/analysis-${INPUT_KEY}.sha256"
LOG="$GHIDRA_ROOT/analysis-${INPUT_KEY}.log"
if [[ -s "$STAMP" && "$(cat "$STAMP")" == "$INPUT_KEY" ]] &&
   compgen -G "$REPORT_DIR/summary_*.json" >/dev/null; then
  echo "PASS: matching Ghidra analysis cache reused."
else
  mkdir -p "$REPORT_DIR"
  # Remove only this deterministic project's stale files after an interrupted analysis.
  rm -f "$PROJECTS/$PROJECT_NAME.gpr"
  rm -rf "$PROJECTS/$PROJECT_NAME.rep"
  if ! "$ANALYZE_HEADLESS" "$PROJECTS" "$PROJECT_NAME" \
      -import "$SPEED_EXE" \
      -import "$SERVER_DLL" \
      -import "$D3DX_DLL" \
      -analysisTimeoutPerFile 1800 \
      -scriptPath "$ROOT/scripts/ghidra" \
      -postScript ExportNfsmwProgramSummary.py "$REPORT_DIR" \
      >"$LOG" 2>&1; then
    echo "ERROR: Ghidra analysis failed. The complete log is retained privately at $LOG." >&2
    exit 2
  fi
  SUMMARY_COUNT="$(find "$REPORT_DIR" -maxdepth 1 -type f -name 'summary_*.json' | wc -l)"
  [[ "$SUMMARY_COUNT" -ge 3 ]] || {
    echo "ERROR: Ghidra completed without exporting summaries for all three PE32 modules. Private log: $LOG" >&2
    exit 2
  }
  printf '%s\n' "$INPUT_KEY" > "$STAMP"
  echo "PASS: Ghidra analysed Speed.exe, server.dll and d3dx9_26.dll; summaries stored in the private runner cache."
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
echo "Private Ghidra project: $PROJECTS/$PROJECT_NAME"
