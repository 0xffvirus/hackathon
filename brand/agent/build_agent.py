# -*- coding: utf-8 -*-
"""
Wafy agent identity build: the showcase page, the states contact sheet and the video loops.

    <python> brand/build.py agent         # index.html + previews/states.png
    <python> brand/build.py agent-loops   # loops/*.mp4 (about 3 minutes)
    <python> brand/agent/build_agent.py agent-stage [--still]   # stage-demo.html, previews/stage.png, loops/stage-demo.mp4

Words come from content.AGENT, colours from tokens.css (via the page), motion from wafy-presence.js.
"""
import html, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BRAND = os.path.dirname(HERE)
sys.path.insert(0, BRAND)
import content as C  # noqa: E402

CHROMIUM = os.environ.get("CHROMIUM", "/usr/bin/chromium")
FFMPEG = os.environ.get("FFMPEG", "/usr/bin/ffmpeg")
E = html.escape


def mark_inline():
    p = os.path.join(BRAND, "logo", "wafy-mark-color.svg")
    if os.path.exists(p):
        s = open(p, encoding="utf-8").read()
        return s.replace("<svg ", '<svg class="navmark" aria-hidden="true" ', 1)
    return ""


CSS = """
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--color-canvas);color:var(--color-text);font-family:var(--font-sans);font-size:var(--fs-body);line-height:1.55;-webkit-font-smoothing:antialiased}
.wrap{max-width:var(--content-max);margin:0 auto;padding:0 var(--gutter)}
nav{display:flex;align-items:center;justify-content:space-between;padding:28px 0}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:20px;letter-spacing:-0.01em}
.navmark{width:30px;height:30px}
.eyebrow{font-size:var(--fs-label);font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;color:var(--color-text-muted)}
h1{font-size:var(--fs-hero);line-height:.98;letter-spacing:var(--tracking-tight);margin:18px 0 26px;font-weight:700}
h2{font-size:var(--fs-section);line-height:1.08;letter-spacing:var(--tracking-tight);margin:12px 0 0;font-weight:700;max-width:18ch}
h3{font-size:20px;line-height:1.3;margin:0 0 8px;font-weight:700}
p{margin:0}
.lead{font-size:var(--fs-lead);line-height:1.5;color:var(--color-text-secondary);max-width:34ch}
.say{display:inline-flex;align-items:center;gap:10px;margin-top:32px;padding:10px 18px 10px 14px;border-radius:var(--radius-pill);background:var(--color-surface);box-shadow:var(--shadow-soft);font-size:15px;color:var(--color-text-secondary)}
.say b{color:var(--color-text);font-weight:700;letter-spacing:.01em}
.say i{width:8px;height:8px;border-radius:50%;background:var(--color-ask)}

.hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.08fr);gap:64px;align-items:center;padding:48px 0 112px}
.stage{background:var(--color-surface);border-radius:var(--radius-card);box-shadow:var(--shadow-soft);padding:40px 32px 28px;display:grid;justify-items:center;gap:22px}
.now{font-size:var(--fs-meta);color:var(--color-text-muted);min-height:1.5em;text-align:center}
.now b{color:var(--color-text);font-weight:600}
.pills{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;max-width:520px}
.pill{appearance:none;border:1px solid var(--color-border);background:var(--color-surface);color:var(--color-text);border-radius:var(--radius-pill);padding:8px 15px;font:500 14px/1.2 var(--font-sans);cursor:pointer;transition:background-color 160ms var(--ease),color 160ms var(--ease),border-color 160ms var(--ease),transform 160ms var(--ease)}
.pill:hover{border-color:var(--color-border-control)}
.pill:active{transform:scale(.97)}
.pill[aria-pressed=true]{background:var(--color-action);border-color:var(--color-action);color:var(--color-on-action)}
.pill:focus-visible,.switch:focus-visible,input:focus-visible{outline:2px solid var(--color-focus);outline-offset:2px}
.level{display:flex;align-items:center;gap:14px;width:100%;max-width:440px;padding-top:18px;border-top:1px solid var(--color-border);font-size:var(--fs-meta);color:var(--color-text-secondary)}
.level input{flex:1;accent-color:var(--color-text)}
.switch{appearance:none;border:1px solid var(--color-border);background:var(--color-surface);border-radius:var(--radius-pill);padding:6px 12px 6px 8px;display:inline-flex;align-items:center;gap:8px;font:500 13px var(--font-sans);color:var(--color-text);cursor:pointer}
.switch i{width:26px;height:16px;border-radius:999px;background:var(--color-border);position:relative;transition:background-color 160ms var(--ease)}
.switch i::after{content:"";position:absolute;top:2px;left:2px;width:12px;height:12px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgb(0 0 0/20%);transition:transform 200ms var(--ease)}
.switch[aria-checked=true] i{background:var(--color-text)}
.switch[aria-checked=true] i::after{transform:translateX(10px)}

section{padding:96px 0;border-top:1px solid var(--color-border)}
.head{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:48px;align-items:end;margin-bottom:48px}
.head p{color:var(--color-text-secondary);max-width:46ch}

.surfaces{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:24px}
.card{background:var(--color-surface);border-radius:var(--radius-card);box-shadow:var(--shadow-soft);padding:32px}
.card.ink{background:var(--color-text);color:#fff;box-shadow:none}
.sizes{display:flex;align-items:flex-end;justify-content:space-around;gap:24px;min-height:220px}
.sizes figure{margin:0;display:grid;justify-items:center;gap:12px}
figcaption{font-size:var(--fs-meta);color:var(--color-text-muted);font-variant-numeric:tabular-nums}
.ink figcaption{color:#a3a3a3}

.states{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.state{background:var(--color-surface);border-radius:var(--radius-card);padding:20px 20px 22px;display:grid;gap:4px;align-content:start}
.state wafy-presence{justify-self:center;margin:4px 0 10px}
.state code{font:600 12px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--color-text-muted)}
.state b{font-size:17px}
.state p{font-size:var(--fs-meta);color:var(--color-text-secondary);line-height:1.45}

.talk{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:24px;align-items:start}
.blocks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.blocks .card{padding:26px}
.blocks .card p{font-size:16px;color:var(--color-text-secondary);line-height:1.55}
.blocks .card.wide{grid-column:1/-1}
dl{display:grid;grid-template-columns:auto 1fr;gap:10px 20px;margin:0;font-size:15px}
dt{color:var(--color-text-muted)} dd{margin:0;font-weight:500}
.lines{list-style:none;margin:20px 0 0;padding:0;display:grid;gap:10px}
.lines li{background:var(--color-canvas);border-radius:var(--radius-small);padding:14px 16px;font-size:15.5px;line-height:1.45}
.lines span{display:block;font-size:var(--fs-label);font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;color:var(--color-text-muted);margin-bottom:4px}
.src{margin-top:16px;font-size:13px;color:var(--color-text-muted)}

footer{padding:72px 0 96px;border-top:1px solid var(--color-border);display:flex;justify-content:space-between;align-items:baseline;gap:24px;flex-wrap:wrap}
footer .tag{font-size:var(--fs-subsection);font-weight:700;letter-spacing:var(--tracking-tight)}
footer p{font-size:var(--fs-meta);color:var(--color-text-muted)}
code.path{font:500 13px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--color-text-secondary)}

@media (max-width:900px){
  .hero,.head,.surfaces,.talk{grid-template-columns:minmax(0,1fr)}
  .hero{gap:40px;padding:24px 0 72px}
  .states{grid-template-columns:repeat(2,minmax(0,1fr))}
  .blocks{grid-template-columns:minmax(0,1fr)}
  section{padding:72px 0}
  .head{gap:16px}
}
@media (max-width:520px){ .wrap{padding:0 16px} .stage{padding:28px 16px 22px} .sizes{flex-wrap:wrap} }
"""

JS = """
const STATES = %(states)s;
const hero = document.getElementById('hero-presence');
const synced = [...document.querySelectorAll('[data-sync]')];
const now = document.getElementById('now');
const pills = [...document.querySelectorAll('.pill')];
const slider = document.getElementById('lvl');
const auto = document.getElementById('auto');
let state = 'listening', autoOn = true;
const reduce = matchMedia('(prefers-reduced-motion: reduce)');

function setState(s) {
  state = s;
  for (const el of synced) el.setAttribute('state', s);
  for (const p of pills) p.setAttribute('aria-pressed', String(p.dataset.state === s));
  const st = STATES.find((x) => x[0] === s);
  now.innerHTML = '<b>' + st[1] + '</b> &middot; ' + st[2];
}
pills.forEach((p) => p.addEventListener('click', () => setState(p.dataset.state)));
auto.addEventListener('click', () => { autoOn = !autoOn; auto.setAttribute('aria-checked', String(autoOn)); });
slider.addEventListener('input', () => { autoOn = false; auto.setAttribute('aria-checked', 'false'); });
hero.addEventListener('presence-settled', () => { now.innerHTML = '<b>Saved for approval</b> &middot; held for a person. Settled.'; });

// the live level: a fake voice in auto mode, the slider otherwise
const t0 = performance.now();
(function drive() {
  const t = (performance.now() - t0) / 1000;
  const who = state === 'listening' ? 'person' : 'agent';
  const v = autoOn ? WafyDemoVoice.level(t, who) : Number(slider.value) / 100;
  if (autoOn && !reduce.matches) slider.value = Math.round(v * 100);
  for (const el of synced) el.level = v;
  for (const el of document.querySelectorAll('.state wafy-presence')) {
    const s = el.getAttribute('state');
    el.level = s === 'listening' ? WafyDemoVoice.level(t + 0.7, 'person') : s === 'speaking' ? WafyDemoVoice.level(t + 0.3, 'agent') : 0;
  }
  requestAnimationFrame(drive);
})();

// the state cards replay their one-shot entrances now and then
function replay() {
  for (const el of document.querySelectorAll('.state wafy-presence[data-replay]')) {
    el.setAttribute('state', 'idle');
    requestAnimationFrame(() => el.setAttribute('state', el.dataset.replay));
  }
}
requestAnimationFrame(() => requestAnimationFrame(replay));
setInterval(replay, 5200);
setState(state);
"""


STAGE_CSS = """
.live{display:grid;grid-template-columns:minmax(0,.78fr) minmax(0,1.62fr);gap:20px;align-items:stretch}
.voice{background:var(--color-surface);border-radius:var(--radius-card);box-shadow:var(--shadow-soft);padding:28px 28px 24px;display:flex;flex-direction:column;align-items:center;gap:12px}
.voice .word{font-size:var(--fs-meta);color:var(--color-text-muted);font-weight:500;min-height:1.5em}
.voice .me{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px}
.caption{align-self:stretch;border-top:1px solid var(--color-border);padding-top:18px;min-height:9.5em}
.caption .who{display:block;font-size:var(--fs-label);font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;color:var(--color-text-muted);margin-bottom:6px}
.caption .line{font-size:19px;line-height:1.45;margin:0}
.caption[data-who=person] .line{color:var(--color-text-secondary)}
.stagecol{display:grid;gap:16px;align-content:start;min-width:0}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:16px;align-items:stretch}
.slot{display:grid;min-width:0}
.slot > *{grid-area:1/1}
.slot .ph{transition:opacity 240ms var(--ease)}
.slot:has(wafy-explainer:not([hidden])) .ph{opacity:0}
.slot .ph{border:1.5px dashed var(--color-border);border-radius:var(--radius-card);display:grid;place-items:center;padding:24px;color:var(--color-text-muted);font-size:var(--fs-meta);text-align:center}
.jbox{background:var(--color-surface);border-radius:var(--radius-card);box-shadow:var(--shadow-soft);padding:22px 12px 20px}
.jbox .label{display:block;text-align:center;margin-bottom:14px}
.label{font-size:var(--fs-label);font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;color:var(--color-text-muted)}
.sample{display:inline-flex;align-items:center;gap:8px;padding:6px 12px;border-radius:999px;border:1px solid var(--color-border);background:var(--color-surface);font-size:13px;color:var(--color-text-secondary)}
@media (max-width:900px){.live,.pair{grid-template-columns:minmax(0,1fr)} .voice{flex-direction:row;flex-wrap:wrap;justify-content:flex-start} .caption{min-height:7em}}
"""


def stage_markup(presence_size=240):
    """The live stage: the presence and its caption, then the ledger, notes, explainer and journey."""
    return f"""<div class="live" data-stage>
  <div class="voice">
    <div class="me"><wafy-presence data-role="presence" size="{presence_size}" state="idle"></wafy-presence>
    <span class="word" data-role="state">Ready</span></div>
    <div class="caption" data-role="caption" aria-live="polite"><span class="who" data-role="who"></span><p class="line" data-role="line"></p></div>
  </div>
  <div class="stagecol">
    <wafy-ledger data-role="ledger"></wafy-ledger>
    <div class="pair">
      <wafy-notes data-role="notes"></wafy-notes>
      <div class="slot"><div class="ph">Wafy explains a term here when it helps.</div><wafy-explainer data-role="explainer"></wafy-explainer></div>
    </div>
    <div class="jbox"><span class="label">Where your answer goes</span><wafy-journey data-role="journey" step="asked"></wafy-journey></div>
  </div>
</div>"""


def page():
    A = C.AGENT
    ST = C.AGENT_STAGE
    states_js = [[k, n, d] for k, n, d in A["states"]]
    pills = "".join(f'<button class="pill" type="button" data-state="{k}" aria-pressed="false">{E(n)}</button>' for k, n, _ in A["states"])
    cards = "".join(
        f'<article class="state"><wafy-presence size="132" state="{"idle" if k in ("connecting", "thinking", "recorded") else k}"'
        f'{f" data-replay={chr(34)}{k}{chr(34)}" if k in ("connecting", "thinking", "recorded") else ""}></wafy-presence>'
        f'<code>{k}</code><b>{E(n)}</b><p>{E(d)}</p></article>' for k, n, d in A["states"])
    blocks = "".join(f'<div class="card{" wide" if i == len(A["blocks"]) - 1 else ""}"><h3>{E(h)}</h3><p>{E(b)}</p></div>'
                     for i, (h, b) in enumerate(A["blocks"]))
    spec = "".join(f"<dt>{E(k)}</dt><dd>{E(v)}</dd>" for k, v in A["voice_spec"])
    lines = "".join(f"<li><span>{E(k)}</span>{E(v)}</li>" for k, v in A["lines"])
    import json
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Meet Wafy</title>
<meta name="description" content="The Wafy agent identity: presence, states, voice and text.">
<link rel="icon" href="../logo/favicon.svg">
<link rel="stylesheet" href="../tokens.css">
<style>{CSS}{STAGE_CSS}
.playbar{{display:flex;align-items:center;gap:16px;margin-bottom:20px;flex-wrap:wrap}}
.play{{appearance:none;border:0;background:var(--color-action);color:var(--color-on-action);border-radius:999px;padding:12px 20px 12px 16px;font:600 15px var(--font-sans);display:inline-flex;align-items:center;gap:10px;cursor:pointer;transition:transform 160ms var(--ease),background-color 160ms var(--ease)}}
.play:hover{{background:var(--color-action-hover)}} .play:active{{transform:scale(.97)}} .play:focus-visible{{outline:2px solid var(--color-focus);outline-offset:2px}}
.play svg{{width:14px;height:14px}}
</style>
<script src="wafy-presence.js"></script>
<script src="demo-voice.js"></script>
<script src="wafy-stage.js"></script>
<script src="stage-demo.js"></script>
</head><body>
<!-- Generated by brand/agent/build_agent.py from content.AGENT. Edit the words there, then: brand/build.py agent -->
<div class="wrap">
<nav><div class="brand">{mark_inline()}<span>Wafy</span></div><span class="eyebrow">Agent identity</span></nav>

<header class="hero">
  <div>
    <div class="eyebrow">The agent</div>
    <h1>{E(A["headline"])}</h1>
    <p class="lead">{E(A["lead"])}</p>
    <div class="say"><i aria-hidden="true"></i>Says its name <b>wah-FEE</b></div>
  </div>
  <div class="stage" aria-label="Live presence">
    <wafy-presence id="hero-presence" data-sync size="300" state="listening"></wafy-presence>
    <p class="now" id="now" aria-live="polite"></p>
    <div class="pills" role="group" aria-label="State">{pills}</div>
    <div class="level">
      <label for="lvl">Voice level</label>
      <input id="lvl" type="range" min="0" max="100" value="0">
      <button class="switch" id="auto" type="button" role="switch" aria-checked="true"><i aria-hidden="true"></i>Auto voice</button>
    </div>
  </div>
</header>

<section>
  <div class="head"><div><div class="eyebrow">One mark, alive</div><h2>The tick is what is proved. The dot is the ask, and its voice.</h2></div>
  <p>The presence is the Wafy mark itself. It never becomes an orb or a spinner. It moves on calm, critically damped springs, and it sits still when there is nothing to say.</p></div>
  <div class="surfaces">
    <div class="card"><div class="sizes">
      <figure><wafy-presence data-sync size="48" state="listening"></wafy-presence><figcaption>48 px</figcaption></figure>
      <figure><wafy-presence data-sync size="96" state="listening"></wafy-presence><figcaption>96 px</figcaption></figure>
      <figure><wafy-presence data-sync size="168" state="listening"></wafy-presence><figcaption>168 px, the default</figcaption></figure>
    </div></div>
    <div class="card ink"><div class="sizes">
      <figure><wafy-presence data-sync tone="dark" size="48" state="listening"></wafy-presence><figcaption>48 px</figcaption></figure>
      <figure><wafy-presence data-sync tone="dark" size="168" state="listening"></wafy-presence><figcaption>On ink, tone="dark"</figcaption></figure>
    </div></div>
  </div>
</section>

<section id="states">
  <div class="head"><div><div class="eyebrow">Eight states</div><h2>Every state is calm, and each one means one thing.</h2></div>
  <p>The console sets the state from the call. Listening and speaking follow the live audio level, smoothed inside the component.</p></div>
  <div class="states">{cards}</div>
</section>

<section id="live">
  <div class="head"><div><div class="eyebrow">Live stage</div><h2>{E(ST["headline"])}</h2></div>
  <p>{E(ST["lead"])}</p></div>
  <div class="playbar"><button class="play" id="play" type="button"><svg viewBox="0 0 14 14" aria-hidden="true"><path d="M3 1.8v10.4a.8.8 0 0 0 1.2.7l8.4-5.2a.8.8 0 0 0 0-1.4L4.2 1.1A.8.8 0 0 0 3 1.8z" fill="currentColor"/></svg>Play the sample</button>
  <span class="sample"><i class="dot-s"></i>{E(ST["label"])}: figures and answers are made up</span></div>
  {stage_markup(220)}
</section>

<section>
  <div class="head"><div><div class="eyebrow">Voice and text</div><h2>Wafy talks like a colleague from finance.</h2></div>
  <p>One agent, two channels. On a call it speaks; in a chat it writes the way it speaks.</p></div>
  <div class="talk">
    <div class="blocks">{blocks}</div>
    <div class="card"><h3>The voice</h3><dl>{spec}</dl>
      <ul class="lines">{lines}</ul>
      <p class="src">Lines quoted from the live agent's first message and prompt.</p></div>
  </div>
</section>

<footer><span class="tag">{E(A["footer"])}</span><p>Component: <code class="path">brand/agent/wafy-presence.js</code> &middot; spec: <code class="path">brand/agent/AGENT.md</code></p></footer>
</div>
<script>{JS % {"states": json.dumps(states_js)}}</script>
<script>
const STAGE = {json.dumps({"data": ST["data"], "script": ST["script"], "length": ST["length"]}, ensure_ascii=False)};
const liveRoot = document.querySelector('#live [data-stage]');
customElements.whenDefined('wafy-ledger').then(() => {{ const L = liveRoot.querySelector('[data-role=ledger]'); L.data = STAGE.data; }});
document.getElementById('play').addEventListener('click', () => WafyStageDemo.play(liveRoot, STAGE));
</script>
</body></html>
"""


def build_page():
    out = os.path.join(HERE, "index.html")
    open(out, "w", encoding="utf-8").write(page())
    print("agent page: ok")


def _browser(p):
    kw = {"executable_path": CHROMIUM} if os.path.exists(CHROMIUM) else {}
    return p.chromium.launch(**kw)


def build_states_sheet():
    """previews/states.png: the eight state cards, caught mid-motion."""
    from playwright.sync_api import sync_playwright
    os.makedirs(os.path.join(HERE, "previews"), exist_ok=True)
    with sync_playwright() as p:
        b = _browser(p)
        pg = b.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        pg.clock.install(time=0)
        pg.goto("file://" + os.path.join(HERE, "index.html"))
        pg.evaluate("document.fonts.ready")
        pg.clock.pause_at(20000)                 # stop natural time: every frame below is exact
        pg.clock.run_for(600)                    # mid-motion: the pen half way, the ripple out
        bx = pg.query_selector("#states").bounding_box()
        pg.screenshot(path=os.path.join(HERE, "previews", "states.png"), full_page=True,
                      clip={"x": bx["x"] - 48, "y": bx["y"] + 40, "width": bx["width"] + 96, "height": bx["height"] - 40})
        # the whole page, for review
        pg.clock.run_for(400)
        pg.screenshot(path=os.path.join(HERE, "previews", "index.png"), full_page=True)
        b.close()
    print("agent previews: ok")


LOOPS = [  # name, state, seconds (a whole number of every period in that state), lead-in state
    ("idle", "idle", 4.2, None),
    ("listening", "listening", 3.2, None),
    ("thinking", "thinking", 4.8, None),
    ("speaking", "speaking", 4.8, None),
    ("recorded", "recorded", 4.0, "speaking"),   # one shot: 0.6 s of speaking, then recorded to rest
]


def build_loops(fps=60, only=None):
    """loops/<name>-canvas.mp4 and loops/<name>-white.mp4, 1080x1080 H.264, rendered frame by frame."""
    from playwright.sync_api import sync_playwright
    out_dir = os.path.join(HERE, "loops")
    os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="wafy-loops-")
    step = 1000.0 / fps
    with sync_playwright() as p:
        b = _browser(p)
        for name, state, secs, lead in LOOPS:
            if only and name not in only:
                continue
            pg = b.new_page(viewport={"width": 2160, "height": 1080}, device_scale_factor=1)
            pg.clock.install(time=0)
            first = lead or state
            pg.goto(f"file://{os.path.join(HERE, 'stage.html')}?state={first}&bg=canvas,white&size=860")
            pg.evaluate("document.fonts.ready")
            pg.clock.pause_at(20000)              # from here on, time only moves when we step it
            switch_at = -1
            if lead:
                pg.clock.run_for(2400)            # the lead-in state settles, then 0.6 s of it opens the clip
                switch_at = int(0.6 * fps)
            else:
                pg.clock.run_for(int(secs * 1000 * 2))  # warm up a whole loop so the clip joins seamlessly
            frames = os.path.join(tmp, name)
            os.makedirs(frames, exist_ok=True)
            n = int(round(secs * fps))
            acc = 0.0
            for i in range(n):
                if i == switch_at:
                    pg.evaluate(f"setState('{state}')")
                pg.screenshot(path=os.path.join(frames, f"{i:05d}.png"))
                acc += step
                ms = int(acc)
                acc -= ms
                pg.clock.run_for(ms)
            pg.close()
            for bay, x in (("canvas", 0), ("white", 1080)):
                dst = os.path.join(out_dir, f"{name}-{bay}.mp4")
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(frames, "%05d.png"),
                                "-vf", f"crop=1080:1080:{x}:0,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "14",
                                "-tune", "animation", "-movflags", "+faststart", dst], check=True)
            print(f"loop {name}: ok ({n} frames)")
        b.close()
    shutil.rmtree(tmp, ignore_errors=True)


def stage_page():
    """stage-demo.html: the live stage at 1920x1080 for the pitch video. Plays on load (?autoplay=0 to hold)."""
    ST = C.AGENT_STAGE
    import json
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Wafy live stage</title>
<link rel="stylesheet" href="../tokens.css">
<style>{STAGE_CSS}
html,body{{margin:0;background:var(--color-canvas);color:var(--color-text);font-family:var(--font-sans);-webkit-font-smoothing:antialiased}}
.frame{{width:1920px;height:1080px;padding:56px 72px 64px;box-sizing:border-box;display:grid;grid-template-rows:auto 1fr;gap:36px}}
.top{{display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:12px;font-weight:700;font-size:26px;letter-spacing:-0.01em}}
.brand svg{{width:36px;height:36px}}
.top .q{{font-size:20px;color:var(--color-text-secondary);max-width:980px;text-align:right;line-height:1.4}}
.live{{grid-template-columns:500px minmax(0,1fr);gap:24px;height:100%}}
.voice{{padding:40px 36px 32px;gap:14px}} .voice .word{{font-size:16px}}
.caption .line{{font-size:23px}} .caption{{min-height:10em}}
wafy-ledger{{--wafy-type:21px}} wafy-notes{{--wafy-type:19px}} wafy-explainer{{--wafy-type:18px}} wafy-journey{{--wafy-type:17px}}
.pair{{grid-template-columns:minmax(0,.9fr) minmax(0,1.25fr);min-height:356px}}
.stagecol{{gap:18px;grid-template-rows:auto auto 1fr}} .jbox{{align-self:end}} .pair{{align-items:start}}
</style>
<script src="wafy-presence.js"></script><script src="demo-voice.js"></script><script src="wafy-stage.js"></script><script src="stage-demo.js"></script>
</head><body>
<!-- Generated by brand/agent/build_agent.py from content.AGENT_STAGE (sample data). -->
<div class="frame">
  <div class="top"><div class="brand">{mark_inline()}<span>Wafy</span></div><span class="sample">{E(ST["label"])}</span></div>
  {stage_markup(300)}
</div>
<script>
const STAGE = {json.dumps({"data": ST["data"], "script": ST["script"], "length": ST["length"]}, ensure_ascii=False)};
const root = document.querySelector('[data-stage]');
customElements.whenDefined('wafy-ledger').then(() => {{ root.querySelector('[data-role=ledger]').data = STAGE.data; }});
window.playStage = () => WafyStageDemo.play(root, STAGE);
if (new URLSearchParams(location.search).get('autoplay') !== '0') addEventListener('load', () => setTimeout(window.playStage, 400));
</script>
</body></html>
"""


# Virtual time for Web Animations: every animation (shadow roots included) is held and stepped by hand,
# so frames are exact even though a screenshot takes longer than a frame.
VT_JS = """
window.__vt = { now: 0, seen: new Map() };
window.__all = () => {
  const out = new Set(document.getAnimations());
  const walk = (root) => root.querySelectorAll('*').forEach((el) => { if (el.shadowRoot) { el.shadowRoot.getAnimations().forEach((a) => out.add(a)); walk(el.shadowRoot); } });
  walk(document);
  return [...out];
};
window.__hold = () => { for (const a of __all()) { if (!__vt.seen.has(a)) __vt.seen.set(a, __vt.now); if (!a.__fin && a.playbackRate !== 0) { a.playbackRate = 0; a.currentTime = __vt.now - __vt.seen.get(a); } } };
window.__step = async (ms) => {
  __vt.now += ms;
  for (const a of __all()) {
    if (!__vt.seen.has(a)) __vt.seen.set(a, __vt.now - ms);
    if (a.__fin) continue;
    const t = __vt.now - __vt.seen.get(a);
    const end = a.effect ? a.effect.getComputedTiming().endTime : Infinity;
    if (end !== Infinity && t >= end) { a.__fin = 1; a.playbackRate = 1; a.currentTime = end; }
    else { a.playbackRate = 0; a.currentTime = t; }
  }
  for (let i = 0; i < 8; i++) await Promise.resolve();
  __hold();
};
"""


def build_stage(fps=30, video=True):
    """previews/stage.png (a moment mid-conversation) and loops/stage-demo.mp4 (the 20 s run, 1920x1080)."""
    from playwright.sync_api import sync_playwright
    path = os.path.join(HERE, "stage-demo.html")
    open(path, "w", encoding="utf-8").write(stage_page())
    out_dir = os.path.join(HERE, "loops"); os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="wafy-stage-")
    step = 1000.0 / fps
    with sync_playwright() as p:
        b = _browser(p)
        pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        pg.clock.install(time=0)
        pg.goto("file://" + path + "?autoplay=0")
        pg.evaluate("document.fonts.ready")
        pg.add_script_tag(content=VT_JS)
        pg.clock.pause_at(20000)
        pg.clock.run_for(500)
        pg.evaluate("__step(500)")
        pg.evaluate("() => { window.playStage(); }")   # (a returned function would be invoked by evaluate)
        n = int(round(C.AGENT_STAGE["length"] * fps))
        still_at = int(10.2 * fps)
        acc = 0.0
        for i in range(n):
            if video or i == still_at:
                pg.screenshot(path=os.path.join(tmp, f"{i:05d}.png"))
            if i == still_at:
                shutil.copy(os.path.join(tmp, f"{i:05d}.png"), os.path.join(HERE, "previews", "stage.png"))
                if not video:
                    break
            acc += step; ms = int(acc); acc -= ms
            pg.clock.run_for(ms)
            pg.evaluate(f"__step({ms})")
        b.close()
    if video:
        dst = os.path.join(out_dir, "stage-demo.mp4")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "%05d.png"),
                        "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-tune", "animation",
                        "-movflags", "+faststart", dst], check=True)
        print(f"stage demo: ok ({n} frames)")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "agent"
    if what == "agent":
        build_page()
        build_states_sheet()
    elif what == "agent-loops":
        build_loops(only=sys.argv[2:] or None)
    elif what == "agent-stage":
        build_stage(video="--still" not in sys.argv)
