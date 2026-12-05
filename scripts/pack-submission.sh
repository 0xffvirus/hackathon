#!/usr/bin/env bash
# Build a clean zip of the repo to share: committed files plus new files git would commit. Never .env, never data/run.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/pack-submission.sh [--no-build] [--worktree] [-o DIR] [-h|--help]

  1. Runs brand/build.py and pitch/build.py if they exist (python: \$PY, else the render venv, else python3).
  2. Takes 'git archive HEAD' plus untracked files that are not git-ignored.
  3. Removes any .env, data/run/, __pycache__, recordings/ and scripts/.run/, then refuses to pack
     if a secret value from demo/.env appears in any file.
  4. Writes dist/wafy-<date>-<commit>.zip and checks its listing again.

  --no-build   skip the brand and pitch builds
  --worktree   take tracked files as they are on disk (uncommitted edits included), not as in HEAD
  -o DIR       output folder (default dist/)
EOF
}

BUILD=1 WORKTREE=0 OUTDIR="$ROOT/dist"
while (($#)); do
  case $1 in
    --no-build) BUILD=0 ;;
    --worktree) WORKTREE=1 ;;
    -o) OUTDIR=$(realpath -m "${2:?-o needs a folder}"); shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done
cd "$ROOT"
load_env || true
printf '%sWafy pack%s\n' "$C_BOLD" "$C_0"

section "Builds"
if ((BUILD)); then
  PYBIN=$(pick_py)
  log=$(mktemp)
  for b in brand/build.py pitch/build.py; do
    if [[ ! -f $b ]]; then skip "$b not there"
    elif "$PYBIN" "$b" >"$log" 2>&1; then pass "$b"
    else warn "$b failed (last lines below); packing the files as they are"; tail -n 5 "$log" | sed 's/^/        /'; fi
  done
  rm -f "$log"
else skip "builds (--no-build)"; fi

section "Files"
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/wafy"
if ((WORKTREE)); then
  git ls-files -z -c | tar --null --ignore-failed-read -T - -cf - 2>/dev/null | tar -xf - -C "$STAGE/wafy"
  info "tracked files as on disk (--worktree)"
elif git rev-parse -q --verify HEAD >/dev/null; then
  git archive --format=tar HEAD | tar -xf - -C "$STAGE/wafy"
  dirty=$(git status --porcelain --untracked-files=no | wc -l)
  ((dirty == 0)) || warn "$dirty tracked file(s) have uncommitted edits that are NOT in the zip (commit, or use --worktree)"
fi
git ls-files -z -o --exclude-standard | tar --null -T - -cf - | tar -xf - -C "$STAGE/wafy"
untracked=$(git ls-files -o --exclude-standard | wc -l)
info "HEAD $(git rev-parse --short HEAD 2>/dev/null || echo none) + $untracked untracked file(s)"

# Belt and braces: drop anything that must never leave the machine, whatever the ignore files say.
removed=$(find "$STAGE/wafy" \( \( -name '.env' -o -name '.env.*' \) ! -name '.env.example' \) -print -o \
  \( -type d \( -path '*/data/run' -o -name '__pycache__' -o -name '.venv' -o -name 'node_modules' -o -path '*/scripts/.run' -o -path '*/recordings' \) \) -print -prune |
  sed "s|^$STAGE/wafy/||")
if [[ -n $removed ]]; then
  find "$STAGE/wafy" \( \( -name '.env' -o -name '.env.*' \) ! -name '.env.example' \) -delete
  find "$STAGE/wafy" -type d \( -path '*/data/run' -o -name '__pycache__' -o -name '.venv' -o -name 'node_modules' -o -path '*/scripts/.run' -o -path '*/recordings' \) -prune -exec rm -rf {} +
  info "left out: $(paste -sd ' ' - <<<"$removed")"
fi
find "$STAGE/wafy" \( -name '*.pyc' -o -name '.DS_Store' \) -delete

section "Secrets"
secrets=()
[[ -n $N8N_SECRET ]] && secrets+=("$N8N_SECRET")
[[ -n $ANTHROPIC_API_KEY ]] && secrets+=("$ANTHROPIC_API_KEY")
if ((${#secrets[@]})); then
  leaks=$(grep -rlsF -f <(printf '%s\n' "${secrets[@]}") "$STAGE/wafy" | sed "s|^$STAGE/wafy/||" || true)
  [[ -z $leaks ]] || die "a secret value from demo/.env is in: $(paste -sd ' ' - <<<"$leaks"). Nothing was packed."
  pass "no secret value from demo/.env in any packed file"
else
  warn "demo/.env has no secrets to scan for"
fi

section "Zip"
mkdir -p "$OUTDIR"
ZIP="$OUTDIR/wafy-$(date '+%Y%m%d-%H%M')-$(git rev-parse --short HEAD 2>/dev/null || echo nohead).zip"
rm -f "$ZIP"
(cd "$STAGE" && zip -qry -X "$ZIP" wafy)
bad=$(unzip -Z1 "$ZIP" | grep -E '(^|/)\.env(\.[^/]*)?$|/data/run/' | grep -vE '\.env\.example$' || true)
if [[ -n $bad ]]; then rm -f "$ZIP"; die "zip listing has files that must not ship: $bad"; fi
pass "${ZIP#"$ROOT"/}: $(unzip -Z1 "$ZIP" | grep -vc '/$') files, $(du -h "$ZIP" | cut -f1)"
summary
