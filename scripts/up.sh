#!/usr/bin/env bash
# Start whatever the demo needs that is not already running. Leaves running pieces alone.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/up.sh [--no-public] [--dry-run] [-h|--help]

Starts, only if not already running:
  1. n8n in Docker on 127.0.0.1:$N8N_PORT     (demo/n8n/local.sh; or 'docker start' of a stopped $N8N_CONTAINER)
  2. the voice page server on 127.0.0.1:$VOICE_PORT (python3 -m http.server, serving demo/voice)
  3. tailscale serve https:$SERVE_PORT -> 127.0.0.1:$VOICE_PORT   (tailnet only; the microphone needs HTTPS)
  4. tailscale funnel https:$FUNNEL_PORT for ONE path: $SUBMIT_PATH
     (public, so ElevenLabs can reach the submit webhook; nothing else is exposed)
Then prints the URLs.

Anything already running is detected and left alone. What this script starts is recorded in
scripts/.run/ so scripts/down.sh turns off only that.

  --no-public   skip the funnel (no public exposure at all)
  --dry-run     detect and print what would be done; change nothing
EOF
}

DRY=0 PUBLIC=1
while (($#)); do
  case $1 in
    --no-public) PUBLIC=0 ;;
    --dry-run) DRY=1 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

load_env || die "demo/.env missing: cp demo/.env.example demo/.env and fill it in"
((DRY)) || mkdir -p "$STATE"
printf '%sWafy up%s%s\n' "$C_BOLD" "$C_0" "$( ((DRY)) && echo '  (dry run: nothing will change)')"

wait_for() { # wait_for SECONDS CMD...
  local n=$1; shift
  for ((i = 0; i < n; i++)); do "$@" && return 0; sleep 1; done
  return 1
}
voice_ok() { [[ $(http_code "http://127.0.0.1:$VOICE_PORT/test.html") == 200 ]]; }

# ---------------------------------------------------------------- 1. n8n
section "n8n"
if ! n8n_is_local; then
  skip "N8N_BASE_URL is not local ($N8N_BASE_URL): nothing to start"
elif n8n_ready; then
  pass "already running on 127.0.0.1:$N8N_PORT; leaving it"
else
  cstate=$(docker inspect -f '{{.State.Status}}' "$N8N_CONTAINER" 2>/dev/null || true)
  busy=$(listen_addrs "$N8N_PORT" | paste -sd ' ' -)
  if [[ $cstate == running ]]; then
    info "container $N8N_CONTAINER is running but not ready yet"
    if ((DRY)); then would "wait up to 90 s for n8n to be ready"
    elif wait_for 90 n8n_ready; then pass "n8n ready"
    else fail "n8n did not become ready (docker logs $N8N_CONTAINER)"; fi
  elif [[ -n $busy ]]; then
    fail "port $N8N_PORT is in use by something else ($busy); not touching it"
  elif [[ -n $cstate ]]; then
    # A stopped container still holds the imported workflow and any waiting answers: start it, do not recreate it.
    if ((DRY)); then would "docker start $N8N_CONTAINER"
    elif docker start "$N8N_CONTAINER" >/dev/null && wait_for 90 n8n_ready; then
      echo started >"$STATE/n8n.started"
      pass "started the existing $N8N_CONTAINER container"
    else fail "could not start $N8N_CONTAINER (docker logs $N8N_CONTAINER)"; fi
  else
    if ((DRY)); then would "demo/n8n/local.sh   (new container, imports and publishes the workflow)"
    elif "$DEMO/n8n/local.sh"; then
      echo created >"$STATE/n8n.started"
      pass "n8n created and the workflow published"
    else fail "demo/n8n/local.sh failed"; fi
  fi
fi

# ---------------------------------------------------------------- 2. voice server
section "Voice page server"
busy=$(listen_addrs "$VOICE_PORT" | paste -sd ' ' -)
if [[ -n $busy ]]; then
  if voice_ok; then
    pass "already serving on $busy; leaving it"
    [[ $busy == 127.0.0.1:* ]] || warn "it listens on $busy, not only 127.0.0.1"
  else
    fail "port $VOICE_PORT is in use by something that is not the voice page; not touching it"
  fi
else
  [[ -f $DEMO/voice/index.html ]] || warn "voice/index.html not built yet (make reset); voice/test.html works meanwhile"
  if ((DRY)); then would "python3 -m http.server $VOICE_PORT --bind 127.0.0.1 -d demo/voice  (pid -> scripts/.run/voice.pid)"
  else
    nohup python3 -m http.server "$VOICE_PORT" --bind 127.0.0.1 -d "$DEMO/voice" >"$STATE/voice.log" 2>&1 &
    echo $! >"$STATE/voice.pid"
    disown || true
    if wait_for 5 voice_ok; then
      pass "voice server started on 127.0.0.1:$VOICE_PORT (pid $(cat "$STATE/voice.pid"))"
    else fail "voice server did not start; see scripts/.run/voice.log"; fi
  fi
fi

# ---------------------------------------------------------------- 3 + 4. tailscale
section "Tailscale"
TS_HOST=$(ts_host)
ts_hint="if it says 'access denied', run once: sudo tailscale set --operator=\$USER"
if [[ -z $TS_HOST ]]; then
  fail "tailscale is not up (tailscale up); skipping serve and funnel"
else
  # 3. tailnet-only HTTPS for the voice page
  want="http://127.0.0.1:$VOICE_PORT"
  have=$(ts_serve proxy "$TS_HOST:$SERVE_PORT" /)
  paths=$(ts_serve paths "$TS_HOST:$SERVE_PORT" | paste -sd ' ' -)
  if [[ $have == "$want" ]]; then
    pass "serve :$SERVE_PORT -> $want already on; leaving it"
  elif [[ -n $paths ]]; then
    fail ":$SERVE_PORT already serves something else ($paths -> ${have:-?}); not changing it"
  elif ((DRY)); then would "tailscale serve --bg --https=$SERVE_PORT $want"
  elif tailscale serve --bg --https="$SERVE_PORT" "$want" >/dev/null; then
    touch "$STATE/serve.started"
    pass "serve :$SERVE_PORT -> $want (tailnet only)"
  else fail "tailscale serve failed; $ts_hint"; fi
  if [[ -n $(ts_serve funnel "$TS_HOST:$SERVE_PORT") ]]; then
    fail ":$SERVE_PORT is on Funnel (public); the voice page should be tailnet only"
  fi

  # 4. public funnel for the one submit path
  want="http://127.0.0.1:$N8N_PORT$SUBMIT_PATH"
  have=$(ts_serve proxy "$TS_HOST:$FUNNEL_PORT" "$SUBMIT_PATH")
  paths=$(ts_serve paths "$TS_HOST:$FUNNEL_PORT" | paste -sd ' ' -)
  funnel=$(ts_serve funnel "$TS_HOST:$FUNNEL_PORT")
  if ((PUBLIC == 0)); then
    if [[ -n $funnel ]]; then info "funnel :$FUNNEL_PORT is on (left as it is; --no-public only means 'do not start it')"
    else skip "funnel (--no-public)"; fi
  elif ! n8n_is_local; then
    skip "funnel not needed: n8n Cloud is already public ($N8N_BASE_URL)"
  elif [[ $have == "$want" && $paths == "$SUBMIT_PATH" && -n $funnel ]]; then
    pass "funnel :$FUNNEL_PORT -> $SUBMIT_PATH already on; leaving it"
  elif [[ -n $paths && $paths != "$SUBMIT_PATH" ]]; then
    fail ":$FUNNEL_PORT already has other paths ($paths); not changing it"
  elif ((DRY)); then would "tailscale funnel --bg --https=$FUNNEL_PORT --set-path=$SUBMIT_PATH $want"
  elif tailscale funnel --bg --https="$FUNNEL_PORT" --set-path="$SUBMIT_PATH" "$want" >/dev/null; then
    touch "$STATE/funnel.started"
    pass "funnel :$FUNNEL_PORT exposes only $SUBMIT_PATH"
  else fail "tailscale funnel failed; $ts_hint"; fi
fi

# ---------------------------------------------------------------- URLs
section "URLs"
if n8n_is_local; then
  printf '  n8n editor      http://localhost:%s   (this machine only)\n' "$N8N_PORT"
else
  printf '  n8n             %s\n' "$N8N_BASE_URL"
fi
if [[ -n $TS_HOST ]]; then
  printf '  Voice page      https://%s:%s/   (tailnet only; test line: /test.html)\n' "$TS_HOST" "$SERVE_PORT"
  if n8n_is_local; then
    printf '  Submit webhook  https://%s:%s%s   (public; the ElevenLabs submit_answer tool URL)\n' "$TS_HOST" "$FUNNEL_PORT" "$SUBMIT_PATH"
  fi
fi
[[ -f $DEMO/data/run/evidence.html ]] && printf '  Evidence        %s\n' "$DEMO/data/run/evidence.html"
printf '  Next            make check\n'

summary
((N_FAIL == 0))
