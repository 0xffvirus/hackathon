#!/usr/bin/env bash
# Put the demo in a known-good state for a recording or a live run.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/reset-demo.sh [--live] [--keep-answers] [--run-dir DIR] [--voice-out FILE] [-h|--help]

  1. uv run recon plant          fresh practice set (20 lines, 7 planted errors, seed 7)
  2. uv run recon run --offline  match -> agent -> verify -> score -> report
  3. uv run recon ask            voice page with every open question
Then prints the evidence.html path, the score and the voice URL.

  --live           use Claude instead of the offline policy (needs ANTHROPIC_API_KEY in demo/.env)
  --keep-answers   skip 'plant': keep this data set and its rules.json, approvals.csv and answers.json,
                   so a fee rule learned from an approved voice answer still applies (the loop-back
                   shot). Without it, 'plant' clears them. Answers held in n8n are never touched here.
  --run-dir DIR    run directory (default demo/data/run)
  --voice-out FILE voice page to write (default demo/voice/index.html)
EOF
}

LIVE=0 KEEP=0 RUN_DIR='' VOICE_OUT=''
while (($#)); do
  case $1 in
    --live) LIVE=1 ;;
    --keep-answers) KEEP=1 ;;
    --run-dir) RUN_DIR=$(realpath -m "${2:?--run-dir needs a path}"); shift ;;
    --voice-out) VOICE_OUT=$(realpath -m "${2:?--voice-out needs a path}"); shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

load_env || true
command -v uv >/dev/null || die "uv not installed"
RUN="${RUN_DIR:-$DEMO/data/run}"
G=()
[[ -n $RUN_DIR ]] && G=(--run-dir "$RUN_DIR")
A=()
[[ -n $VOICE_OUT ]] && A=(--out "$VOICE_OUT")
recon() { (cd "$DEMO" && uv run --quiet recon "$@"); }

printf '%sWafy reset%s  %s\n' "$C_BOLD" "$C_0" "$RUN"

section "1. Data"
if ((KEEP)); then
  [[ -f $RUN/bank.csv && -f $RUN/books.csv ]] || die "--keep-answers needs an existing run in $RUN; run without it first"
  kept=$(cd "$RUN" && ls rules.json approvals.csv answers.json 2>/dev/null | paste -sd ' ' - || true)
  info "keeping the data set and ${kept:-no rules, approvals or answers yet}"
else
  recon "${G[@]}" plant | sed 's/^/        /'
  pass "practice set planted"
fi

section "2. Run"
MODE=(--offline)
if ((LIVE)); then
  [[ -n $ANTHROPIC_API_KEY ]] || die "--live needs ANTHROPIC_API_KEY in demo/.env (or drop --live for the offline policy)"
  MODE=()
  info "live: Claude proposes (key $(mask "$ANTHROPIC_API_KEY"))"
fi
if recon "${G[@]}" run "${MODE[@]}" | sed 's/^/        /'; then pass "recon run ${MODE[*]:-(live)}"
else fail "recon run failed; see the output above"; summary; exit 1; fi

section "3. Voice page"
recon "${G[@]}" ask "${A[@]}" | sed 's/^/        /'
pass "voice page written: ${VOICE_OUT:-$DEMO/voice/index.html}"

section "Ready"
if [[ -f $RUN/score.json ]]; then
  python3 - "$RUN/score.json" <<'EOF'
import json, sys
s = json.load(open(sys.argv[1]))
print(f"  Score           caught {s.get('caught')} of {s.get('errors_planted')} planted errors, "
      f"missed {s.get('missed')}, false alarms {s.get('false_alarms')}")
EOF
fi
printf '  Evidence        file://%s\n' "$RUN/evidence.html"
host=$(ts_host)
if [[ -n $VOICE_OUT ]]; then printf '  Voice page      file://%s\n' "$VOICE_OUT"
elif [[ -n $host ]]; then printf '  Voice page      https://%s:%s/   (tailnet only)\n' "$host" "$SERVE_PORT"
else printf '  Voice page      http://127.0.0.1:%s/   (tailscale is down; the microphone needs HTTPS)\n' "$VOICE_PORT"; fi
if [[ -n $N8N_SECRET && -n $N8N_BASE_URL ]]; then
  body=$(curl -s -m "$CURL_TIMEOUT" -H @<(printf 'X-Recon-Secret: %s\n' "$N8N_SECRET") "$N8N_BASE_URL/webhook/recon/answers" 2>/dev/null || true)
  pending=$(python3 -c 'import json,sys
try: print(sum(1 for a in json.loads(sys.argv[1]).get("answers",[]) if a.get("status")=="pending"))
except Exception: print("")' "$body" 2>/dev/null || true)
  if [[ -n $pending && $pending != 0 ]]; then
    warn "$pending voice answer(s) still pending in n8n from earlier calls; clear them first: cd demo && uv run recon approve --answers-only"
  fi
fi
summary
((N_FAIL == 0))
