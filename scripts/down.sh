#!/usr/bin/env bash
# Turn off what scripts/up.sh started, and nothing else.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/down.sh [--keep-n8n] [--dry-run] [-h|--help]

Turns off only what scripts/up.sh started (recorded in scripts/.run/):
  funnel :$FUNNEL_PORT ($SUBMIT_PATH), serve :$SERVE_PORT, the voice server (by its pid file),
  and n8n (docker stop; the container and its waiting answers are kept).
Pieces that were already running before up.sh are left alone, with the command to stop them yourself.

  --keep-n8n   leave n8n running
  --dry-run    print what would be turned off; change nothing
EOF
}

DRY=0 KEEP_N8N=0
while (($#)); do
  case $1 in
    --keep-n8n) KEEP_N8N=1 ;;
    --dry-run) DRY=1 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

printf '%sWafy down%s%s\n' "$C_BOLD" "$C_0" "$( ((DRY)) && echo '  (dry run: nothing will change)')"
TS_HOST=$(ts_host)

# ---------------------------------------------------------------- funnel
section "Funnel :$FUNNEL_PORT"
if [[ ! -f $STATE/funnel.started ]]; then
  skip "not started by up.sh; leaving it  (yourself: tailscale funnel --https=$FUNNEL_PORT --set-path=$SUBMIT_PATH off)"
elif ((DRY)); then would "tailscale funnel --https=$FUNNEL_PORT --set-path=$SUBMIT_PATH off"
elif tailscale funnel --https="$FUNNEL_PORT" --set-path="$SUBMIT_PATH" off >/dev/null; then
  rm -f "$STATE/funnel.started"
  if [[ -n $TS_HOST && -n $(ts_serve funnel "$TS_HOST:$FUNNEL_PORT") ]]; then fail "funnel :$FUNNEL_PORT still on; check: tailscale funnel status"
  else pass "funnel off (no public exposure left from up.sh)"; fi
else fail "tailscale funnel off failed; check: tailscale funnel status"; fi

# ---------------------------------------------------------------- serve
section "Serve :$SERVE_PORT"
if [[ ! -f $STATE/serve.started ]]; then
  skip "not started by up.sh; leaving it  (yourself: tailscale serve --https=$SERVE_PORT off)"
elif ((DRY)); then would "tailscale serve --https=$SERVE_PORT off"
elif tailscale serve --https="$SERVE_PORT" off >/dev/null; then
  rm -f "$STATE/serve.started"
  pass "serve :$SERVE_PORT off"
else fail "tailscale serve off failed; check: tailscale serve status"; fi

# ---------------------------------------------------------------- voice server
section "Voice server :$VOICE_PORT"
pidf="$STATE/voice.pid"
if [[ ! -f $pidf ]]; then
  skip "not started by up.sh; leaving it"
else
  pid=$(cat "$pidf")
  cmd=$(tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null || true)
  if [[ ! $pid =~ ^[0-9]+$ || -z $cmd ]]; then
    ((DRY)) && would "remove stale scripts/.run/voice.pid" || rm -f "$pidf"
    skip "pid $pid is not running (stale pid file)"
  elif [[ $cmd != *http.server*"$VOICE_PORT"* ]]; then
    ((DRY)) && would "remove stale scripts/.run/voice.pid" || rm -f "$pidf"
    warn "pid $pid is now another process ($cmd); not killing it"
  elif ((DRY)); then would "kill $pid   ($cmd)"
  else
    kill "$pid" 2>/dev/null || true
    for _ in 1 2 3 4 5; do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
    if kill -0 "$pid" 2>/dev/null; then fail "pid $pid did not stop"
    else rm -f "$pidf"; pass "voice server stopped (pid $pid)"; fi
  fi
fi

# ---------------------------------------------------------------- n8n
section "n8n"
mode=$(cat "$STATE/n8n.started" 2>/dev/null || true)
if [[ -z $mode ]]; then
  skip "not started by up.sh; leaving it  (yourself: demo/n8n/local.sh stop)"
elif ((KEEP_N8N)); then
  skip "--keep-n8n: leaving it running"
elif [[ $mode == started ]]; then
  if ((DRY)); then would "docker stop $N8N_CONTAINER   (keeps the container and its waiting answers)"
  elif docker stop "$N8N_CONTAINER" >/dev/null; then rm -f "$STATE/n8n.started"; pass "n8n stopped (container kept)"
  else fail "docker stop $N8N_CONTAINER failed"; fi
else
  # Created by up.sh, but stopped, not removed: the waiting answers live in the container.
  # To delete it for a clean slate: demo/n8n/local.sh stop
  if ((DRY)); then would "docker stop $N8N_CONTAINER   (keeps the container and its waiting answers)"
  elif docker stop "$N8N_CONTAINER" >/dev/null; then rm -f "$STATE/n8n.started"; pass "n8n stopped (container kept; demo/n8n/local.sh stop deletes it)"
  else fail "docker stop $N8N_CONTAINER failed"; fi
fi

summary
((N_FAIL == 0))
