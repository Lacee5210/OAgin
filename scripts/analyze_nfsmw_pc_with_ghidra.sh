#!/usr/bin/env bash
# Analyse the two developer-only PE references needed by the PC static recompiler.
# Original PE bytes and Ghidra projects/logs stay in the private runner cache.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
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
D3DX_DLL="$(printenv OAGIN_NFSMW_PC_D3DX_DLL || true)"
[[ -n "$D3DX_DLL" ]] || D3DX_DLL="$(find_input d3dx9_26.dll)"
for required in "$SPEED_EXE" "$D3DX_DLL"; do
  [[ -n "$required" && -f "$required" ]] || {
    echo "ERROR: Speed.exe and d3dx9_26.dll developer references must be restored before Ghidra analysis." >&2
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

INPUT_KEY="$(sha256sum "$SPEED_EXE" "$D3DX_DLL" | sha256sum | awk '{print $1}')"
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

if [[ -s "$STAMP" && "$(cat "$STAMP")" == "$INPUT_KEY" ]] && [[ "$(SUMMARY_COUNT)" -ge 2 ]]; then
  echo "PASS: matching Ghidra analysis cache reused."
else
  mkdir -p "$REPORT_DIR"
  rm -f "$REPORT_DIR"/summary_*.json
  : > "$LOG"
  if ! analyze_one speed "$SPEED_EXE"; then
    echo "ERROR: Ghidra failed to analyse the Speed.exe developer reference. Private log: $LOG" >&2
    exit 2
  fi
  if ! analyze_one d3dx "$D3DX_DLL"; then
    echo "ERROR: Ghidra failed to analyse the d3dx9_26.dll developer reference. Private log: $LOG" >&2
    exit 2
  fi
  [[ "$(SUMMARY_COUNT)" -ge 2 ]] || {
    echo "ERROR: Ghidra did not export both PE32 module summaries. Private log: $LOG" >&2
    exit 2
  }
  printf '%s\n' "$INPUT_KEY" > "$STAMP"
  echo "PASS: Ghidra analysed Speed.exe and d3dx9_26.dll; no LAN server module is required."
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
echo "Private Ghidra project root: $PROJECTS"
