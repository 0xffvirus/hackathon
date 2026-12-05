#!/usr/bin/env bash
# One-screen readiness check for the Wafy demo. Read-only: it starts, stops and changes nothing.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/preflight.sh [--no-public] [--skip-tests] [-h|--help]

Checks that everything the demo needs is ready, then prints PASS / WARN / FAIL per item.
Exits non-zero if anything FAILs. It is read-only.

  --no-public    skip the public internet probes of the Tailscale Funnel
                 (use when you ran 'scripts/up.sh --no-public' on purpose)
  --skip-tests   skip 'uv run pytest -q'

Checks: uv, docker, tailscale, chromium, ffmpeg, a screen recorder; demo/.env (chmod 600,
N8N_SECRET, N8N_BASE_URL, ELEVENLABS_AGENT_ID, ANTHROPIC_API_KEY optional); the Anthropic key
(one models list call, only if set); pytest; n8n health and its workflow; the submit webhook over
the public Funnel URL (403 without the secret) and the n8n editor not public (404); the voice page
on the tailnet; no .env tracked by git and no secret value in any file git would commit.
Secrets are never printed; at most their last 4 characters.
EOF
}

PUBLIC=1 TESTS=1
while (($#)); do
  case $1 in
    --no-public) PUBLIC=0 ;;
    --skip-tests) TESTS=0 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

wafy_banner
printf '%sWafy preflight%s  %s\n' "$C_BOLD" "$C_0" "$(date '+%H:%M:%S')"

# ---------------------------------------------------------------- tools
section "Tools"
if command -v uv >/dev/null; then pass "uv $(uv --version 2>/dev/null | awk '{print $2}')"; else fail "uv not installed (https://docs.astral.sh/uv/)"; fi
if ! command -v docker >/dev/null; then fail "docker not installed"
elif v=$(timeout 6 docker info --format '{{.ServerVersion}}' 2>/dev/null); then pass "docker daemon $v"
else fail "docker installed but the daemon is not reachable"
fi
TS_HOST=''
if ! command -v tailscale >/dev/null; then fail "tailscale not installed"
else
  TS_HOST=$(ts_host)
  if [[ -n $TS_HOST ]]; then pass "tailscale up as $TS_HOST"; else fail "tailscale is not up (tailscale up)"; fi
fi
chrome=$(command -v chromium || command -v chromium-browser || command -v google-chrome-stable || command -v google-chrome || true)
if [[ -n $chrome ]]; then pass "chromium $chrome"; else fail "chromium not found (needed for brand and pitch renders)"; fi
if command -v ffmpeg >/dev/null; then pass "ffmpeg $(ffmpeg -version 2>/dev/null | awk 'NR==1{print $3}')"; else fail "ffmpeg not installed"; fi
if command -v gpu-screen-recorder >/dev/null && gpu-screen-recorder --list-capture-options >/dev/null 2>&1; then
  pass "screen recorder: gpu-screen-recorder"
elif command -v wf-recorder >/dev/null; then pass "screen recorder: wf-recorder"
elif command -v gpu-screen-recorder >/dev/null; then
  warn "gpu-screen-recorder cannot open the GPU here (VM or software GL); install wf-recorder for scripts/record.sh"
else warn "no screen recorder for scripts/record.sh (gpu-screen-recorder or wf-recorder)"
fi

# ---------------------------------------------------------------- secrets
section "Secrets (demo/.env)"
if [[ ! -f $ENV_FILE ]]; then
  fail "demo/.env missing: cp demo/.env.example demo/.env, then fill it in"
else
  perm=$(stat -c '%a' "$ENV_FILE")
  if [[ $perm == 600 ]]; then pass "demo/.env present, mode 600"; else fail "demo/.env is mode $perm; run: chmod 600 demo/.env"; fi
  load_env
fi
if [[ -n $N8N_SECRET ]]; then
  if (( ${#N8N_SECRET} >= 24 )); then pass "N8N_SECRET set ($(mask "$N8N_SECRET"), ${#N8N_SECRET} chars)"
  else warn "N8N_SECRET is short (${#N8N_SECRET} chars); openssl rand -hex 24"; fi
else fail "N8N_SECRET not set"; fi
if [[ -n $N8N_BASE_URL ]]; then pass "N8N_BASE_URL $N8N_BASE_URL"; else fail "N8N_BASE_URL not set"; fi
if [[ -z $ELEVENLABS_AGENT_ID ]]; then fail "ELEVENLABS_AGENT_ID not set"
elif [[ $ELEVENLABS_AGENT_ID =~ ^agent_[A-Za-z0-9]+$ ]]; then pass "ELEVENLABS_AGENT_ID set ($(mask "$ELEVENLABS_AGENT_ID"))"
else warn "ELEVENLABS_AGENT_ID does not look like agent_... ($(mask "$ELEVENLABS_AGENT_ID"))"; fi
if [[ -z $ANTHROPIC_API_KEY ]]; then
  warn "ANTHROPIC_API_KEY not set: the agent uses the offline policy (the demo still works)"
else
  code=$(curl -s -o /dev/null -m "$CURL_TIMEOUT" -w '%{http_code}' 'https://api.anthropic.com/v1/models?limit=1' \
    -H @<(printf 'x-api-key: %s\nanthropic-version: 2023-06-01\n' "$ANTHROPIC_API_KEY") 2>/dev/null || true)
  case $code in
    200) pass "ANTHROPIC_API_KEY valid ($(mask "$ANTHROPIC_API_KEY"), models list 200)" ;;
    401 | 403) fail "ANTHROPIC_API_KEY rejected (HTTP $code); a live run will fall back to offline" ;;
    000) warn "Anthropic API unreachable; key not checked" ;;
    *) warn "Anthropic models list returned HTTP $code; key not confirmed" ;;
  esac
fi

# ---------------------------------------------------------------- code
section "Code"
if ((TESTS)); then
  if out=$(cd "$DEMO" && uv run pytest -q 2>&1); then pass "pytest: $(tail -n1 <<<"$out")"
  else fail "pytest: $(tail -n1 <<<"$out")  (cd demo && uv run pytest -q)"; fi
else skip "pytest (--skip-tests)"; fi

# ---------------------------------------------------------------- n8n
section "n8n"
if n8n_is_local; then
  if n8n_ready; then pass "n8n healthy on 127.0.0.1:$N8N_PORT"
  else fail "n8n not answering on 127.0.0.1:$N8N_PORT (scripts/up.sh starts it)"; fi
  addrs=$(listen_addrs "$N8N_PORT" | paste -sd " " -)
  if [[ -n $addrs && $addrs != *0.0.0.0* && $addrs != *'[::]'* && $addrs != *'*:'* ]]; then
    pass "n8n port bound to loopback only ($addrs)"
  elif [[ -n $addrs ]]; then warn "n8n port listens on $addrs; expected 127.0.0.1 only"; fi
else
  code=$(http_code "$N8N_BASE_URL/healthz")
  if [[ $code == 200 ]]; then pass "n8n Cloud healthy ($N8N_BASE_URL)"; else warn "n8n Cloud /healthz returned HTTP $code"; fi
fi
if [[ -n $N8N_SECRET && -n $N8N_BASE_URL ]]; then
  body=$(curl -s -m "$CURL_TIMEOUT" -w '\n%{http_code}' -H @<(printf 'X-Recon-Secret: %s\n' "$N8N_SECRET") \
    "$N8N_BASE_URL/webhook/recon/answers" 2>/dev/null || true)
  code=${body##*$'\n'}
  case $code in
    200)
      counts=$(python3 -c 'import json,sys,collections
try: a=json.loads(sys.argv[1]).get("answers",[])
except Exception: a=[]
c=collections.Counter(x.get("status","?") for x in a)
print(", ".join(f"{v} {k}" for k,v in sorted(c.items())) or "none yet")' "${body%$'\n'*}" 2>/dev/null || echo "?")
      pass "workflow published and the secret matches (answers: $counts)" ;;
    403) fail "n8n rejected N8N_SECRET (403): the credential in n8n differs from demo/.env" ;;
    404) fail "workflow not published (404 on /webhook/recon/answers)" ;;
    *) fail "workflow list returned HTTP $code" ;;
  esac
fi

# ---------------------------------------------------------------- public exposure
section "Public exposure"
if ((PUBLIC == 0)); then
  skip "public probes (--no-public)"
elif n8n_is_local; then
  if [[ -z $TS_HOST ]]; then
    fail "tailscale down: ElevenLabs cannot reach the submit webhook"
  else
    want="http://127.0.0.1:$N8N_PORT$SUBMIT_PATH"
    paths=$(ts_serve paths "$TS_HOST:$FUNNEL_PORT" | tr '\n' ' ')
    paths=${paths% }
    if [[ -z $(ts_serve funnel "$TS_HOST:$FUNNEL_PORT") ]]; then
      fail "funnel is off on :$FUNNEL_PORT (scripts/up.sh turns it on)"
    elif [[ $paths == "$SUBMIT_PATH" && $(ts_serve proxy "$TS_HOST:$FUNNEL_PORT" "$SUBMIT_PATH") == "$want" ]]; then
      pass "funnel :$FUNNEL_PORT exposes only $SUBMIT_PATH"
    else
      fail "funnel :$FUNNEL_PORT exposes more than the submit path: $paths"
    fi
    others=$(ts_serve funnels | grep -v ":$FUNNEL_PORT\$" | tr '\n' ' ' || true)
    if [[ -n $others ]]; then warn "other funnels on this machine (not ours, check them): $others"; fi
    url="https://$TS_HOST:$FUNNEL_PORT"
    ip=$(public_ip "$TS_HOST")
    if [[ -n $ip ]]; then
      via="public internet via $ip"
      R=(--resolve "$TS_HOST:$FUNNEL_PORT:$ip")
    else
      warn "public DNS lookup failed; probing over the tailnet instead (same handlers, not the internet path)"
      via="tailnet"
      R=()
    fi
    code=$(http_code "${R[@]}" -X POST -H 'Content-Type: application/json' -d '{}' "$url$SUBMIT_PATH")
    case $code in
      403) pass "submit webhook answers 403 without the secret ($via)" ;;
      000) fail "submit webhook unreachable at $url$SUBMIT_PATH ($via)" ;;
      200) fail "submit webhook ACCEPTS requests without the secret ($via)" ;;
      *) fail "submit webhook returned HTTP $code without the secret; expected 403 ($via)" ;;
    esac
    for p in / /signin /webhook/recon/answers; do
      code=$(http_code "${R[@]}" "$url$p")
      if [[ $code == 404 ]]; then pass "not public: $p (404, $via)"
      elif [[ $code == 000 ]]; then warn "no answer for $p ($via)"
      else fail "$url$p is reachable (HTTP $code, $via); only the submit path may be public"; fi
    done
  fi
else
  code=$(http_code -X POST -H 'Content-Type: application/json' -d '{}' "$N8N_BASE_URL$SUBMIT_PATH")
  if [[ $code == 403 ]]; then pass "Cloud submit webhook answers 403 without the secret"
  else fail "Cloud submit webhook returned HTTP $code without the secret; expected 403"; fi
  skip "editor check (n8n Cloud editor is public behind its login)"
fi

# ---------------------------------------------------------------- voice page
section "Voice page"
if [[ -f $DEMO/voice/index.html ]]; then
  if [[ -n $ELEVENLABS_AGENT_ID ]] && ! grep -qF "$ELEVENLABS_AGENT_ID" "$DEMO/voice/index.html"; then
    warn "voice/index.html uses a different agent id than demo/.env; rerun: make voice"
  else pass "voice/index.html built ($(date -r "$DEMO/voice/index.html" '+%d %b %H:%M'))"; fi
else warn "voice/index.html missing; run: make reset (voice/test.html still works)"; fi
code=$(http_code "http://127.0.0.1:$VOICE_PORT/test.html")
if [[ $code == 200 ]]; then
  addrs=$(listen_addrs "$VOICE_PORT" | paste -sd " " -)
  if [[ $addrs == 127.0.0.1:* || $addrs == '[::1]:'* ]]; then pass "voice server on 127.0.0.1:$VOICE_PORT"
  else warn "voice server listens on $addrs; bind it to 127.0.0.1"; fi
else fail "voice server not answering on 127.0.0.1:$VOICE_PORT (scripts/up.sh starts it)"; fi
if [[ -n $TS_HOST ]]; then
  vurl="https://$TS_HOST:$SERVE_PORT/"
  code=$(http_code "$vurl")
  if [[ $code == 200 ]]; then pass "voice page on the tailnet: $vurl"
  else fail "voice page not reachable at $vurl (HTTP $code)"; fi
  if [[ -n $(ts_serve funnel "$TS_HOST:$SERVE_PORT") ]]; then fail "the voice page port :$SERVE_PORT is on Funnel (public); it should be tailnet only"
  else pass "voice page is tailnet only (no funnel on :$SERVE_PORT)"; fi
fi

# ---------------------------------------------------------------- git
section "Git"
cd "$ROOT"
# Team decision (5 Dec): demo/.env is committed so teammates can run the demo, which is safe only
# while the repo stays private. Any other env file, or a public repo, is a FAIL.
tracked=$(git ls-files | grep -E '(^|/)\.env(\..+)?$' | grep -vE '\.env\.example$' || true)
others=$(grep -vxF 'demo/.env' <<<"$tracked" || true)
if [[ -n $others ]]; then fail "env files tracked by git: $(tr '\n' ' ' <<<"$others")"
elif [[ -n $tracked ]]; then
  vis=$(gh repo view --json visibility -q .visibility 2>/dev/null || echo UNKNOWN)
  if [[ $vis == PRIVATE ]]; then warn "demo/.env is committed on purpose (repo is private); rotate N8N_SECRET after the event"
  else fail "demo/.env is committed and the repo is $vis: make the repo private or remove the file and rotate N8N_SECRET"; fi
else pass "no .env file tracked"; fi
if [[ -z $tracked ]] && ! git check-ignore -q demo/.env; then fail "demo/.env is neither committed on purpose nor git-ignored"; fi
secrets=()
[[ -n $N8N_SECRET ]] && secrets+=("$N8N_SECRET")
[[ -n $ANTHROPIC_API_KEY ]] && secrets+=("$ANTHROPIC_API_KEY")
if ((${#secrets[@]})); then
  pat=$(umask 077 && mktemp); trap 'rm -f "$pat"' EXIT
  printf '%s\n' "${secrets[@]}" >"$pat"
  leaks=$(git ls-files -z -co --exclude-standard | grep -zvxF 'demo/.env' |
    xargs -0 -r grep -lsF -f "$pat" -- 2>/dev/null || true)
  rm -f "$pat"
  if [[ -n $leaks ]]; then fail "secret values found in files git would commit: $(tr '\n' ' ' <<<"$leaks")"
  else pass "no secret value in any other tracked or committable file"; fi
fi

summary
((N_FAIL == 0))
