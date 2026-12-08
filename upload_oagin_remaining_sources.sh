#!/usr/bin/env bash
set -Eeuo pipefail

# OAgin: upload the remaining local project files to the existing GitHub repository.
# Run from the ROOT of the complete OAgin source tree.
# Requires: git, git-lfs, gh (GitHub CLI), rsync.

REPO="Lacee5210/OAgin"
BRANCH="main"
COMMIT_MESSAGE="Upload remaining OAgin project sources"

fail() { printf '\n[HIBA] %s\n' "$*" >&2; exit 1; }
info() { printf '\n[OAgin feltöltés] %s\n' "$*"; }

PROJECT_ROOT="$(pwd -P)"
[[ -f "$PROJECT_ROOT/settings.gradle" || -f "$PROJECT_ROOT/settings.gradle.kts" ]] || fail "Nem a projekt gyökerében futtatod: settings.gradle nem található."
[[ -d "$PROJECT_ROOT/app" ]] || fail "Az app/ könyvtár nem található."

for cmd in git git-lfs gh rsync find; do
  command -v "$cmd" >/dev/null 2>&1 || fail "Hiányzó parancs: $cmd"
done

git lfs version >/dev/null 2>&1 || fail "Git LFS nem működik. Telepítés: sudo pacman -S git-lfs"
gh auth status >/dev/null 2>&1 || fail "Nincs GitHub-bejelentkezés. Futtasd: gh auth login"

info "GitHub-hitelesítés beállítása..."
gh auth setup-git
git lfs install --skip-repo >/dev/null

TMP_ROOT="$(mktemp -d -t oagin-upload.XXXXXX)"
trap 'rm -rf "$TMP_ROOT"' EXIT
CLONE_DIR="$TMP_ROOT/OAgin"

info "A meglévő GitHub repository klónozása..."
gh repo clone "$REPO" "$CLONE_DIR" -- --branch "$BRANCH" || fail "A repository klónozása sikertelen."

# Biztonsági kizárások: buildkimenetek, helyi beállítások és hitelesítő adatok.
# A forrásarchívumokat és a natív motorforrásokat szándékosan megtartja.
EXCLUDES=(
  --exclude='/.git/'
  --exclude='/.gradle/' --exclude='**/.gradle/'
  --exclude='**/build/' --exclude='**/.cxx/' --exclude='**/.externalNativeBuild/'
  --exclude='/.idea/' --exclude='**/.idea/'
  --exclude='/local.properties' --exclude='**/local.properties'
  --exclude='*.jks' --exclude='*.keystore' --exclude='*.p12' --exclude='*.pfx'
  --exclude='**/secrets.properties' --exclude='**/keystore.properties'
  --exclude='**/.env' --exclude='**/.env.*'
  --exclude='**/id_rsa' --exclude='**/id_ed25519'
  --exclude='**/credentials.json'
)

info "A helyi projekt fájljainak átmásolása..."
# Nincs --delete: a távoli, helyben nem létező fájlokat nem törli.
rsync -a "${EXCLUDES[@]}" "$PROJECT_ROOT/" "$CLONE_DIR/"

cd "$CLONE_DIR"

info "90 MiB-nál nagyobb fájlok Git LFS-be állítása..."
while IFS= read -r -d '' file; do
  rel="${file#./}"
  git lfs track "$rel" >/dev/null
  printf '  LFS: %s\n' "$rel"
done < <(find . -type f -not -path './.git/*' -size +90M -print0)

git add -A
if git diff --cached --quiet; then
  info "Nincs új vagy módosult fájl; a repository már naprakésznek tűnik."
  exit 0
fi

info "Feltöltés előtti változások:"
git status --short
git diff --cached --stat

printf '\nA változtatások a %s repository %s ágára kerülnek.\n' "$REPO" "$BRANCH"
read -r -p "Folytatható a commit és a feltöltés? [y/N] " answer
case "$answer" in
  y|Y|yes|YES|i|I|igen|IGEN) ;;
  *) info "Megszakítva; a GitHub repository nem változott."; exit 0 ;;
esac

GH_LOGIN="$(gh api user --jq .login)"
GH_ID="$(gh api user --jq .id)"
git -c user.name="$GH_LOGIN" \
    -c user.email="${GH_ID}+${GH_LOGIN}@users.noreply.github.com" \
    commit -m "$COMMIT_MESSAGE" || fail "A commit nem sikerült."

info "Feltöltés a GitHubra..."
git push origin "$BRANCH" || fail "A push sikertelen. Ellenőrizd a Git hibaüzenetét."

info "Sikeres feltöltés."
printf 'Repository: https://github.com/%s\n' "$REPO"
printf 'Ág: %s\n' "$BRANCH"
printf 'Commit: '; git rev-parse --short HEAD
