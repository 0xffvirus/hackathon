# shellcheck shell=bash
# Shared helpers for scripts/*.sh. Source it, do not run it.
# Secrets are read from demo/.env into shell variables (not exported) and never printed.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEMO="$ROOT/demo"
ENV_FILE="$DEMO/.env"
STATE="$ROOT/scripts/.run"   # pid files and markers for what up.sh started (git-ignored)

N8N_PORT="${N8N_PORT:-5678}"
VOICE_PORT="${VOICE_PORT:-8002}"
SERVE_PORT="${SERVE_PORT:-9443}"
FUNNEL_PORT="${FUNNEL_PORT:-8443}"
SUBMIT_PATH="${SUBMIT_PATH:-/webhook/recon/submit-answer}"
N8N_CONTAINER="${N8N_CONTAINER:-recon-n8n}"
CURL_TIMEOUT="${CURL_TIMEOUT:-8}"

if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then
  C_G=$'\e[32m' C_R=$'\e[31m' C_Y=$'\e[33m' C_B=$'\e[34m' C_D=$'\e[2m' C_BOLD=$'\e[1m' C_0=$'\e[0m'
else
  C_G='' C_R='' C_Y='' C_B='' C_D='' C_BOLD='' C_0=''
fi

N_PASS=0 N_WARN=0 N_FAIL=0
pass()    { N_PASS=$((N_PASS + 1)); printf '  %sPASS%s  %s\n' "$C_G" "$C_0" "$*"; }
warn()    { N_WARN=$((N_WARN + 1)); printf '  %sWARN%s  %s\n' "$C_Y" "$C_0" "$*"; }
fail()    { N_FAIL=$((N_FAIL + 1)); printf '  %sFAIL%s  %s\n' "$C_R" "$C_0" "$*"; }
info()    { printf '  %sINFO%s  %s\n' "$C_B" "$C_0" "$*"; }
skip()    { printf '  %sSKIP%s  %s\n' "$C_D" "$C_0" "$*"; }
would()   { printf '  %sDRY %s  would run: %s\n' "$C_Y" "$C_0" "$*"; }
section() { printf '\n%s%s%s\n' "$C_BOLD" "$*" "$C_0"; }
die()     { printf '%sFAIL%s  %s\n' "$C_R" "$C_0" "$*" >&2; exit 1; }
summary() {
  printf '\n%s%d pass%s, %s%d warn%s, %s%d fail%s\n' \
    "$C_G" "$N_PASS" "$C_0" "$C_Y" "$N_WARN" "$C_0" "$C_R" "$N_FAIL" "$C_0"
}

# The Wafy banner (brand/ascii/): the small mark, the name and the tagline. Only for people at a
# terminal: never call it where output is parsed. On a terminal it is in colour (blue only on the dot,
# NO_COLOR respected); piped or logged it is plain 7-bit. WAFY_BANNER=0 turns it off.
wafy_banner() {
  [[ ${WAFY_BANNER:-1} == 0 ]] && return 0
  local art="$ROOT/brand/ascii"
  if [[ -t 1 && ${TERM:-} != dumb ]]; then
    if command -v python3 >/dev/null && python3 "$art/wafy_ascii.py" banner-sm.blocks 2>/dev/null; then
      printf '\n'; return 0
    fi
    cat "$art/banner-sm.blocks.txt" 2>/dev/null && printf '\n'
  else
    cat "$art/banner-sm.ascii.txt" 2>/dev/null && printf '\n'
  fi
  return 0
}

# Print a value safely: at most its last 4 characters.
mask() {
  local v="${1:-}"
  if [[ -z $v ]]; then printf '(empty)'
  elif (( ${#v} < 12 )); then printf '****'
  else printf '****%s' "${v: -4}"
  fi
}

# Read the four known keys from demo/.env without executing the file.
N8N_SECRET='' N8N_BASE_URL='' ELEVENLABS_AGENT_ID='' ANTHROPIC_API_KEY=''
load_env() {
  [[ -f $ENV_FILE ]] || return 1
  local line key val
  while IFS= read -r line || [[ -n $line ]]; do
    line="${line%$'\r'}"
    [[ $line =~ ^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]] || continue
    key="${BASH_REMATCH[2]}" val="${BASH_REMATCH[3]}"
    if [[ $val =~ ^\"(.*)\"$ || $val =~ ^\'(.*)\'$ ]]; then val="${BASH_REMATCH[1]}"; fi
    case $key in
      N8N_SECRET | N8N_BASE_URL | ELEVENLABS_AGENT_ID | ANTHROPIC_API_KEY) printf -v "$key" '%s' "$val" ;;
    esac
  done <"$ENV_FILE"
  N8N_BASE_URL="${N8N_BASE_URL%/}"
}

# True when N8N_BASE_URL points at this machine (local Docker n8n).
n8n_is_local() { [[ -z $N8N_BASE_URL || $N8N_BASE_URL =~ ^https?://(localhost|127\.0\.0\.1)(:|/|$) ]]; }

# HTTP status code of a request ("000" when unreachable). Extra args go to curl.
http_code() { curl -s -o /dev/null -m "$CURL_TIMEOUT" -w '%{http_code}' "$@" 2>/dev/null || true; }

# Same, with the n8n secret header passed through a file descriptor (never on the command line).
http_code_secret() {
  curl -s -o /dev/null -m "$CURL_TIMEOUT" -w '%{http_code}' \
    -H @<(printf 'X-Recon-Secret: %s\n' "$N8N_SECRET") "$@" 2>/dev/null || true
}

n8n_ready() { [[ $(http_code "http://127.0.0.1:$N8N_PORT/healthz/readiness") == 200 ]]; }

# Addresses listening on a TCP port, one per line (e.g. 127.0.0.1:8002).
listen_addrs() { ss -Hltn "sport = :$1" 2>/dev/null | awk '{print $4}' || true; }

ts_host() {
  tailscale status --json 2>/dev/null | python3 -c 'import json,sys
try: d=json.load(sys.stdin)
except ValueError: d={}
print(d.get("Self",{}).get("DNSName","").rstrip(".") if d.get("BackendState")=="Running" else "")' 2>/dev/null || true
}

# ts_serve proxy HOST:PORT PATH | paths HOST:PORT | funnel HOST:PORT | funnels
ts_serve() {
  { tailscale serve status --json 2>/dev/null || true; } | python3 -c 'import json,sys
try: d=json.load(sys.stdin) or {}
except ValueError: d={}
what=sys.argv[1]; hp=sys.argv[2] if len(sys.argv)>2 else ""
h=((d.get("Web") or {}).get(hp) or {}).get("Handlers") or {}
fun=d.get("AllowFunnel") or {}
if what=="proxy": print((h.get(sys.argv[3]) or {}).get("Proxy",""))
elif what=="paths": print("\n".join(sorted(h)))
elif what=="funnel": print("yes" if fun.get(hp) else "")
elif what=="funnels": print("\n".join(sorted(k for k,v in fun.items() if v)))' "$@" 2>/dev/null || true
}

# First public IPv4 for a name, via DNS over HTTPS (so the check takes the internet path, not the tailnet).
public_ip() {
  curl -s -m 6 -H 'accept: application/dns-json' "https://cloudflare-dns.com/dns-query?name=$1&type=A" 2>/dev/null |
    python3 -c 'import json,sys
try: a=[x["data"] for x in json.load(sys.stdin).get("Answer",[]) if x.get("type")==1]
except Exception: a=[]
a=[x for x in a if not x.startswith("100.")]
print(a[0] if a else "")' 2>/dev/null || true
}

# Python for brand/pitch builds: $PY, else the render venv made by `make setup`, else python3.
VENV_PY="${VENV_PY:-$ROOT/.render/bin/python}"
pick_py() {
  if [[ -n ${PY:-} ]]; then printf '%s' "$PY"
  elif [[ -x $VENV_PY ]]; then printf '%s' "$VENV_PY"
  else printf 'python3'
  fi
}
