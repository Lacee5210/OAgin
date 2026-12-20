#!/usr/bin/env bash
# Run Ghidra headless over the freshly built DOOM 3 BFG ARM64 shared library.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$BASH_SOURCE")/.." && pwd)"
BINARY=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --binary)
      [[ $# -ge 2 ]] || { echo "--binary requires a path" >&2; exit 2; }
      BINARY="$2"
      shift 2
      ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
[[ -s "$BINARY" ]] || { echo "Ghidra audit input is missing: $BINARY" >&2; exit 2; }

ANALYZE="$(printenv GHIDRA_ANALYZE_HEADLESS || true)"
GHIDRA_DIR="$(printenv GHIDRA_HOME || true)"
if [[ -z "$ANALYZE" && -n "$GHIDRA_DIR" ]]; then
  for candidate in "$GHIDRA_DIR/support/analyzeHeadless" "$GHIDRA_DIR/analyzeHeadless"; do
    [[ -x "$candidate" ]] && { ANALYZE="$candidate"; break; }
  done
fi
if [[ -z "$ANALYZE" ]]; then ANALYZE="$(command -v analyzeHeadless || true)"; fi
if [[ -z "$ANALYZE" ]]; then
  for root in /opt /usr/local /usr/share "$HOME"; do
    [[ -d "$root" ]] || continue
    candidate="$(find "$root" -maxdepth 7 -type f -name analyzeHeadless -perm -u+x -print -quit 2>/dev/null || true)"
    if [[ -n "$candidate" ]]; then ANALYZE="$candidate"; break; fi
  done
fi
[[ -n "$ANALYZE" && -x "$ANALYZE" ]] || {
  echo "Ghidra headless executable not found. Set GHIDRA_HOME or GHIDRA_ANALYZE_HEADLESS." >&2
  exit 2
}

AUDIT_ROOT="$ROOT/.cache/ghidra-doom3bfg"
mkdir -p "$AUDIT_ROOT"
PROJECT_DIR="$(mktemp -d "$AUDIT_ROOT/project.XXXXXX")"
REPORT="$AUDIT_ROOT/$(basename "$BINARY").ghidra-report.txt"
trap 'rm -rf "$PROJECT_DIR"' EXIT

echo "Ghidra executable: $ANALYZE"
echo "Input binary: $BINARY"
echo "Ghidra report: $REPORT"
"$ANALYZE" "$PROJECT_DIR" OaginBfgSdlAudit \
  -import "$BINARY" \
  -scriptPath "$ROOT/scripts/ghidra" \
  -postScript OaginBfgSdlAudit.java "$REPORT" \
  -deleteProject

[[ -s "$REPORT" ]] || { echo "Ghidra audit did not create its report." >&2; exit 3; }
grep -q '^AUDIT_COMPLETE=true$' "$REPORT" || {
  echo "Ghidra audit report is incomplete." >&2
  exit 3
}
cat "$REPORT"
