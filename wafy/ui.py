"""The everyday chase screen: your decisions, the one message, and the proof behind a click.

Layout and motion follow the Wafy identity (brand/agent/AGENT.md): the tick is what is proved,
the blue dot is the ask, movement is a critically damped spring on transform and opacity only,
and nothing moves under prefers-reduced-motion. Every figure comes from the state it is given.
"""
from __future__ import annotations

import html
import math
from decimal import Decimal

from . import chase

e = html.escape

# x(t) = 1 - (1 + wt)e^-wt, sampled: the same spring the presence and the stage use.
SPRING = "linear(" + ", ".join(f"{1 - (1 + 8 * k / 24) * math.exp(-8 * k / 24):.4f}" for k in range(24)) + ", 1)"

TICK = ("<svg class='tick' viewBox='0 0 100 100' aria-hidden='true'><path pathLength='1' "
        "d='M12.4 65.9L30.3 83.8L62.7 45.1'/></svg>")
DOT = "<i class='dot' aria-hidden='true'></i>"

CSS = """
:root{--spring:__SPRING__}
body{background:var(--color-canvas)}
.wrap{max-width:1120px;padding:0 var(--gutter) 96px}
:focus-visible{outline:2px solid var(--color-focus);outline-offset:2px;border-radius:6px}
.bar{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:16px;padding:16px 0;margin-bottom:28px;
  background:color-mix(in srgb,var(--color-canvas) 88%,transparent);backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--color-border)}
.bar .brand svg{height:30px;width:auto;display:block}
.bar .ctx{color:var(--color-text-secondary);font-size:14px;padding-left:16px;border-left:1px solid var(--color-border)}
.bar .sp{flex:1}
.bar a.more{font-size:14px;font-weight:500;text-decoration:none;padding:8px 16px;border-radius:var(--radius-pill);border:1px solid var(--color-border);background:var(--color-surface);transition:box-shadow var(--dur-hover) var(--ease)}
.bar a.more:hover{box-shadow:var(--shadow-control)}
.shell{display:grid;grid-template-columns:264px minmax(0,1fr);gap:40px;align-items:start}
.rail{position:sticky;top:92px;display:flex;flex-direction:column;gap:4px}
.rail h2{margin:0 0 8px 12px}
.rail a{display:block;padding:12px 16px;border-radius:16px;text-decoration:none;transition:background var(--dur-state) var(--ease)}
.rail a:hover{background:var(--color-surface)}
.rail a[aria-current]{background:var(--color-surface);box-shadow:var(--shadow-soft)}
.rail .n{display:flex;align-items:center;gap:8px;font-weight:600}
.rail .n span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rail .cnt{font-size:12px;font-weight:600;min-width:22px;height:22px;line-height:22px;text-align:center;border-radius:var(--radius-pill);background:var(--color-ask);color:var(--color-on-action)}
.rail small{display:block;color:var(--color-text-secondary);font-size:13px;margin:2px 0 8px}
h2{font-size:12px;color:var(--color-text-secondary);margin:48px 0 16px;font-weight:600}
.meter{display:flex;gap:4px;height:6px}
.meter i{display:block;border-radius:3px;min-width:6px;transform-origin:left;animation:grow .9s var(--spring) both}
.meter .p{background:var(--color-proved)}.meter .y{background:var(--color-ask)}.meter .w{background:var(--color-border-control);opacity:.45}
.hero{display:flex;gap:20px;align-items:center;margin-bottom:6px}
.hero wafy-presence{flex:none;margin:-8px -4px -8px -10px}
.hero h1{font-size:clamp(28px,2.2vw + 18px,40px);letter-spacing:-.02em;margin:0;line-height:1.1}
.hero p{margin:6px 0 0;color:var(--color-text-secondary);font-size:16px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:0;background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);margin:24px 0 0;overflow:hidden}
.stat{padding:16px 24px;border-right:1px solid var(--color-border)}
.stat:last-child{border:0}
.stat b{display:flex;align-items:center;gap:8px;font-size:30px;font-variant-numeric:tabular-nums;letter-spacing:-.02em;line-height:1.1}
.stat span{display:block;color:var(--color-text-secondary);font-size:14px;margin-top:2px}
.stats .meter{grid-column:1/-1;height:4px;gap:0}
.stats .meter i{border-radius:0}
.flowhead{display:flex;align-items:center;gap:12px;margin:48px 0 16px}
.flowhead h2{margin:0;flex:1}
.flowhead button{padding:6px 16px;font-size:13px}
.flow{position:relative;background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);padding:24px 12px 20px;--p:0;--w:0px}
.flow ol{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));position:relative}
.flow li{display:flex;flex-direction:column;align-items:center;text-align:center;gap:2px;padding:0 4px;cursor:pointer;border-radius:14px}
.flow .node{position:relative;width:44px;height:44px;border-radius:50%;background:var(--color-surface);border:1.5px solid var(--color-border-control);display:grid;place-items:center;margin-bottom:10px;
  transition:border-color .3s var(--ease),background .3s var(--ease),transform .5s var(--spring)}
.flow .node .tick{font-size:20px;color:var(--color-surface)}
.flow .node .tick path{animation:none;stroke-dashoffset:1;transition:stroke-dashoffset .5s cubic-bezier(.65,0,.35,1) .1s}
.flow .node .dot{width:14px;height:14px;opacity:0;transform:scale(.3);animation:none;transition:opacity .3s var(--ease),transform .5s var(--spring)}
.flow li.on .node{background:var(--color-text);border-color:var(--color-text);transform:scale(1.06)}
.flow li.on .node .tick path{stroke-dashoffset:0}
.flow li.you.on .node{background:var(--color-surface);border-color:var(--color-ask)}
.flow li.you.on .node .dot{opacity:1;transform:none}
.flow li.you.on.clear .node{background:var(--color-proved);border-color:var(--color-proved)}
.flow li.on .node::after{content:"";position:absolute;inset:-1.5px;border-radius:50%;border:1.5px solid var(--color-text);animation:ripple 1.1s cubic-bezier(.25,1,.5,1) both}
.flow li.you.on .node::after{border-color:var(--color-ask)}
.flow b{font-size:22px;font-variant-numeric:tabular-nums;letter-spacing:-.02em;line-height:1.1;opacity:.25;transition:opacity .3s var(--ease)}
.flow .lab{font-size:13px;line-height:1.25;color:var(--color-text-secondary);opacity:.45;transition:opacity .3s var(--ease)}
.flow .kind{font-size:12px;color:var(--color-text-muted);margin-top:4px;opacity:.45;transition:opacity .3s var(--ease)}
.flow li.on b,.flow li.on .lab,.flow li.on .kind{opacity:1}
.flow li.sel .lab{color:var(--color-text);font-weight:600}
.flow .track{position:absolute;top:47px;left:calc(12px + (100% - 24px)/var(--n)/2);right:calc(12px + (100% - 24px)/var(--n)/2);height:2px;background:var(--color-border)}
.flow .track .fill{position:absolute;inset:0;background:var(--color-text);transform-origin:left;transform:scaleX(var(--p));transition:transform .55s var(--spring)}
.flow .track .run{position:absolute;top:-5px;left:-6px;width:12px;height:12px;border-radius:38%;background:var(--color-ask);transform:translateX(calc(var(--p)*var(--w)));transition:transform .55s var(--spring),opacity .3s var(--ease)}
.flow.done .run{opacity:0}
.flow .say{margin:16px 12px 0;padding:16px 16px;border-radius:14px;background:var(--color-surface-subtle);font-size:15px;min-height:1.45em}
.flow .say span{display:block;animation:rise .45s var(--spring) both}
@keyframes ripple{from{opacity:.7;transform:scale(1)}to{opacity:0;transform:scale(1.9)}}
.dot{display:inline-block;flex:none;width:.42em;height:.42em;border-radius:38%;background:var(--color-ask)}
.rows .k::first-letter,.flow .kind::first-letter,.who .role::first-letter,.fig small::first-letter,.tag::first-letter,.agent b::first-letter,.rule b::first-letter{text-transform:uppercase}
.tick{width:1em;height:1em;flex:none;overflow:visible}
.tick path{fill:none;stroke:currentColor;stroke-width:16.8;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1;animation:pen .9s cubic-bezier(.65,0,.35,1) both .2s}
.proved{color:var(--color-proved)}
.d{position:relative;background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);padding:24px 24px;margin:0 0 16px;
  animation:rise var(--dur-reveal) var(--spring) both;animation-delay:calc(var(--i,0)*70ms);transition:box-shadow var(--dur-hover) var(--ease),transform var(--dur-hover) var(--ease)}
.d:hover{box-shadow:var(--shadow-soft)}
.chip{display:inline-flex;align-items:center;gap:8px;font-size:12px;font-weight:600;padding:4px 12px;border-radius:var(--radius-pill);border:1px solid var(--color-text);margin-bottom:12px}
.chip.ask{border-color:transparent;background:var(--color-ask-soft);color:var(--color-ask-strong)}
.chip.err{border-color:transparent;background:var(--color-error-soft);color:var(--color-error)}
.d .head{display:flex;gap:16px;align-items:baseline}
.d .head b{flex:1;font-size:19px;line-height:1.25}
.d .head .amt{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.d p.why{margin:10px 0 0;color:var(--color-text-secondary);max-width:62ch}
.mine{max-width:760px}.mine h1{font-size:32px;letter-spacing:-.02em;margin:24px 0 8px;line-height:1.1}
.mine .lead{color:var(--color-text-secondary);margin:0 0 24px}.mine .d h2{font-size:18px;margin:0;line-height:1.35;text-transform:none;letter-spacing:0;color:var(--color-text)}
.mine .d .lead{margin:16px 0 0}
.ans{display:grid;gap:8px;margin-top:16px}.ans label{font-size:13px;color:var(--color-text-secondary)}.ans textarea{font:inherit;padding:12px;border:1px solid var(--color-border);border-radius:12px;background:var(--color-bg);color:var(--color-text);resize:vertical}.ans button{justify-self:start}
.said{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:16px}
.said figure{margin:0;padding:16px 16px;border-radius:16px;background:var(--color-surface-subtle)}
.said figure.not{background:var(--color-ask-soft)}
.said blockquote{margin:0 0 8px;font-size:15px}
.said figcaption{font-size:13px;color:var(--color-text-secondary);display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.said figcaption b{color:var(--color-text);font-weight:600}
.said .who-not{color:var(--color-ask-strong);font-weight:600}
.act{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px;align-items:center}
button{font:inherit;font-weight:600;padding:12px 20px;border-radius:var(--radius-pill);border:1px solid var(--color-action);background:var(--color-action);color:var(--color-on-action);cursor:pointer;
  transition:transform var(--dur-state) var(--ease),background var(--dur-state) var(--ease),box-shadow var(--dur-hover) var(--ease)}
button:hover{background:var(--color-action-hover);box-shadow:var(--shadow-control)}
button:active{transform:scale(.97)}
button.ghost{background:transparent;color:var(--color-text);border-color:var(--color-border-control)}
button.ghost:hover{background:var(--color-surface-subtle);box-shadow:none}
button[disabled]{opacity:.55;cursor:default;box-shadow:none}
.act .sp{flex:1}
details.ev>summary{list-style:none;cursor:pointer;font-size:14px;font-weight:500;color:var(--color-text-secondary);padding:8px 4px;display:inline-flex;gap:6px;align-items:center;margin:0}
details.ev>summary::-webkit-details-marker{display:none}
details.ev>summary::after{content:"";width:7px;height:7px;border-right:1.5px solid;border-bottom:1.5px solid;transform:rotate(45deg) translateY(-2px);transition:transform var(--dur-hover) var(--ease)}
details.ev[open]>summary::after{transform:rotate(225deg) translate(-2px,-1px)}
details.ev[open] .rows{animation:rise var(--dur-reveal) var(--spring) both}
.rows{margin-top:10px;border-top:1px solid var(--color-border)}
.rows>div{display:flex;gap:16px;align-items:baseline;padding:10px 0;border-bottom:1px solid var(--color-border);font-size:14px}
.rows .k{flex:none;width:92px;font-size:12px;color:var(--color-text-muted)}
.rows .v{flex:1;min-width:0;font-variant-numeric:tabular-nums}
.rows a{flex:none;font-weight:500;text-underline-offset:3px}
.d.gone{pointer-events:none}
.d .seal{position:absolute;inset:0;border-radius:inherit;background:var(--color-surface);display:flex;gap:12px;align-items:center;justify-content:center;font-weight:600;font-size:18px;opacity:0;animation:fade .25s var(--ease) forwards}
.d .seal .tick{font-size:30px}
.msg{background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);padding:24px 24px;animation:rise var(--dur-reveal) var(--spring) both .15s}
.msg .to{display:flex;align-items:center;gap:10px;font-size:14px;color:var(--color-text-secondary);margin-bottom:16px}
.msg .to b{color:var(--color-text)}
.msg .av{width:34px;height:34px;border-radius:50%;background:var(--color-surface-subtle);display:grid;place-items:center;font-weight:600;color:var(--color-text)}
.bubble{white-space:pre-wrap;font-family:var(--font-sans);font-size:15.5px;line-height:1.5;margin:0;padding:16px 16px;background:var(--color-surface-subtle);border-radius:6px 20px 20px 20px;max-width:60ch}
.msg .meta{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 0}
.msg .meta span{font-size:12.5px;padding:4px 10px;border-radius:var(--radius-pill);background:var(--color-surface-subtle);color:var(--color-text-secondary);display:inline-flex;gap:6px;align-items:center}
.msg .meta .tick{animation:none}
.sent{display:inline-flex;gap:8px;align-items:center;font-weight:500;font-size:14px}
.sent.bad{color:var(--color-error)}
.fine{font-size:13px;color:var(--color-text-secondary)}
details.fold{background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);margin:16px 0 0;overflow:hidden}
details.fold>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:16px 24px;font-weight:600}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary .c{color:var(--color-text-secondary);font-weight:500;font-variant-numeric:tabular-nums}
details.fold>summary::after{content:"";margin-left:auto;width:8px;height:8px;border-right:1.5px solid;border-bottom:1.5px solid;transform:rotate(45deg);transition:transform var(--dur-hover) var(--ease)}
details.fold[open]>summary::after{transform:rotate(225deg)}
.line{display:flex;gap:16px;align-items:center;padding:12px 24px;border-top:1px solid var(--color-border);font-size:15px}
.line .t{flex:1;min-width:0}
.line .a{font-variant-numeric:tabular-nums;font-weight:500}
.line small{width:118px;text-align:right;color:var(--color-text-muted);font-size:13px}
.line .tick{font-size:15px}.line .tick path{animation:none}
.empty{background:var(--color-surface);border:1px dashed var(--color-border-control);border-radius:var(--radius-card);padding:28px 24px;display:flex;gap:12px;align-items:center;color:var(--color-text-secondary)}
.empty .tick{font-size:22px}
.flash{margin:0 0 20px}
@keyframes rise{from{opacity:0;transform:translateY(14px)}}
@keyframes fade{to{opacity:1}}
@keyframes grow{from{transform:scaleX(0)}}
@keyframes pen{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes breathe{50%{transform:scale(1.18)}}
@media(max-width:900px){
  .flow{padding:20px 16px}
  .flow ol{grid-template-columns:1fr;gap:16px}
  .flow li{flex-direction:row;text-align:left;align-items:center;gap:10px;padding:0}
  .flow .node{margin:0;flex:none}
  .flow b{min-width:34px;text-align:right;font-size:19px}.flow .lab{flex:1;font-size:14px}.flow .kind{margin:0}
  .flow .track{top:42px;bottom:auto;left:37px;right:auto;width:2px;height:var(--w)}
  .flow .track .fill{transform-origin:top;transform:scaleY(var(--p))}
  .flow .track .run{top:-6px;left:-5px;transform:translateY(calc(var(--p)*var(--w)))}
  .flow .say{margin:16px 0 0}
  .shell{grid-template-columns:1fr;gap:20px}
  .rail{position:static;flex-direction:row;overflow-x:auto;margin:0 calc(var(--gutter)*-1);padding:0 var(--gutter) 6px;scrollbar-width:none}
  .rail h2{display:none}.rail a{flex:none;padding:10px 16px;background:var(--color-surface);border:1px solid var(--color-border)}
  .rail a[aria-current]{border-color:var(--color-text);box-shadow:none}
  .rail small,.rail .meter{display:none}
  .bar .ctx{display:none}
  .stat{padding:16px 16px}.stat b{font-size:24px}.stat span{font-size:12.5px}
  .d,.msg{padding:16px}.d .head{flex-wrap:wrap;gap:4px 16px}
  .line{padding:12px 16px}.line small{width:auto}
  .rows>div{flex-wrap:wrap;gap:2px 12px}.rows .k{width:100%}
  .act button{flex:1}.act .sp{display:none}
}
.badge{font-size:11px;font-weight:600;padding:2px 9px;border-radius:var(--radius-pill);border:1px solid currentColor;text-transform:capitalize;margin-left:8px;white-space:nowrap}
.s-conflict{color:#b42318}.s-unverified,.s-proposed{color:#b54708}.s-answered,.s-acknowledged{color:#175cd3}.s-open{color:#475467}.s-cleared{color:#067647}
details.edit{margin:10px 0}details.edit summary{cursor:pointer;font-size:13px;opacity:.8}details.edit textarea{width:100%;margin:8px 0;font:inherit;padding:8px;border-radius:8px;border:1px solid #ccc;box-sizing:border-box}
button.reject{color:#b42318;border-color:#b42318}
ol.qs{margin:12px 0 0;padding:0;list-style:none;display:grid;gap:6px}ol.qs li{display:flex;justify-content:space-between;gap:12px;font-size:13px}
a.qlink{color:inherit;text-decoration:underline dotted;cursor:pointer}a.qlink:hover{text-decoration:underline}
details.pf>summary{cursor:pointer;display:flex;gap:12px;align-items:baseline;list-style:none}details.pf[open]{background:rgba(0,0,0,.03);border-radius:10px;padding:6px 8px}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
""".replace("__SPRING__", SPRING)

JS = """
const presence = document.querySelector('wafy-presence');
const post = (form, extra) => fetch(form.getAttribute('action'), {method:'POST', headers:{'X-Wafy':'fetch'}, body:new URLSearchParams([...new FormData(form), ...extra])}).then(r => r.json());
const tick = "<svg class='tick proved' viewBox='0 0 100 100'><path pathLength='1' d='M12.4 65.9L30.3 83.8L62.7 45.1'/></svg>";
document.querySelectorAll('form.decide').forEach(f => f.addEventListener('submit', ev => {
  ev.preventDefault();
  const b = ev.submitter, card = f.closest('.d');
  f.querySelectorAll('button').forEach(x => x.disabled = true);
  if (presence) presence.state = 'thinking';
  post(f, [['action', b.value]]).then(() => {
    card.classList.add('gone');
    const seal = document.createElement('div'); seal.className = 'seal';
    seal.innerHTML = b.value === 'accept' ? tick + '<span>Signed off by you</span>' : b.value === 'edit' ? tick + '<span>Edit saved</span>' : b.value === 'reject' ? "<i class='dot'></i><span>Rejected</span>" : "<i class='dot'></i><span>Wafy will ask the client</span>";
    card.append(seal);
    if (presence) presence.state = 'recorded';
    sessionStorage.setItem('wafy-y', scrollY);
    setTimeout(() => location.replace(location.pathname + '?client=' + f.client.value), 1250);
  }).catch(() => { f.querySelectorAll('button').forEach(x => x.disabled = false); if (presence) presence.state = 'error'; });
}));
function openProof(){const t = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1))); if(!t) return;
  t.closest('details.fold')?.setAttribute('open',''); if(t.matches('details')) t.open = true; t.scrollIntoView({behavior:'smooth', block:'center'});}
addEventListener('hashchange', openProof); openProof();
document.querySelector('.rail a[aria-current]')?.scrollIntoView({block:'nearest', inline:'center'});
const flow = document.querySelector('.flow');
if (flow) {
  const lis = [...flow.querySelectorAll('li')], say = flow.querySelector('.say'), track = flow.querySelector('.track');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const tell = li => { lis.forEach(x => x.classList.toggle('sel', x === li)); say.innerHTML = '<span></span>'; say.firstChild.textContent = li.dataset.say; };
  const measure = () => {
    const a = lis[0].querySelector('.node').getBoundingClientRect(), z = lis.at(-1).querySelector('.node').getBoundingClientRect();
    const vertical = Math.abs(z.top - a.top) > Math.abs(z.left - a.left);
    flow.style.setProperty('--w', (vertical ? z.top - a.top : z.left - a.left) + 'px');
  };
  const count = (b, to) => { const t0 = performance.now(), step = t => { const k = Math.min(1, (t - t0) / 500); b.textContent = Math.round(to * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(step); }; requestAnimationFrame(step); };
  let run = 0;
  const play = () => {
    const mine = ++run; measure();
    flow.classList.remove('done'); lis.forEach(li => { li.classList.remove('on', 'sel'); li.querySelector('b').textContent = '0'; });
    flow.style.setProperty('--p', 0);
    if (presence) presence.state = 'thinking';
    const go = k => {
      if (mine !== run) return;
      flow.style.setProperty('--p', k / (lis.length - 1));
      setTimeout(() => {
        if (mine !== run) return;
        const li = lis[k]; li.classList.add('on'); count(li.querySelector('b'), +li.dataset.v); tell(li);
        if (k < lis.length - 1) setTimeout(() => go(k + 1), 620);
        else { flow.classList.add('done'); if (presence) presence.state = 'idle'; }
      }, k ? 430 : 120);
    };
    go(0);
  };
  const settle = () => { measure(); flow.style.setProperty('--p', 1); flow.classList.add('done'); lis.forEach(li => { li.classList.add('on'); li.querySelector('b').textContent = li.dataset.v; }); tell(lis.at(-1)); };
  lis.forEach(li => li.addEventListener('click', () => tell(li)));
  document.querySelector('.flowhead button').addEventListener('click', play);
  addEventListener('resize', measure);
  // play once per client per visit; afterwards show the finished flow
  const key = 'wafy-flow-' + flow.dataset.client;
  if (still || sessionStorage.getItem(key)) settle(); else { sessionStorage.setItem(key, 1); play(); }
}
const y = sessionStorage.getItem('wafy-y'); if (y) { sessionStorage.removeItem('wafy-y'); scrollTo(0, +y); }
const send = document.querySelector('form.send');
if (send) send.addEventListener('submit', ev => {
  ev.preventDefault();
  const b = send.querySelector('button'), out = send.querySelector('.sent');
  b.disabled = true; b.textContent = 'Sending…';
  if (presence) presence.state = 'connecting';
  post(send, []).then(r => {
    out.className = 'sent' + (r.ok ? '' : ' bad');
    out.innerHTML = (r.ok ? tick : '') + '<span></span>'; out.lastChild.textContent = r.msg;
    b.textContent = r.ok ? 'Send another test' : 'Try again'; b.disabled = false;
    if (presence) presence.state = r.ok ? 'recorded' : 'error';
  }).catch(() => send.submit());
});
"""


def short(text: str, n: int = 150) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def money(i: dict) -> str:
    return chase.gbp(Decimal(str(i["amount"]))) if i["amount"] is not None else ""


def meter(done: int, mine: int, waiting: int) -> str:
    parts = [("p", done), ("y", mine), ("w", waiting)]
    return "<div class='meter' aria-hidden='true'>" + "".join(
        f"<i class='{k}' style='flex:{n}'></i>" for k, n in parts if n) + "</div>"


def quote_of(r: dict, n: int = 170) -> str:
    who = r["who"].split("<")[0].strip()
    ok = r.get("verified_sender")
    return (f"<figure class='{'' if ok else 'not'}'><blockquote>“{e(short(r.get('quote') or r['text'], n))}”</blockquote>"
            f"<figcaption><b>{e(who)}</b>· {e(r['channel'])} · {r['when']:%d %b}"
            + (f" · transcribed by {e(r['transcribed_by'])}" if r.get("transcribed_by") else "")
            + ("" if ok else " · <span class='who-not'>not the client</span>") + "</figcaption></figure>")


CLIENT_STATUS = {"open": "No answer yet", "acknowledged": "Answered, document still needed", "answered": "Answered",
                 "unverified": "Answered by your assistant, not confirmed by you", "conflict": "Two different answers",
                 "proposed": "With your accountant", "cleared": "Settled", "accepted": "Settled by your accountant",
                 "still_open": "Still open", "needs_fiona": "With your accountant"}


def client_view(c: dict | None, bar_html: str) -> tuple[str, str]:
    """The client's one page: what Wafy asked, what was answered, and a box to answer or correct it in his own words."""
    if not c or not c["items"]:
        return "Wafy · Your questions", f"{bar_html}<main class='mine'><h1>No questions for you</h1><p class='lead'>Wafy has not asked you anything.</p></main>"
    yours = sum(1 for i in c["items"] for r in i["replies"] if r.get("verified_sender"))
    h = [f"{bar_html}<main class='mine'><h1>Questions from Wafy</h1><p class='lead'>{len(c['items'])} questions on your records, "
         f"{yours} answered by you. Answer in your own words, or correct what was answered for you. Your accountant checks every answer against the bank.</p>"]
    for n, i in enumerate(c["items"]):
        said = "".join(quote_of(r, 260) for r in i["replies"])
        calls = "".join(f"<figure><blockquote>“{e(short(k['said'], 260))}”</blockquote><figcaption><b>{e(k['by'])}</b>· call with Wafy · {e(k['at'])}</figcaption></figure>"
                        for k in i.get("calls", []) if k.get("said") and k["by"] == c["name"])
        d = i.get("decision")
        h.append(f"<article class='d' style='--i:{n}'><span class='chip'>{e(CLIENT_STATUS.get(i['status'], i['status']))}</span>"
                 f"<h2>{e(i['question'] or i['title'])}</h2>"
                 + (f"<div class='said'>{said}{calls}</div>" if said or calls else "<p class='lead'>No answer yet.</p>")
                 + (f"<p class='lead'>Your accountant's decision on {e(d['at'])}: {e(d['action'])}.</p>" if d else "" if i["status"] == "needs_fiona" else
                    f"<form class='ans' method='post' action='/answer'><input type='hidden' name='id' value='{e(i['id'])}'>"
                    f"<label for='a-{n}'>{'Not right? Correct it in your own words' if i['replies'] else 'Your answer'}</label>"
                    f"<textarea id='a-{n}' name='text' rows='2' required></textarea><button>Send to Wafy</button></form>") + "</article>")
    return "Wafy · Your questions", "".join(h) + "</main>"


def flow(c: dict, first: str, mine: int) -> str:
    """What Wafy did for this client, in the order it did it. Every number is counted from the run."""
    items = c["items"]
    lines, matched = c["cover"]["lines"], c["cover"]["with_document"]
    extra = sum(1 for i in items if i["origin"] == "found by Wafy")
    closed = sum(1 for i in items if i["status"] == "cleared")
    records = sum(len(i.get("research", [])) for i in items)
    spared = sum(1 for i in items if i.get("route", {}).get("to") == "reviewer")
    asks, held = len(c["ask_now"]), len(c["ask_later"])
    plural = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    steps = [
        ("code", lines or len(items), "payments read" if lines else "open questions",
         f"Read {lines} card and debit payments and every receipt. {matched} already match a document to the penny."
         if lines else f"Read the firm's query list: {plural(len(items), 'open question')} for this client."),
        ("code", len(items), "things to chase",
         f"Found {plural(len(items), 'thing')} with no paperwork" + (f", {extra} of them not on the firm's list." if extra else ".")),
        ("code", c["replies_read"], "replies read",
         f"Read {plural(c['replies_read'], 'new message')}: chats, photos, voice notes and emails. "
         + (f"{plural(closed, 'receipt')} matched to the penny and closed." if closed else "None closed an item on its own.")),
        ("code", records, "firm records found",
         f"Looked in last quarter's books, the working papers and the client profile before asking anyone: {plural(records, 'record')} found."),
        ("AI", spared, "kept from the client",
         (f"Decided who to ask. {plural(spared, 'item')} went to you instead of {first}, because the firm's records already explain "
          f"{'it' if spared == 1 else 'them'}." if spared else f"Decided who to ask. Nothing on file answers these, so they go to {first}.")
         + " Code checked the records exist."),
        ("AI", asks, f"question{'' if asks == 1 else 's'} for {first}",
         f"Wrote one short message with {plural(asks, 'question')}" + (f" and held {held} small ones back" if held else "")
         + ". Code checked every amount in it."),
        ("you", mine, "need you",
         f"{plural(mine, 'decision')} for you. Wafy never accepts a spoken answer or an unknown sender on its own."
         if mine else "Nothing needs you right now. Wafy never accepts a spoken answer or an unknown sender on its own."),
    ]
    lis = "".join(
        f"<li class='{'you' + ('' if mine else ' clear') if kind == 'you' else ''}' data-v='{v}' data-say='{e(say)}'>"
        f"<span class='node'>{DOT if kind == 'you' and mine else TICK}</span><b>{v}</b><span class='lab'>{e(lab)}</span>"
        f"<span class='kind'>{'you' if kind == 'you' else kind}</span></li>" for kind, v, lab, say in steps)
    return ("<div class='flowhead'><h2>What Wafy did this week</h2><button class='ghost' type='button'>Replay</button></div>"
            f"<section class='flow' style='--n:{len(steps)}' data-client='{e(c['folder'])}' aria-label='What Wafy did this week'>"
            f"<div class='track'><i class='fill'></i><i class='run'></i></div><ol>{lis}</ol>"
            f"<p class='say' aria-live='polite'><span>{e(steps[-1][3])}</span></p></section>")


def found_block(c: dict, raw_link) -> str:
    """What the gap rules found in the raw files, next to the firm's own list."""
    g = c.get("gaps")
    if not g:
        return ""
    rows = "".join(f"<div><span class='k'>Rule {e(i['rule'])}</span><span class='v'>{e(i['rule_text'].capitalize())}: {e(short(i.get('asked_question') or i['question'], 110))}"
                   f"</span>{raw_link(i['evidence'][0], 'Open')}</div>" for i in c["items"] if i.get("findings"))
    rows += "".join(f"<div><span class='k'>Not asked</span><span class='v'>{e(x['title'])}, {chase.gbp(x['amount'])}. {e(x['why'])}</span>"
                    f"{raw_link(x['evidence'][0], 'Open')}</div>" for x in g["extra"])
    return (f"<details class='ev found'><summary>{TICK}{e(g['summary'])}</summary><div class='rows'>{rows}</div></details>")


def still_open(i: dict, raw_link) -> str:
    """Why an item is still open after a reply, and the check behind each attached document."""
    if not i.get("note"):
        return ""
    word = {"cleared": "Cleared", "duplicate": "Duplicate", "no match": "No match"}
    rows = "".join(f"<div><span class='k'>{word[k['result']]}</span><span class='v'>{e(k['name'])}: {e(k['note'])}</span>"
                   f"{raw_link(k.get('line_source') or k['source'], 'Open')}</div>" for k in i.get("receipt_checks", []))
    rows += "".join(f"<div><span class='k'>Evidence</span><span class='v'>{e(x['label'])}</span>{raw_link(x, 'Open')}</div>" for x in i["evidence"][:6])
    return f"<details class='ev'><summary>{e(i['note'])}</summary><div class='rows'>{rows}</div></details>"


def proof_rows(i: dict, raw_link) -> str:
    rows = [f"<div><span class='k'>Found by</span><span class='v'>Rule {e(i['rule'])}: {e(i['rule_text'])}</span></div>"] if i.get("rule") else []
    rows += [f"<div><span class='k'>Statement</span><span class='v'>{e(x['label'])}</span>{raw_link(x, 'Open')}</div>"
             for x in i["evidence"][:8]]
    if len(i["evidence"]) > 8:
        rows.append(f"<div><span class='k'></span><span class='v'>and {len(i['evidence']) - 8} more lines like these</span></div>")
    cited = set(i.get("route", {}).get("cites") or [])
    rows += [f"<div><span class='k'>{e(x['kind'])}</span><span class='v'>{e(x['text'])}</span>{raw_link(x['source'], 'Open')}</div>"
             for x in i.get("research", []) if x["id"] in cited]
    rows += [f"<div><span class='k'>Message</span><span class='v'>{e(r['who'].split('<')[0].strip())}, {e(r['channel'])}, "
             f"{r['when']:%d %b %H:%M}{', transcribed by ' + e(r['transcribed_by']) if r.get('transcribed_by') else ''}</span>{raw_link(r['source'], 'Open')}</div>" for r in i["replies"]]
    rows += [f"<div><span class='k'>UK rule</span><span class='v'>{e(rule)} Check before sign-off.</span></div>"
             for rule in i.get("rule_notes", [])]
    rows += [f"<div><span class='k'>Call</span><span class='v'>{e(k['by'])} ({e(k['role'])}), {e(k['at'])} UTC: "
             f"{e(short(k['said'], 300))}</span></div>" for k in i.get("calls", [])]
    return "".join(rows)


def decision_card(i: dict, n: int, raw_link, can_decide: bool = True) -> str:
    """One thing for the reviewer: what it is, what was said, two buttons. The proof sits behind one click."""
    st = i["status"]
    body = ""
    if st == "proposed":
        chip = "<span class='chip'>Wafy suggests: no need to ask</span>"
        body = f"<p class='why'>{e(i['route']['reason'])}</p>"
        buttons = ("accept", "No need to ask"), ("ask again", "Ask the client")
    elif st == "conflict":
        chip = "<span class='chip err'>Two different answers</span>"
        body = "<div class='said'>" + "".join(quote_of(r, 120) for r in i["replies"][-2:]) + "</div>"
        buttons = ("ask again", "Ask the client to confirm"), ("accept", "Accept anyway")
    elif st == "needs_fiona":
        chip = f"<span class='chip ask'>{DOT}Outside the engagement</span>"
        body = "<div class='said'>" + quote_of(i["replies"][-1], 240) + "</div>" + f"<p class='why'>{e(i['conflict'])}</p>"
        buttons = ("confirm with client", "Ask the client to confirm himself"), ("quote separately", "I will quote separately")
    elif st == "unverified":
        chip = f"<span class='chip ask'>{DOT}Answer is not from the client</span>"
        body = "<div class='said'>" + quote_of(i["replies"][-1]) + "</div>"
        buttons = ("ask again", "Ask the client to confirm"), ("accept", "Accept anyway")
    else:
        chip = "<span class='chip'>The client answered in words</span>"
        body = "<div class='said'>" + quote_of(i["replies"][-1]) + "</div>"
        buttons = ("accept", "Accept"), ("ask again", "Ask again")
    if i.get("bank_view"):
        body += f"<p class='why'><b>Bank evidence.</b> {e(i['bank_view']['text'])} {raw_link(i['evidence'][0], 'Open the bank line')}</p>"
    if st in ("conflict", "unverified"):
        body += "".join(f"<p class='why'><b>UK rule.</b> {e(rule)}</p>" for rule in i.get("rule_notes", []))
    for k in i.get("calls", []):
        body += (f"<div class='said'><figure class='call'><blockquote>“{e(short(k['said'], 220))}”</blockquote>"
                 f"<figcaption><b>{e(k['by'])}</b>· on a call with Wafy · {e(k['at'][5:])} UTC · <span class='who-not'>words, not proof</span>"
                 "</figcaption></figure></div>")
    act = (f"<form class='decide' method='post' action='/decide'>"
           f"<input type='hidden' name='id' value='{e(i['id'])}'><input type='hidden' name='client' value='{e(i['folder'])}'>"
           f"<details class='edit'><summary>Edit the note</summary><textarea name='note' rows='2' placeholder='Your note or corrected wording (saved with the decision)'></textarea>"
           f"<button class='ghost' name='action' value='edit'>Save edit</button></details>"
           f"<div class='act'><button name='action' value='{buttons[0][0]}'>{buttons[0][1]}</button>"
           f"<button class='ghost' name='action' value='{buttons[1][0]}'>{buttons[1][1]}</button>"
           f"<button class='ghost reject' name='action' value='reject'>Reject</button></div></form>"
           if can_decide else "<p class='readonly'>Only the accountant can sign this off.</p>")
    rows = [proof_rows(i, raw_link)]
    return (f"<article class='d' id='{e(i['id'])}' style='--i:{n}'>{chip}"
            f"<div class='head'><b>{e(i['title'])}</b><span class='amt'>{money(i)}</span></div>{body}{act}"
            f"<details class='ev'><summary>See the proof</summary><div class='rows'>{''.join(rows)}</div></details></article>")


def render(s: dict, cur: str | None, flash: str, bar_html: str, raw_link, can_send: bool,
           can_decide: bool = True, tail: str = "") -> tuple[str, str]:
    c = next((x for x in s["clients"] if x["folder"] == cur), s["clients"][0])
    first = (c["contact"] or c["name"]).split()[0]
    groups = lambda x: ([i for i in x["items"] if i["status"] in ("conflict", "unverified", "needs_fiona", "answered", "proposed")],
                        [i for i in x["items"] if i["status"] in ("open", "acknowledged", "still_open")],
                        [i for i in x["items"] if i["status"] in ("cleared", "accepted")])
    rail = ["<nav class='rail' aria-label='Clients'><h2>Clients</h2>"]
    for x in s["clients"]:
        m, w, d = groups(x)
        rail.append(f"<a href='/?client={x['folder']}' {'aria-current=page' if x is c else ''}><span class='n'><span>{e(x['name'])}</span>"
                    + (f"<b class='cnt' title='need you'>{len(m)}</b>" if m else "") + "</span>"
                    f"<small>{len(d)} of {len(x['items'])} done</small>{meter(len(d), len(m), len(w))}</a>")
    if can_decide:
        rail.append("<a class='demo-go' href='/demo?step=1'>▶ Demo</a>")
    rail.append("</nav>")
    mine, waiting, done = groups(c)
    asks = len(c["ask_now"])
    main = [f"<div class='flash'>{e(flash)}</div>" if flash else "",
            f"<header class='hero'><wafy-presence state='idle' size='64' label='Wafy'></wafy-presence><div><h1>{e(c['name'])}</h1>"
            f"<p>{e(c['contact'] + ' · ') if c['contact'] and c['contact'] != c['name'] else ''}{c['replies_read']} new messages read this week</p></div></header>",
            "<section class='stats' aria-label='Summary'>"
            f"<div class='stat'><b>{DOT if mine else ''}{len(mine)}</b><span>{'need you' if can_decide else 'need the accountant'}</span></div>"
            f"<div class='stat'><b>{asks}</b><span>{'question' if asks == 1 else 'questions'} for {e(first)}</span></div>"
            f"<div class='stat'><b class='proved'>{len(done)}{TICK if done else ''}</b><span>done</span></div>"
            f"{meter(len(done), len(mine), len(waiting))}</section>",
            flow(c, first, len(mine)),
            found_block(c, raw_link),
            "<h2>Your decisions</h2>" if can_decide else "<h2>Decisions for the accountant</h2>",
            "".join(decision_card(i, n, raw_link, can_decide) for n, i in enumerate(mine))
            or f"<div class='empty'><span class='proved'>{TICK}</span>Nothing needs you for this client.</div>"]
    if asks:
        held = len(c["ask_later"])
        by_model = c["message_by"] != "template"
        main.append(
            f"<h2>Next message to {e(first)}</h2><section class='msg'><div class='to'><span class='av'>{e(first[:1])}</span>"
            f"<span>To <b>{e(c['contact'] or first)}</b> · draft</span></div><pre class='bubble'>{e(c['message'])}</pre>"
            f"<ol class='qs'>" + "".join(f"<li><a class='qlink' href='#q-{e(i['id'])}'>{e(i['title'])}</a><span>{money(i)}</span></li>"
                                          for qid in c['ask_now'] for i in c['items'] if i['id'] == qid) + "</ol>"
            f"<div class='meta'><span>{asks} {'question' if asks == 1 else 'questions'}</span>"
            + (f"<span>{held} small ones held back</span>" if held else "")
            + f"<span class='proved'>{TICK}Every amount checked by code</span>"
            + (f"<span>Worded by AI</span>" if by_model else "") + "</div>"
            f"<form class='send' method='post' action='/send'><input type='hidden' name='client' value='{e(c['folder'])}'>"
            "<input type='hidden' name='week' value='1'><div class='act'>"
            + ("<button>Send a test to our phone</button>" if can_send else "<button disabled>No test channel set</button>")
            + "<span class='sent' role='status' aria-live='polite'></span></div></form>"
            "<p class='fine'>Test only. It goes to the team's own phone, never to the client.</p></section>")
    now = set(c["ask_now"])
    if waiting:
        main.append(f"<details class='fold'><summary>Waiting on {e(first)}<span class='c'>{len(waiting)}</span></summary>" + "".join(
            f"<details class='line pf' id='q-{e(i['id'])}'><summary><span class='t'>{e(i['title'])}</span><span class='a'>{money(i)}</span>"
            f"<small>{'in this message' if i['id'] in now else 'held back'}</small></summary>{still_open(i, raw_link)}<div class='rows'>{proof_rows(i, raw_link)}</div></details>" for i in waiting) + "</details>")
    if done:
        main.append(f"<details class='fold'><summary>Done<span class='c'>{len(done)}</span></summary>" + "".join(
            f"<div class='line'><span class='proved'>{TICK}</span><span class='t'>{e(i['title'])}</span><span class='a'>{money(i)}</span>"
            f"<small>{'matched to the penny' if i['status'] == 'cleared' else 'signed off by you'}</small></div>" for i in done) + "</details>")
    body = (f"{bar_html}<div class='shell'>{''.join(rail)}<main>{''.join(main)}</main></div>"
            f"<script src='/brand/agent/wafy-presence.js'></script><script>{JS}</script>{tail}")
    return f"Wafy · {c['name']}", body
