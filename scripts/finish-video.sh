#!/usr/bin/env bash
# Turn a raw screen recording into the submission video: trim, loudness, 1080p H.264, <= 120 s.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<EOF
Usage: scripts/finish-video.sh INPUT [-o OUTPUT] [--start T] [--end T] [--title PNG] [--end-card PNG]
                               [--card-secs N] [--max N] [--fps N] [--pad-colour C] [--dry-run] [-h|--help]

  INPUT            the raw recording (e.g. recordings/20261205-140210.mp4)
  -o OUTPUT        default: INPUT with -final.mp4
  --start T        keep from T (seconds or [HH:]MM:SS, default 0)
  --end T          keep until T (default: the end)
  --title PNG      card shown before the video (e.g. brand/assets/<title card>.png)
  --end-card PNG   card shown after the video
  --card-secs N    seconds per card (default 3)
  --max N          hard cap on the total length, cards included (default 120)
  --fps N          output frame rate (default 30)
  --pad-colour C   letterbox colour (default: --color-surface from brand/tokens.css, else white)
  --dry-run        print the ffmpeg command only

Output: 1920x1080 H.264 (high, yuv420p, CRF 20) + AAC 160k 48 kHz, loudness -16 LUFS, faststart.
Fits Loom and YouTube. If the video plus cards runs over --max, the end of the video is cut, never the cards.
EOF
}

IN='' OUT='' START=0 END='' TITLE='' ENDCARD='' CARD=3 MAX=120 FPS=30 PAD='' DRY=0
while (($#)); do
  case $1 in
    -o | --output) OUT=${2:?}; shift ;;
    --start) START=${2:?}; shift ;;
    --end) END=${2:?}; shift ;;
    --title) TITLE=${2:?}; shift ;;
    --end-card) ENDCARD=${2:?}; shift ;;
    --card-secs) CARD=${2:?}; shift ;;
    --max) MAX=${2:?}; shift ;;
    --fps) FPS=${2:?}; shift ;;
    --pad-colour | --pad-color) PAD=${2:?}; shift ;;
    --dry-run) DRY=1 ;;
    -h | --help) usage; exit 0 ;;
    -*) usage >&2; exit 2 ;;
    *) [[ -z $IN ]] || die "one input only"; IN=$1 ;;
  esac
  shift
done
[[ -n $IN ]] || { usage >&2; exit 2; }
[[ -f $IN ]] || die "input not found: $IN"
for f in "$TITLE" "$ENDCARD"; do [[ -z $f || -f $f ]] || die "card not found: $f"; done
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || die "needs ffmpeg and ffprobe"
OUT=${OUT:-${IN%.*}-final.mp4}
[[ $(realpath -m "$OUT") != $(realpath -m "$IN") ]] || die "output would overwrite the input"

if [[ -z $PAD ]]; then
  PAD=$(grep -oE -- '--color-surface:[[:space:]]*#[0-9a-fA-F]{6}' "$ROOT/brand/tokens.css" 2>/dev/null | grep -oE '#[0-9a-fA-F]{6}' | head -n1 || true)
  PAD=${PAD:-white}
fi

secs() { # seconds or [HH:]MM:SS(.s) -> seconds
  awk -v t="$1" 'BEGIN { n = split(t, p, ":"); s = 0; for (i = 1; i <= n; i++) s = s * 60 + p[i]; printf "%.3f", s }'
}
calc() { awk "BEGIN { printf \"%.3f\", $* }"; }

DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
HAS_AUDIO=$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$IN" | head -n1)
S=$(secs "$START")
E=$(secs "${END:-$DUR}")
E=$(calc "($E > $DUR) ? $DUR : $E")
LEN=$(calc "$E - $S")
awk "BEGIN { exit !($LEN > 0) }" || die "--end must be after --start (input is ${DUR%.*} s)"
NCARDS=$(( (${#TITLE} > 0) + (${#ENDCARD} > 0) ))
BUDGET=$(calc "$MAX - $NCARDS * $CARD")
if awk "BEGIN { exit !($LEN > $BUDGET) }"; then
  warn "video is ${LEN%.*} s; cutting it to ${BUDGET%.*} s so the total stays within $MAX s"
  LEN=$BUDGET
fi

V="scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=$PAD,setsar=1,fps=$FPS,format=yuv420p"
A="aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
ARGS=(-hide_banner -loglevel warning -stats -y)
FILTER='' SEGS='' n=0 i=0

card() { # card PNG -> adds an input and a [vN][aN] segment over the pad colour (keeps PNG transparency right)
  ARGS+=(-loop 1 -framerate "$FPS" -t "$CARD" -i "$1")
  FILTER+="color=c=$PAD:s=1920x1080:r=$FPS:d=$CARD[bg$n];[$i:v]scale=1920:1080:force_original_aspect_ratio=decrease,format=rgba[c$n];"
  FILTER+="[bg$n][c$n]overlay=(W-w)/2:(H-h)/2:shortest=1,setsar=1,format=yuv420p[v$n];"
  FILTER+="anullsrc=r=48000:cl=stereo,atrim=duration=$CARD,$A[a$n];"
  SEGS+="[v$n][a$n]"; n=$((n + 1)); i=$((i + 1))
}

[[ -n $TITLE ]] && card "$TITLE"
ARGS+=(-ss "$S" -t "$LEN" -i "$IN")
FILTER+="[$i:v]$V[v$n];"
if [[ -n $HAS_AUDIO ]]; then
  FILTER+="[$i:a]$A,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a$n];"
else
  warn "the recording has no audio track; adding silence"
  FILTER+="anullsrc=r=48000:cl=stereo,atrim=duration=$LEN,$A[a$n];"
fi
SEGS+="[v$n][a$n]"; n=$((n + 1)); i=$((i + 1))
[[ -n $ENDCARD ]] && card "$ENDCARD"
FILTER+="${SEGS}concat=n=$n:v=1:a=1[v][a]"

ARGS+=(-filter_complex "$FILTER" -map '[v]' -map '[a]'
  -c:v libx264 -preset slow -crf 20 -profile:v high -pix_fmt yuv420p -r "$FPS"
  -c:a aac -b:a 160k -ar 48000 -t "$MAX" -movflags +faststart "$OUT")

printf '%sWafy video%s  %s -> %s  (%s s of video, %d card(s))\n' "$C_BOLD" "$C_0" "$IN" "$OUT" "${LEN%.*}" "$NCARDS"
if ((DRY)); then would "ffmpeg ${ARGS[*]}"; exit 0; fi
ffmpeg "${ARGS[@]}"

got=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT")
res=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height -of csv=p=0 "$OUT")
if awk "BEGIN { exit !($got <= $MAX + 0.1) }"; then pass "length ${got%.*} s (max $MAX)"; else fail "length $got s is over $MAX"; fi
if [[ $res == h264,1920,1080 ]]; then pass "H.264 1920x1080"; else fail "unexpected video stream: $res"; fi
pass "saved $OUT ($(du -h "$OUT" | cut -f1))"
summary
((N_FAIL == 0))
