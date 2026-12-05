#!/usr/bin/env bash
# Screen recording for the 2-minute video: 3-2-1 countdown, hard stop at 2:00.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/record.sh [--monitor NAME | --region] [--audio both|mic|desktop|none] [--max SECONDS]
                         [--fps N] [--backend gsr|wf|ffmpeg] [--no-countdown] [--list] [--dry-run] [-h|--help]

Records the screen to recordings/<timestamp>.mp4 (git-ignored), after a 3-2-1 countdown,
and stops by itself at --max seconds (default 120). Ctrl+C stops early and keeps the file.

  --monitor NAME  monitor to record (default: the focused one, from hyprctl)
  --region        pick a region with the mouse (slurp)
  --audio MODE    both = mic + desktop (default: your voice and the voice agent's)
                  mic | desktop | none.  Wear headphones, or the mic picks up the agent twice.
  --max SECONDS   hard stop (default 120)
  --fps N         frame rate (default 30)
  --backend B     force gsr (gpu-screen-recorder), wf (wf-recorder) or ffmpeg (X11 only)
  --list          show monitors, audio devices and which recorder works here
  --dry-run       print the command; do not record

Backend order: gpu-screen-recorder, then wf-recorder, then ffmpeg x11grab (X11 sessions only).
Next step: scripts/finish-video.sh recordings/<file>.mp4 --start S --end S
EOF
}

TARGET='' REGION=0 AUDIO=both MAX=120 FPS=30 BACKEND='' COUNTDOWN=1 LIST=0 DRY=0
while (($#)); do
  case $1 in
    --monitor) TARGET=${2:?--monitor needs a name}; shift ;;
    --region) REGION=1 ;;
    --audio) AUDIO=${2:?}; shift ;;
    --max) MAX=${2:?}; shift ;;
    --fps) FPS=${2:?}; shift ;;
    --backend) BACKEND=${2:?}; shift ;;
    --no-countdown) COUNTDOWN=0 ;;
    --list) LIST=1 ;;
    --dry-run) DRY=1 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done
[[ $AUDIO =~ ^(both|mic|desktop|none)$ ]] || die "--audio must be both, mic, desktop or none"
[[ $MAX =~ ^[0-9]+$ && $FPS =~ ^[0-9]+$ ]] || die "--max and --fps take whole numbers"

gsr_ok() { command -v gpu-screen-recorder >/dev/null && gpu-screen-recorder --list-capture-options >/dev/null 2>&1; }
focused_monitor() {
  command -v hyprctl >/dev/null || return 0
  hyprctl monitors -j 2>/dev/null | python3 -c 'import json,sys
m=json.load(sys.stdin); f=[x["name"] for x in m if x.get("focused")] or [x["name"] for x in m]
print(f[0] if f else "")' 2>/dev/null || true
}

if ((LIST)); then
  section "Monitors"
  if command -v hyprctl >/dev/null; then
    hyprctl monitors -j | python3 -c 'import json,sys
for m in json.load(sys.stdin):
    tag = "  (focused)" if m.get("focused") else ""
    print("  %-12s %sx%s%s" % (m["name"], m["width"], m["height"], tag))'
  else info "hyprctl not found"; fi
  section "Audio"
  if command -v pactl >/dev/null; then
    printf '  mic      %s\n  desktop  %s.monitor\n' "$(pactl get-default-source 2>/dev/null)" "$(pactl get-default-sink 2>/dev/null)"
  else info "pactl not found"; fi
  section "Recorders"
  if gsr_ok; then pass "gpu-screen-recorder works"
  elif command -v gpu-screen-recorder >/dev/null; then warn "gpu-screen-recorder installed but cannot open the GPU (VM or software GL)"
  else skip "gpu-screen-recorder not installed"; fi
  if command -v wf-recorder >/dev/null; then pass "wf-recorder installed"; else skip "wf-recorder not installed (sudo pacman -S wf-recorder)"; fi
  if [[ ${XDG_SESSION_TYPE:-} == x11 ]]; then pass "ffmpeg x11grab usable"; else skip "ffmpeg x11grab: X11 only (this session is ${XDG_SESSION_TYPE:-unknown})"; fi
  exit 0
fi

# ---------------------------------------------------------------- pick the recorder
if [[ -z $BACKEND ]]; then
  if gsr_ok; then BACKEND=gsr
  elif command -v wf-recorder >/dev/null; then BACKEND=wf
  elif [[ ${XDG_SESSION_TYPE:-} == x11 ]]; then BACKEND=ffmpeg
  else
    die "no screen recorder works here. gpu-screen-recorder needs a real GPU (this looks like a VM or software GL).
      Install wf-recorder (sudo pacman -S wf-recorder) and rerun, or record with OBS."
  fi
fi

GEOM=''
if ((REGION)); then
  command -v slurp >/dev/null || die "--region needs slurp"
  ((DRY)) && GEOM='0,0 1920x1080' || GEOM=$(slurp) || die "no region picked"
fi
[[ -n $TARGET || -n $GEOM ]] || TARGET=$(focused_monitor)

mic=$(pactl get-default-source 2>/dev/null || echo default)
desk="$(pactl get-default-sink 2>/dev/null || echo default).monitor"
OUTDIR="$ROOT/recordings"
OUT="$OUTDIR/$(date '+%Y%m%d-%H%M%S').mp4"
LOG="$STATE/record.log"

CMD=()
case $BACKEND in
  gsr)
    CMD=(gpu-screen-recorder -f "$FPS" -k h264 -ac aac -q very_high -cursor yes -c mp4 -o "$OUT")
    if [[ -n $GEOM ]]; then
      # slurp prints "X,Y WxH"; gpu-screen-recorder wants WxH+X+Y
      read -r xy wh <<<"$GEOM"
      CMD+=(-w region -region "${wh}+${xy%,*}+${xy#*,}")
    else CMD+=(-w "${TARGET:-screen}"); fi
    case $AUDIO in
      both) CMD+=(-a "default_output|default_input") ;;
      mic) CMD+=(-a default_input) ;;
      desktop) CMD+=(-a default_output) ;;
    esac ;;
  wf)
    CMD=(wf-recorder -y -r "$FPS" -f "$OUT")
    if [[ -n $GEOM ]]; then CMD+=(-g "$GEOM"); elif [[ -n $TARGET ]]; then CMD+=(-o "$TARGET"); fi
    case $AUDIO in
      both) warn "wf-recorder records one audio device; using the mic (use --audio desktop for the agent's voice)"
            CMD+=(--audio="$mic") ;;
      mic) CMD+=(--audio="$mic") ;;
      desktop) CMD+=(--audio="$desk") ;;
    esac ;;
  ffmpeg)
    CMD=(ffmpeg -hide_banner -loglevel warning -y -f x11grab -framerate "$FPS" -i "${DISPLAY:-:0}")
    case $AUDIO in
      both | mic) CMD+=(-f pulse -i "$mic") ;;
      desktop) CMD+=(-f pulse -i "$desk") ;;
    esac
    CMD+=(-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -b:a 160k "$OUT") ;;
  *) die "--backend must be gsr, wf or ffmpeg" ;;
esac

if [[ -n $GEOM ]]; then what="region $GEOM"; else what="monitor ${TARGET:-default}"; fi
printf '%sWafy record%s  %s, %s, audio %s, stop at %d:%02d\n' "$C_BOLD" "$C_0" "$BACKEND" \
  "$what" "$AUDIO" $((MAX / 60)) $((MAX % 60))
if ((DRY)); then would "${CMD[*]}"; exit 0; fi

mkdir -p "$OUTDIR" "$STATE"
if ((COUNTDOWN)); then
  for n in 3 2 1; do
    printf '\r  %sRecording in %d…%s ' "$C_BOLD" "$n" "$C_0"
    command -v notify-send >/dev/null && notify-send -t 900 -u low "Recording in $n" 2>/dev/null || true
    sleep 1
  done
  printf '\r%-40s\r' ''
fi

STOP=0
trap 'STOP=1' INT TERM
# setsid keeps Ctrl+C away from the recorder, so it gets exactly one SIGINT from us and finalises the file.
setsid "${CMD[@]}" >"$LOG" 2>&1 &
pid=$!
start=$SECONDS
while kill -0 "$pid" 2>/dev/null; do
  el=$((SECONDS - start))
  ((el >= MAX)) && STOP=1
  ((STOP)) && break
  printf '\r  %sREC%s %d:%02d / %d:%02d   Ctrl+C to stop ' "$C_R" "$C_0" $((el / 60)) $((el % 60)) $((MAX / 60)) $((MAX % 60))
  sleep 0.5 || true
done
printf '\n'
if kill -0 "$pid" 2>/dev/null; then
  kill -INT "$pid" 2>/dev/null || true
  for _ in $(seq 1 40); do kill -0 "$pid" 2>/dev/null || break; sleep 0.25; done
  kill -0 "$pid" 2>/dev/null && kill -TERM "$pid" 2>/dev/null || true
else
  ((SECONDS - start < 3)) && { tail -n 5 "$LOG" >&2; die "the recorder stopped at once; full log: scripts/.run/record.log"; }
fi
wait "$pid" 2>/dev/null || true
trap - INT TERM

if [[ -s $OUT ]]; then
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT" 2>/dev/null || echo '?')
  pass "saved ${OUT#"$ROOT"/} (${dur%.*} s)"
  printf '  Next: scripts/finish-video.sh %s --start 0 --end %s\n' "${OUT#"$ROOT"/}" "${dur%.*}"
else
  tail -n 5 "$LOG" >&2
  die "no video written; see scripts/.run/record.log"
fi
