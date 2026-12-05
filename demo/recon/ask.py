"""Write the Wafy agent console: pick an ask, answer Wafy by voice or by text.

One ElevenLabs agent, two ways in. The Voice tab and the Text tab share one transcript and talk to
the agent through the pinned @elevenlabs/client SDK; the pinned widget is the fallback.
The page must be served over HTTPS (or localhost) for the microphone to work.
It is self-contained apart from those two scripts: the Wafy tokens, fonts, logo and the
<wafy-presence> element are inlined from recon/assets (synced from brand/ by brand/sync_demo.py).
"""

from __future__ import annotations

import html
import json
import os
import re
from datetime import date
from pathlib import Path

from recon import assets
from recon.data import BankLine, BookEntry, load_bank, load_books, name_similarity
from recon.money import fmt
from recon.store import read_results

DEFAULT_AGENT_ID = "agent_4001m918tzwnfaj901z2d9t5nkej"
# Pinned, so a new release cannot break the demo. SDK_INTEGRITY is the sha384 of that exact file.
SDK_SRC = "https://cdn.jsdelivr.net/npm/@elevenlabs/client@1.37.1/dist/lib.iife.js"
SDK_INTEGRITY = "sha384-d/8yGQY+hhf9z59egm0ijEXdmzEmcnCAEWHJsAPYDfVAlmU0cI6Ziq0aiMi+Klfh"
WIDGET_SRC = "https://unpkg.com/@elevenlabs/convai-widget-embed@0.27.1"  # fallback only, loaded on request
VOICE_CONNECTION = "webrtc"  # tried first for voice; the console retries once with the other type

# voice/test.html: one fixed line from the practice set (B003), so the call can be tried with no run.
TEST_ASK = {
    "line_id": "B003",
    "question": "I've got a payment of £25,393 to Ashcombe Digital on the 28th of January that I can't match "
                "to anything in the books. Do you know what it was for?",
    "date": "2026-01-28",
    "description": "ASHCOMBE DIGITAL",
    "amount": "£25,393.00",
}
TEST_NOTE = ("A fixed test line, no run needed. For the real questions from a run, use "
             "<code>recon ask</code>, which writes <code>index.html</code> here.")

TRUST = ("Wafy is an AI assistant. It asks; it never guesses. "
         "A person in finance approves every answer before anything is recorded.")

CSS = """
:root { --page-max: var(--content-max); --dur-msg: calc(var(--dur-hover) * 1.2); --panel-h: clamp(27rem, 58vh, 34rem); }
[hidden] { display: none !important; }
main { padding-block: var(--space-12) var(--space-24); }
.kicker { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3);
  color: var(--color-text-secondary); font-size: var(--fs-meta); font-weight: 500; }
.kicker .fig { color: var(--color-text); font-weight: 600; }
h1 { font-size: var(--fs-section); line-height: 1.05; letter-spacing: var(--tracking-tight); margin-top: var(--space-5); text-wrap: balance; }

/* The console: the question on the left, the agent on the right. */
.console { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 30rem); column-gap: var(--space-12); align-items: start;
  grid-template-areas: "head agent" "scene agent" "ask agent" "notes agent" "journey agent" ". agent";
  grid-template-rows: auto auto auto auto auto 1fr; }
.stage-head { grid-area: head; view-transition-name: stage-head; }
.scene { grid-area: scene; margin-top: var(--space-8); view-transition-name: stage-scene; }
.ask { grid-area: ask; view-transition-name: stage-ask; }
.stage-notes { grid-area: notes; margin-top: var(--space-4); view-transition-name: stage-notes; }
.stage-journey { grid-area: journey; margin-top: var(--space-8); view-transition-name: stage-journey; }
.agent { grid-area: agent; view-transition-name: stage-agent; }
.topbar { view-transition-name: topbar; overflow-x: clip; }  /* the sticky header must never widen the page */
wafy-ledger, wafy-explainer, wafy-notes, wafy-journey { display: block; }
.scene, .stage-notes, .stage-journey { container-type: inline-size; }  /* the stage sizes its type from its column */
@media (min-width: 1024px) { wafy-ledger, wafy-explainer, wafy-notes { zoom: 1.2; }
  wafy-journey { zoom: 1.1; } }  /* the journey stays a row above 520 px of its own width */
/* One focal element changes at a time; the browser morphs the rest into place (transform and opacity). */
::view-transition-group(*) { animation-duration: calc(var(--dur-reveal) * 0.9); animation-timing-function: var(--ease); }
::view-transition-old(*), ::view-transition-new(*) { animation-duration: calc(var(--dur-reveal) * 0.6); }
::view-transition-group(topbar) { z-index: 10; }
.line { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: var(--space-6);
  padding: var(--space-6) var(--space-8);
  background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-card); }
.line__meta { color: var(--color-text-secondary); font-size: var(--fs-meta); font-variant-numeric: tabular-nums; }
.line__meta b { color: var(--color-text); font-weight: 600; }
.line__payee { font-size: var(--fs-card); font-weight: 700; line-height: 1.2; margin-top: var(--space-1); overflow-wrap: anywhere; }
.line__amount { font-size: var(--fs-subsection); font-weight: 700; letter-spacing: var(--tracking-tight);
  font-variant-numeric: tabular-nums; white-space: nowrap; text-align: end; }
.line__amount small { display: block; color: var(--color-text-secondary); font-size: var(--fs-label); font-weight: 500;
  text-transform: uppercase; letter-spacing: var(--tracking-label); }
.ask { margin: var(--space-4) 0 0; padding: var(--space-8); background: var(--color-ask-soft); border-radius: var(--radius-card); }
.ask__label { display: flex; align-items: center; gap: var(--space-2); color: var(--color-ask); font-size: var(--fs-meta); font-weight: 600; }
.ask__label svg { width: 20px; height: 20px; flex: none; color: var(--color-text); }
.ask__label svg path:last-child, .avatar svg path:last-child, wafy-presence svg path:last-child { fill: var(--color-ask); }
.ask__q { margin: var(--space-4) 0 0; font-size: var(--fs-subsection); font-weight: 500; line-height: 1.35;
  letter-spacing: -0.01em; color: var(--color-text); quotes: "\\201C" "\\201D"; }
.ask__q::before { content: open-quote; }
.ask__q::after { content: close-quote; }

/* The agent panel */
.panel { scroll-margin-block: calc(var(--space-16) + var(--space-6)) var(--space-4); display: flex; flex-direction: column; background: var(--color-surface); border: 1px solid var(--color-border);
  border-radius: var(--radius-card); box-shadow: var(--shadow-soft); overflow: hidden; overflow: clip; }
.panel__head { padding: var(--space-4) var(--space-4) 0; }
.tabs { position: relative; display: grid; grid-template-columns: 1fr 1fr; padding: var(--space-1);
  background: var(--color-surface-subtle); border-radius: var(--radius-pill); }
.tabs__thumb { position: absolute; inset-block: var(--space-1); inset-inline-start: var(--space-1); width: calc(50% - var(--space-1));
  background: var(--color-surface); border-radius: var(--radius-pill); box-shadow: var(--shadow-control);
  transition: transform var(--dur-msg) var(--ease); }
.tabs[data-active="text"] .tabs__thumb { transform: translateX(100%); }
.tab { position: relative; z-index: 1; min-height: 44px; display: inline-flex; align-items: center; justify-content: center;
  gap: var(--space-2); padding: 0 var(--space-4); border: 0; background: none; border-radius: var(--radius-pill);
  font: inherit; font-size: var(--fs-button); font-weight: 600; color: var(--color-text-secondary); cursor: pointer;
  transition: color var(--dur-state) var(--ease); }
.tab svg { width: 18px; height: 18px; flex: none; }
.tab[aria-selected="true"] { color: var(--color-text); }
.tab[aria-disabled="true"] { color: var(--color-text-muted); cursor: not-allowed; }
.tab[aria-disabled="true"] svg { opacity: 0.5; }
.tabs__hint { min-height: 1.5rem; padding-top: var(--space-1); text-align: center; color: var(--color-text-muted);
  font-size: var(--fs-label); font-weight: 500; transition: opacity var(--dur-state) var(--ease); }
.tabs__hint.is-flash { animation: nudge calc(var(--dur-reveal) * 1.2) var(--ease); }
@keyframes nudge { 30% { transform: translateX(-3px); } 60% { transform: translateX(3px); } }

.panel__body { position: relative; block-size: var(--panel-h); }
[role="tabpanel"] { block-size: 100%; }
[role="tabpanel"]:not([hidden]) { animation: panel-in var(--dur-msg) var(--ease); }
[role="tabpanel"]:focus-visible { outline-offset: -4px; border-radius: var(--radius-card); }
@keyframes panel-in { from { opacity: 0; transform: translateY(4px); } }

/* Voice */
.voice { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: var(--space-4);
  padding: var(--space-4) var(--space-6) var(--space-6); text-align: center; overflow-y: auto; }
.voice__stage { display: grid; place-items: center; flex: none; }
wafy-presence { display: inline-grid; place-items: center; }
wafy-presence:not(:defined) svg { width: 40%; height: auto; color: var(--color-text); }
.status { font-size: var(--fs-body); font-weight: 600; min-height: 1.5em; }
.captions { inline-size: 100%; min-block-size: 5.75rem; display: grid; align-content: start; gap: var(--space-2); }
.cap { margin: 0; transition: opacity var(--dur-hover) var(--ease), transform var(--dur-hover) var(--ease); }
.cap.is-out { opacity: 0; transform: translateY(4px); }
.cap--agent { color: var(--color-text); font-size: var(--fs-body); line-height: 1.45;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.cap--agent.is-hint { color: var(--color-text-muted); }
.cap--you { color: var(--color-text-secondary); font-size: var(--fs-meta);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.cap--you b { color: var(--color-text); font-weight: 600; }
.controls { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: var(--space-3); }
.live-controls { display: flex; align-items: center; gap: var(--space-3); }
.vnote { inline-size: 100%; padding: var(--space-4) var(--space-5); border-radius: var(--radius-small);
  background: var(--color-surface-subtle); text-align: start; font-size: var(--fs-meta); color: var(--color-text-secondary); }
.vnote p { margin: 0; }
.vnote .link { margin-top: var(--space-1); min-height: 44px; }

/* Hold to talk: a calm switch, and a big press-and-hold button (no long-press menu, no text selection) */
.ptt { display: inline-flex; align-items: center; gap: var(--space-3); min-height: 44px; padding: 0 var(--space-2);
  border: 0; background: none; cursor: pointer; font: inherit; font-size: var(--fs-meta); font-weight: 500; color: var(--color-text-secondary);
  border-radius: var(--radius-pill); }
.ptt__track { position: relative; inline-size: 36px; block-size: 20px; flex: none; border-radius: var(--radius-pill);
  background: var(--color-surface-subtle); box-shadow: inset 0 0 0 1px var(--color-border-control);
  transition: background-color var(--dur-hover) var(--ease), box-shadow var(--dur-hover) var(--ease); }
.ptt__knob { position: absolute; inset-block-start: 3px; inset-inline-start: 3px; inline-size: 14px; block-size: 14px;
  border-radius: var(--radius-pill); background: var(--color-text-secondary);
  transition: transform var(--dur-msg) var(--ease), background-color var(--dur-hover) var(--ease); }
.ptt[aria-pressed="true"] { color: var(--color-text); }
.ptt[aria-pressed="true"] .ptt__track { background: var(--color-action); box-shadow: none; }
.ptt[aria-pressed="true"] .ptt__knob { transform: translateX(16px); background: var(--color-on-action); }
.talk { min-inline-size: 15rem; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
.btn--ask.talk[aria-pressed="true"]:not(:disabled) { background: var(--color-action); transform: scale(0.97); box-shadow: 0 0 0 6px var(--color-ask-soft); }

/* Buttons */
.btn { display: inline-flex; align-items: center; justify-content: center; gap: var(--space-2); min-height: 52px;
  padding: 0 var(--space-6); border: 1px solid transparent; border-radius: var(--radius-pill);
  font: inherit; font-size: var(--fs-button); font-weight: 700; line-height: 1.2; cursor: pointer; white-space: nowrap;
  transition: background-color var(--dur-hover) var(--ease), border-color var(--dur-hover) var(--ease),
    box-shadow var(--dur-hover) var(--ease), transform var(--dur-state) var(--ease); }
.btn svg { width: 20px; height: 20px; flex: none; }
.btn:active:not(:disabled) { transform: scale(0.97); }
.btn:disabled { cursor: default; }
.btn--ask { background: var(--color-ask); color: var(--color-on-action); box-shadow: var(--shadow-control); }
.btn--ask:disabled { background: var(--color-ask-soft); color: var(--color-ask); box-shadow: none; }
.btn--secondary { background: var(--color-surface); color: var(--color-text); border-color: var(--color-border-control); }
.btn--compact { min-height: 44px; padding: 0 var(--space-5); }
.icon-btn { display: inline-grid; place-items: center; inline-size: 52px; block-size: 52px; padding: 0;
  border: 1px solid var(--color-border-control); border-radius: var(--radius-pill); background: var(--color-surface);
  color: var(--color-text); cursor: pointer;
  transition: background-color var(--dur-hover) var(--ease), color var(--dur-hover) var(--ease), transform var(--dur-state) var(--ease); }
.icon-btn svg { width: 22px; height: 22px; }
.icon-btn:active { transform: scale(0.95); }
.icon-btn[aria-pressed="true"] { background: var(--color-action); border-color: var(--color-action); color: var(--color-on-action); }
.icon-btn .when-on, .icon-btn[aria-pressed="true"] .when-off { display: none; }
.icon-btn[aria-pressed="true"] .when-on { display: block; }
.link { display: inline-flex; align-items: center; min-height: 44px; padding: 0; border: 0; background: none; cursor: pointer;
  font: inherit; font-weight: 600; color: var(--color-text); text-decoration: underline; text-underline-offset: 3px;
  text-decoration-thickness: 1px; }
@media (hover: hover) {
  .btn--ask:hover:not(:disabled) { background: var(--color-ask-strong); }
  .btn--secondary:hover { box-shadow: var(--shadow-control); }
  .icon-btn:hover:not([aria-pressed="true"]) { background: var(--color-surface-subtle); }
  .tab:hover:not([aria-selected="true"]):not([aria-disabled="true"]) { color: var(--color-text); }
  .link:hover { text-decoration-thickness: 2px; }
}

/* Text */
.text { display: flex; flex-direction: column; }
.thread { position: relative; flex: 1; min-block-size: 0; overflow-y: auto; overscroll-behavior: contain;
  padding: var(--space-4) var(--space-5); scrollbar-width: thin;
  -webkit-mask-image: linear-gradient(to bottom, transparent, black var(--space-6));
  mask-image: linear-gradient(to bottom, transparent, black var(--space-6)); }
.thread__empty { block-size: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: var(--space-3); text-align: center; padding-inline: var(--space-4); }
.thread__title { font-size: var(--fs-card); font-weight: 700; margin-top: var(--space-2); }
.thread__lead { color: var(--color-text-secondary); font-size: var(--fs-meta); max-inline-size: 22rem; margin-bottom: var(--space-3); }
.msgs { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--space-2); }
.msg, .divider, .rec, .tnote { transition: opacity var(--dur-msg) var(--ease), transform var(--dur-msg) var(--ease);
  transition-delay: calc(var(--i, 0) * 60ms); }
.is-new { opacity: 0; transform: translateY(6px); }
.msg { display: flex; align-items: flex-end; gap: var(--space-2); max-inline-size: 88%; }
.msg--agent { align-self: flex-start; }
.msg--user { align-self: flex-end; }
.msg--agent.is-grouped { padding-inline-start: calc(28px + var(--space-2)); }
.avatar { display: grid; place-items: center; inline-size: 28px; block-size: 28px; flex: none; border-radius: var(--radius-pill);
  background: var(--color-surface-subtle); color: var(--color-text); }
.avatar svg { inline-size: 16px; block-size: 16px; }
.bubble { margin: 0; padding: var(--space-2) var(--space-4); border-radius: var(--radius-small); font-size: var(--fs-body);
  line-height: 1.45; overflow-wrap: anywhere; white-space: pre-wrap; }
.msg--agent .bubble { background: var(--color-surface-subtle); color: var(--color-text); border-end-start-radius: calc(var(--radius-small) / 3); }
.msg--user .bubble { background: var(--color-action); color: var(--color-on-action); border-end-end-radius: calc(var(--radius-small) / 3); }
.msg + .msg:not(.is-grouped) { margin-top: var(--space-2); }
.divider { align-self: center; display: flex; align-items: center; gap: var(--space-2); margin-block: var(--space-2);
  color: var(--color-text-muted); font-size: var(--fs-label); font-weight: 600; text-transform: uppercase; letter-spacing: var(--tracking-label); }
.tnote { align-self: stretch; color: var(--color-error); font-size: var(--fs-meta); text-align: center; }
.typing { display: flex; align-items: center; gap: var(--space-2); margin-top: var(--space-3); color: var(--color-text-muted); font-size: var(--fs-meta); }
.chatbar { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3);
  padding: 0 var(--space-5); border-top: 1px solid var(--color-border); color: var(--color-text-secondary); font-size: var(--fs-meta); }
.chatbar .live { display: inline-flex; align-items: center; gap: var(--space-2); }
.chatbar .live::before { content: ""; inline-size: 8px; block-size: 8px; border-radius: var(--radius-pill); background: var(--color-proved); }
.composer { display: flex; align-items: flex-end; gap: var(--space-2); padding: 0 var(--space-4) var(--space-4); }
.composer textarea { flex: 1; min-inline-size: 0; min-block-size: 48px; max-block-size: 9.5rem; resize: none; margin: 0;
  padding: var(--space-3) var(--space-5); border: 1px solid var(--color-border-control); border-radius: var(--radius-card);
  background: var(--color-surface); color: var(--color-text); font: inherit; font-size: var(--fs-body); line-height: 1.4; }
.composer textarea::placeholder { color: var(--color-text-muted); }
.composer textarea:focus-visible { outline-offset: 1px; }
.send { display: grid; place-items: center; inline-size: 48px; block-size: 48px; flex: none; padding: 0; border: 0;
  border-radius: var(--radius-pill); background: var(--color-action); color: var(--color-on-action); cursor: pointer;
  transition: background-color var(--dur-hover) var(--ease), color var(--dur-hover) var(--ease), transform var(--dur-state) var(--ease); }
.send svg { inline-size: 20px; block-size: 20px; }
.send:active:not(:disabled) { transform: scale(0.94); }
.send:disabled { background: var(--color-surface-subtle); color: var(--color-text-muted); cursor: default; }
.text__foot { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--space-2) var(--space-4);
  padding: var(--space-3) var(--space-5) var(--space-4); border-top: 1px solid var(--color-border);
  color: var(--color-text-secondary); font-size: var(--fs-meta); }

/* Recorded: the answer is with finance, nothing recorded yet (the "proposed" ink outline). */
.rec { display: grid; gap: var(--space-2); inline-size: 100%; padding: var(--space-4) var(--space-5); text-align: start;
  border: 1px solid var(--color-proposed); border-radius: var(--radius-small); background: var(--color-proposed-soft);
  font-size: var(--fs-meta); color: var(--color-text-secondary); }
.rec .badge { justify-self: start; }
.rec b { color: var(--color-text); font-weight: 600; }
.voice .rec { animation: rise var(--dur-reveal) var(--ease) both; }

.panel__foot { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--space-3); padding: var(--space-1) var(--space-5);
  border-top: 1px solid var(--color-border); color: var(--color-text-secondary); font-size: var(--fs-meta); }
.trust { display: flex; align-items: flex-start; gap: var(--space-2); margin-top: var(--space-4); padding-inline: var(--space-2);
  color: var(--color-text-secondary); font-size: var(--fs-meta); line-height: 1.5; }
.trust svg { inline-size: 16px; block-size: 16px; flex: none; margin-top: 3px; color: var(--color-text); }

/* Other open questions */
.others { margin-top: var(--space-16); }
h2 { font-size: var(--fs-card); line-height: 1.2; }
.others p.lead { color: var(--color-text-secondary); font-size: var(--fs-meta); margin-top: var(--space-1); }
.others ul { list-style: none; padding: 0; margin: var(--space-5) 0 0; display: grid; gap: var(--space-3);
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 22rem), 1fr)); }
.others li:has(> button[aria-pressed="true"]) { display: none; }
.others li button { width: 100%; height: 100%; min-height: 44px; text-align: start; cursor: pointer; font: inherit; color: inherit;
  display: grid; grid-template-columns: minmax(0, 1fr) auto; grid-template-rows: auto auto 1fr auto; gap: var(--space-1) var(--space-6);
  align-items: baseline; padding: var(--space-5) var(--space-6); background: var(--color-surface); border: 1px solid var(--color-border);
  border-radius: var(--radius-card); transition: box-shadow var(--dur-hover) var(--ease), border-color var(--dur-hover) var(--ease), transform var(--dur-state) var(--ease); }
.others li button:active { box-shadow: none; transform: scale(0.99); }
@media (hover: hover) { .others li button:hover { box-shadow: var(--shadow-hover); border-color: var(--color-border-control); } }
.o-meta { color: var(--color-text-secondary); font-size: var(--fs-meta); font-variant-numeric: tabular-nums; }
.o-meta .o-id { color: var(--color-text); font-weight: 600; }
.o-payee { font-weight: 600; }
.o-amount { grid-row: 1; grid-column: 2; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.o-q { grid-column: 1 / -1; color: var(--color-text-secondary); font-size: var(--fs-meta); margin-top: var(--space-2);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.o-go { grid-column: 1 / -1; color: var(--color-ask); font-size: var(--fs-meta); font-weight: 600; margin-top: var(--space-2); }
.note { margin-top: var(--space-12); color: var(--color-text-secondary); font-size: var(--fs-meta); }
.note code, .empty code { font-size: 0.95em; background: var(--color-surface-subtle); padding: 2px var(--space-2); border-radius: var(--radius-pill); }
.empty { margin-top: var(--space-6); color: var(--color-text-secondary); }

/* Entrance: once, short, and only with JS (content is visible without it). */
.js .stage-head, .js .scene, .js .ask, .js .agent { animation: rise var(--dur-reveal) var(--ease) both; }
.js .agent { animation-delay: calc(var(--dur-state) / 2); }
@keyframes rise { from { opacity: 0; transform: translateY(8px); } }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}

@media (max-width: 1023px) {
  .console { grid-template-columns: minmax(0, 1fr); grid-template-rows: none;
    grid-template-areas: "head" "scene" "ask" "agent" "journey" "notes"; }
  .console[data-live="true"] { grid-template-areas: "head" "scene" "agent" "notes" "journey"; }
  .agent { max-inline-size: 40rem; margin-top: var(--space-8); }
  .console[data-live="true"] .agent { margin-top: var(--space-4); }
  .stage-journey { margin-top: var(--space-6); }
  .scene { scroll-margin-top: calc(var(--space-16) + var(--space-4)); }
}
@media (max-width: 767px) {
  :root { --panel-h: clamp(26rem, 64vh, 32rem); }
  .console[data-live="true"] { --panel-h: clamp(21rem, 46svh, 27rem); }
  .console[data-live="true"] h1 { display: none; }
  .scene { margin-top: var(--space-5); }
  main { padding-block: var(--space-6) var(--space-16); }
  h1 { font-size: var(--fs-subsection); margin-top: var(--space-4); }
  .line { grid-template-columns: minmax(0, 1fr); gap: var(--space-2); padding: var(--space-4) var(--space-5); }
  .line__amount { text-align: start; font-size: var(--fs-card); }
  .line__amount small { display: none; }
  .ask { padding: var(--space-5); margin-top: var(--space-3); }
  .ask__q { font-size: var(--fs-lead); margin-top: var(--space-3); }
  .panel__head { padding: var(--space-3) var(--space-3) 0; }
  .voice { padding-inline: var(--space-4); gap: var(--space-3); }
  .live-controls:has(.talk:not([hidden])) { display: grid; grid-template-columns: minmax(0, 1fr) auto; inline-size: 100%; }
  .talk { min-inline-size: 0; padding-inline: var(--space-4); white-space: normal; text-align: center; }
  .live-controls .btn--secondary { padding-inline: var(--space-4); }
  .thread { padding-inline: var(--space-4); }
  .others li button { padding: var(--space-4) var(--space-5); }
  .topbar__end { display: none; }
}
"""

# Icons: one stroke family (24 grid, 2px, round), decorative (aria-hidden).
_I = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
      'stroke-linejoin="round" aria-hidden="true" focusable="false"{cls}>{body}</svg>')
MIC = _I.format(cls="", body='<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/>')
MIC_OFF = _I.format(cls=' class="when-on"', body='<path d="M3 3l18 18"/><path d="M9 9v2a3 3 0 0 0 5.1 2.1"/>'
                    '<path d="M15 9.3V6a3 3 0 0 0-5.7-1.3"/><path d="M5 11a7 7 0 0 0 11.5 5.4"/><path d="M19 11a7 7 0 0 1-.4 2.3"/><path d="M12 18v3"/>')
MIC_ON = MIC.replace('aria-hidden="true"', 'aria-hidden="true" class="when-off"', 1)
CHAT = _I.format(cls="", body='<path d="M20 12a8 8 0 0 1-11.6 7.1L4 20l1-4.1A8 8 0 1 1 20 12z"/>')
SEND = _I.format(cls="", body='<path d="M12 19V5"/><path d="M6 11l6-6 6 6"/>')
SHIELD = _I.format(cls="", body='<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>')

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%%TITLE%%</title>
<style>%%CSS%%</style>
</head>
<body>
<header class="topbar"><div class="wrap"><div class="topbar__pill">
%%BRAND%%
<span class="topbar__tag">Prove it or ask</span>
<span class="topbar__end">%%HEADER_END%%</span>
</div></div></header>
<main class="wrap" id="main">
%%ITEMS%%
</main>
<p class="sr-only" id="announce" aria-live="polite"></p>
<template id="tpl-avatar"><span class="avatar" aria-hidden="true">%%MARK%%</span></template>
<script type="application/json" id="asks">%%ASKS_JSON%%</script>
<script type="application/json" id="cfg">%%CFG_JSON%%</script>
<script>%%PRESENCE_JS%%</script>
<script>%%STAGE_JS%%</script>
<script>%%CONSOLE_JS%%</script>
</body>
</html>
"""

# The console. Reads its data from the two JSON blocks; every string reaches the page through textContent.
CONSOLE_JS = r"""
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const asks = JSON.parse($('asks').textContent);
  const CFG = JSON.parse($('cfg').textContent);
  if (!asks.length || !$('panel')) return;
  document.documentElement.classList.add('js');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const small = matchMedia('(max-width: 767px)');
  let current = Math.max(0, Math.min(CFG.start || 0, asks.length - 1));

  // Everything the agent is told: exactly these three dynamic variables.
  function vars(i, channel) { return { line_id: asks[i].line_id, question: asks[i].question, channel: channel }; }

  const el = {
    panel: $('panel'), tablist: $('tabs'), hint: $('tabs-hint'), announce: $('announce'),
    tabs: [$('tab-voice'), $('tab-text')], panels: { voice: $('panel-voice'), text: $('panel-text') },
    presence: $('presence'), status: $('v-status'), captions: $('captions'), capAgent: $('cap-agent'),
    capYou: $('cap-you'), capYouText: $('cap-you-text'), vnote: $('v-note'),
    vnoteBody: $('v-note-body'), toText: $('v-to-text'), controls: $('v-controls'), start: $('v-start'),
    startLabel: $('v-start-label'), live: $('v-live'), mute: $('v-mute'), end: $('v-end'), vrec: $('v-rec'),
    talk: $('v-talk'), talkLabel: $('v-talk-label'), ptt: $('v-ptt'),
    thread: $('thread'), msgs: $('msgs'), empty: $('t-empty'), tstart: $('t-start'), typing: $('typing'),
    typingP: $('typing-presence'), typingLabel: $('typing-label'), chatbar: $('chatbar'), tstop: $('t-stop'),
    composer: $('composer'), input: $('t-input'), send: $('t-send'), tfoot: $('t-foot'), tfootMsg: $('t-foot-msg'),
    tagain: $('t-again'), fallback: $('fallback'), fallbackMsg: $('fallback-msg'), useWidget: $('use-widget'),
    tplAvatar: $('tpl-avatar'),
  };

  // ---- the SDK (pinned, integrity-checked), loaded once and warmed up early
  let sdkPromise = null;
  function loadSdk() {
    if (window.ElevenLabsClient && window.ElevenLabsClient.Conversation) return Promise.resolve(window.ElevenLabsClient);
    if (!sdkPromise) {
      sdkPromise = new Promise((resolve, reject) => {
        const s = document.createElement('script');
        s.src = CFG.sdk; s.async = true; s.crossOrigin = 'anonymous'; s.integrity = CFG.sdkIntegrity;
        s.onload = () => (window.ElevenLabsClient && window.ElevenLabsClient.Conversation)
          ? resolve(window.ElevenLabsClient) : reject(new Error('sdk-missing'));
        s.onerror = () => reject(new Error('sdk-load'));
        document.head.appendChild(s);
      });
      sdkPromise.catch(() => { sdkPromise = null; });
    }
    return sdkPromise;
  }
  loadSdk().catch(() => { showFallback('The live console could not load.'); });

  // ---- noisy rooms: hold to talk. ?ptt=1 forces it on (?ptt=0 off); otherwise the last choice on this device.
  function pttPreference() {
    const q = new URLSearchParams(location.search).get('ptt');
    if (q === '1' || q === '0') return q === '1';
    try { return localStorage.getItem('wafy.ptt') === '1'; } catch (e) { return false; }
  }

  // ---- one transcript model for both tabs
  const model = [];
  // phase: idle | connecting | live | ended | error | denied
  const S = { conv: null, kind: null, phase: 'idle', mode: 'listening', muted: false, recorded: false,
              awaiting: false, sending: false, echo: null, problem: null, token: 0, raf: 0,
              ptt: pttPreference(), holding: false };
  let lastAdd = 0, burst = 0;

  function add(item) {
    model.push(item);
    const now = performance.now();
    burst = now - lastAdd < 150 ? Math.min(burst + 1, 5) : 0;
    lastAdd = now;
    el.msgs.appendChild(node(item, model.length - 1, burst));
    if (item.kind === 'msg' && S.kind === 'call') caption(item);
    scrollThread();
  }

  function node(item, index, i) {
    const li = document.createElement('li');
    if (item.kind === 'msg') {
      li.className = 'msg msg--' + item.role;
      const prev = model[index - 1];
      if (prev && prev.kind === 'msg' && prev.role === item.role) li.classList.add('is-grouped');
      else if (item.role === 'agent') li.appendChild(el.tplAvatar.content.firstElementChild.cloneNode(true));
      const b = document.createElement('p');
      b.className = 'bubble';
      const who = document.createElement('span');
      who.className = 'sr-only';
      who.textContent = item.role === 'agent' ? 'Wafy: ' : 'You: ';
      b.append(who, document.createTextNode(item.text));
      li.appendChild(b);
    } else if (item.kind === 'divider') {
      li.className = 'divider';
      li.textContent = item.text;
    } else if (item.kind === 'recorded') {
      li.className = 'rec';
      li.append(recordedCard());
    } else {
      li.className = 'tnote';
      li.textContent = item.text;
    }
    li.classList.add('is-new');
    li.style.setProperty('--i', String(i || 0));
    requestAnimationFrame(() => requestAnimationFrame(() => li.classList.remove('is-new')));
    return li;
  }

  function recordedCard() {
    const f = document.createDocumentFragment();
    const badge = document.createElement('span');
    badge.className = 'badge b-proposed';
    badge.textContent = 'waiting for approval';
    const p = document.createElement('p');
    const b = document.createElement('b');
    b.textContent = 'Sent to finance for approval.';
    p.append(b, document.createTextNode(' Nothing is recorded until a person approves it.'));
    f.append(badge, p);
    return f;
  }

  function scrollThread() {
    if (el.panels.text.hidden) return;
    el.thread.scrollTo({ top: el.thread.scrollHeight, behavior: reduce.matches ? 'auto' : 'smooth' });
  }

  // Captions: the last thing Wafy said and the last thing the person said, cross-faded.
  function swap(target, text, after) {
    clearTimeout(target._t);
    if (reduce.matches) { after(text); return; }
    target.classList.add('is-out');
    target._t = setTimeout(() => { after(text); target.classList.remove('is-out'); }, 160);
  }
  function caption(item) {
    if (item.role === 'agent') {
      swap(el.capAgent, item.text, (t) => { el.capAgent.classList.remove('is-hint'); el.capAgent.textContent = t; });
    } else {
      el.capYou.hidden = false;
      swap(el.capYou, item.text, (t) => { el.capYouText.textContent = t; });
    }
  }
  function resetCaptions() {
    el.capAgent.classList.add('is-hint');
    el.capAgent.textContent = 'Wafy asks the question above, then listens.';
    el.capYou.hidden = true;
    el.capYouText.textContent = '';
  }

  function announce(text) { el.announce.textContent = ''; setTimeout(() => { el.announce.textContent = text; }, 30); }

  // ---- render everything that is not the append-only thread from S
  const PROBLEMS = {
    denied: ['Microphone blocked', 'Allow the microphone for this page (the icon in the address bar), then try again. Or answer by text.'],
    missing: ['No microphone found', 'Connect a microphone and try again, or answer by text.'],
    busy: ['The microphone is busy', 'Close other apps that use it and try again, or answer by text.'],
    insecure: ['The microphone needs a secure page', 'Open this page over HTTPS, or answer by text.'],
    error: ['Wafy could not connect', 'Try again in a moment, or answer by text.'],
  };

  function micOpen() { return S.ptt ? S.holding : !S.muted; }
  function applyMic() {  // the one place the microphone is opened or shut
    if (!S.conv || S.kind !== 'call') return;
    try { S.conv.setMicMuted(!micOpen()); } catch (e) { /* not connected yet */ }
  }
  function voiceState() {
    if (S.kind !== 'call') return 'idle';
    switch (S.phase) {
      case 'connecting': return 'connecting';
      case 'live':
        if (S.ptt && S.holding) return 'listening';  // holding while Wafy speaks is an intentional interruption
        if (S.mode === 'speaking') return 'speaking';
        if (S.sending) return 'thinking';
        if (S.recorded) return 'recorded';
        return S.ptt ? 'idle' : 'listening';
      case 'ended': return S.recorded ? 'recorded' : 'ended';
      case 'error': case 'denied': return 'error';
      default: return 'idle';
    }
  }
  function voiceStatus() {
    if (S.kind !== 'call') return 'Ready when you are';
    switch (S.phase) {
      case 'connecting': return 'Connecting…';
      case 'live':
        if (S.ptt && S.holding) return 'Listening';
        if (S.mode === 'speaking') return 'Wafy is speaking';
        if (S.sending) return 'Sending to finance…';
        if (S.ptt) return 'Muted until you hold to talk';
        if (S.muted) return 'Muted';
        return S.recorded ? 'Recorded for approval' : 'Listening';
      case 'ended': return S.recorded ? 'Recorded for approval' : 'Call ended';
      case 'denied': return (PROBLEMS[S.problem] || PROBLEMS.denied)[0];
      case 'error': return PROBLEMS.error[0];
      default: return 'Ready when you are';
    }
  }

  function render() {
    const call = S.kind === 'call', chat = S.kind === 'chat';
    const busy = S.phase === 'connecting' || S.phase === 'live';
    // voice
    el.presence.setAttribute('state', voiceState());
    el.status.textContent = voiceStatus();
    const vLive = call && S.phase === 'live';
    el.live.hidden = !vLive;
    el.start.hidden = vLive;
    el.start.disabled = call && S.phase === 'connecting';
    el.start.setAttribute('aria-busy', String(call && S.phase === 'connecting'));
    el.startLabel.textContent = !call ? 'Answer Wafy'
      : S.phase === 'connecting' ? 'Connecting…'
      : S.phase === 'ended' ? 'Start again'
      : (S.phase === 'error' || S.phase === 'denied') ? 'Try again' : 'Answer Wafy';
    const con = document.getElementById('console');  // a smaller presence on a phone while the stage is live
    const want = small.matches ? (con && con.dataset.live === 'true' ? '104' : '132') : '168';
    if (el.presence.getAttribute('size') !== want) el.presence.setAttribute('size', want);
    el.mute.hidden = S.ptt;
    el.talk.hidden = !(S.ptt && vLive);
    el.talk.setAttribute('aria-pressed', String(S.holding));
    el.talkLabel.textContent = S.holding ? 'Talking… release to send' : 'Hold to talk';
    el.ptt.setAttribute('aria-pressed', String(S.ptt));
    el.mute.setAttribute('aria-pressed', String(S.muted));
    el.mute.setAttribute('aria-label', S.muted ? 'Unmute microphone' : 'Mute microphone');
    const problem = call && (S.phase === 'denied' || S.phase === 'error') ? (PROBLEMS[S.problem] || PROBLEMS.error) : null;
    el.vnote.hidden = !problem;
    el.captions.hidden = !!problem;
    if (problem) el.vnoteBody.textContent = problem[1];
    el.vrec.hidden = !(call && S.recorded);
    // text
    const hasItems = el.msgs.childElementCount > 0;
    el.empty.hidden = hasItems || (chat && busy);
    el.typing.hidden = !(chat && (S.phase === 'connecting' || (S.phase === 'live' && (S.awaiting || S.sending))));
    el.typingP.setAttribute('state', chat && S.phase === 'connecting' ? 'connecting' : 'thinking');
    el.typingLabel.textContent = chat && S.phase === 'connecting' ? 'Connecting…'
      : S.sending ? 'Sending to finance…' : 'Wafy is thinking';
    el.chatbar.hidden = el.composer.hidden = !(chat && S.phase === 'live');
    el.tfoot.hidden = !hasItems || (chat && busy);
    el.tfootMsg.textContent = chat && S.phase === 'ended' ? (S.recorded ? 'Chat ended. Your answer is with finance.' : 'Chat ended.')
      : chat && S.phase === 'error' ? 'The chat could not connect.' : 'Continue by text?';
    el.tagain.textContent = chat && (S.phase === 'ended' || S.phase === 'error') ? 'Start again' : 'Start chat';
    if (!el.typing.hidden) scrollThread();
    // tabs: while a session is live, the other way in is locked
    const lockedTo = busy ? (call ? 'voice' : 'text') : null;
    el.tabs.forEach((t) => t.setAttribute('aria-disabled', String(!!lockedTo && t.dataset.tab !== lockedTo)));
    el.hint.textContent = lockedTo ? (call ? 'End the call to switch to text' : 'End the chat to switch to voice') : '';
    el.panel.dataset.phase = S.phase;
    el.panel.dataset.kind = S.kind || '';
    if (vLive) levels(); else stopLevels();
  }

  // ---- live levels: one rAF loop, only while a call is live
  function levels() {
    if (S.raf) return;
    const step = () => {
      S.raf = 0;
      const c = S.conv;
      if (!c || S.kind !== 'call' || S.phase !== 'live') { el.presence.level = 0; return; }
      let v = 0;
      try {
        const hearing = S.ptt ? S.holding : S.mode !== 'speaking';
        v = hearing ? (micOpen() ? c.getInputVolume() : 0) : (S.mode === 'speaking' ? c.getOutputVolume() : 0);
      } catch (e) { v = 0; }
      el.presence.level = Math.min(1, Math.sqrt(Math.max(0, Number(v) || 0)) * 1.15);
      S.raf = requestAnimationFrame(step);
    };
    S.raf = requestAnimationFrame(step);
  }
  function stopLevels() {
    if (S.raf) cancelAnimationFrame(S.raf);
    S.raf = 0;
    el.presence.level = 0;
  }

  // ---- the stage: the payment next to the books, what the person said, where the answer goes.
  // Driven by code first (connect, messages, the submit tool), so it works even if the agent never calls a tool.
  const stage = { console: $('console'), scene: $('scene'), card: $('scene-card'), ask: $('stage-ask'),
                  notesWrap: $('stage-notes'), ledger: $('ledger'), explainer: $('explainer'), notes: $('notes'), journey: $('journey') };
  const stageOK = !!(window.customElements && ['wafy-ledger', 'wafy-notes', 'wafy-journey', 'wafy-explainer']
    .every((n) => customElements.get(n)) && stage.console);
  const TOPICS = ['why_asking', 'bank_vs_books', 'bank_charge', 'approval', 'rule'];
  const STEP = { asked: 0, answering: 1, sending: 2, sent: 3 };
  let live = false, staged = 0, noteCount = 0, lastPerson = '', explainTimer = 0, settleTimer = 0;

  function morph(update) {  // one layout change, morphed by the browser; instant without support or with reduced motion
    if (reduce.matches || !document.startViewTransition) { update(); return Promise.resolve(); }
    try { return document.startViewTransition(update).finished.catch(() => {}); }
    catch (e) { update(); return Promise.resolve(); }
  }
  function ledgerData() { return asks[current].ledger; }
  function step(name) {
    const now = stage.journey.getAttribute('step') || 'asked';
    if (name === 'asked' || STEP[name] > STEP[now]) stage.journey.setAttribute('step', name);
  }
  function stageStart(token) {  // a session connected: the static card becomes the live ledger
    if (!stageOK || staged === token) return;
    staged = token;
    clearTimeout(settleTimer);
    step('asked');
    const scan = () => { stage.ledger.data = ledgerData(); stage.ledger.setAttribute('state', 'searching'); };
    const shown = live ? Promise.resolve(scan()) : morph(() => {
      live = true;
      stage.console.dataset.live = 'true';
      stage.card.hidden = true; stage.ask.hidden = true;
      stage.ledger.hidden = false; stage.explainer.hidden = true; stage.notesWrap.hidden = false;
      scan();  // one soft pass over the books, then the ledger settles itself
    });
    settleTimer = setTimeout(settle, 2400);  // a fallback if it does not
    if (small.matches) shown.then(() => stage.scene.scrollIntoView({ block: 'start', behavior: reduce.matches ? 'auto' : 'smooth' }));
  }
  function settle() {
    clearTimeout(settleTimer);
    if (stageOK && stage.ledger.getAttribute('state') === 'searching') stage.ledger.setAttribute('state', ledgerData().book ? 'difference' : 'nomatch');
  }
  function stageReset() {  // a new question starts clean: fresh elements, the static card back in place
    clearTimeout(explainTimer); clearTimeout(settleTimer);
    noteCount = 0; lastPerson = ''; staged = 0;
    if (!stageOK) return;
    for (const k of ['ledger', 'explainer', 'notes', 'journey']) {
      const old = stage[k], n = document.createElement(old.localName);
      n.id = old.id; n.hidden = old.hidden;
      old.replaceWith(n); stage[k] = n;
    }
    stage.journey.setAttribute('step', 'asked');
    bindExplainer();
    const idle = () => {
      live = false;
      stage.console.dataset.live = 'false';
      stage.card.hidden = false; stage.ask.hidden = false;
      stage.ledger.hidden = true; stage.explainer.hidden = true; stage.notesWrap.hidden = true;
    };
    if (live) morph(idle); else idle();
  }

  // What Wafy is talking about: find this line's figures in its words, tolerantly.
  const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  function norm(s) {
    return ' ' + String(s).toLowerCase().replace(/&/g, ' and ').replace(/['’.]/g, '').replace(/[^a-z0-9]+/g, ' ')
      .replace(/\b(ltd|limited|plc|llp|inc|uk|the|co)\b/g, ' ').replace(/\s+/g, ' ').trim() + ' ';
  }
  function pence(s) { const v = parseFloat(String(s).replace(/[^0-9.]/g, '')); return Number.isFinite(v) ? Math.round(v * 100) : null; }
  function mentions(text, a) {
    const L = a.ledger || {}, hits = [];
    const bank = pence(a.amount), book = L.book ? pence(L.book.amount) : null, diff = L.difference ? pence(L.difference) : null;
    const money = /£\s?\d[\d,]*(?:\.\d{1,2})?/g;
    let m;
    while ((m = money.exec(text))) {
      const v = pence(m[0]);
      if (diff !== null && v === diff) hits.push([m.index, 'difference']);
      else if (v === bank || (book !== null && v === book)) hits.push([m.index, 'amount']);
    }
    if (diff !== null) { const g = /\b(difference|gap)\b/i.exec(text); if (g) hits.push([g.index, 'difference']); }
    const words = norm(a.description).trim().split(' ').filter(Boolean);
    const key = (words.length > 2 ? words.slice(0, 2) : words).join(' ');
    const at = key ? norm(text).indexOf(' ' + key + ' ') : -1;
    if (at >= 0) hits.push([at, 'payee']);
    const d = new Date(a.date + 'T00:00:00');
    if (!isNaN(d.getTime())) {
      const day = d.getDate(), mon = MONTHS[d.getMonth()], nth = '(?:st|nd|rd|th)?';
      const re = new RegExp('\\b' + day + nth + '\\s+(?:of\\s+)?' + mon + '[a-z]*\\b|\\b' + mon + '[a-z]*\\s+(?:the\\s+)?' + day + nth + '\\b', 'i');
      const dm = re.exec(text);
      if (dm) hits.push([dm.index, 'date']);
    }
    hits.sort((x, y) => x[0] - y[0]);
    return hits.map((h) => h[1]).filter((f, i, all) => all.indexOf(f) === i);
  }
  function stageHears(role, text) {
    if (!stageOK || !live) return;
    if (role === 'agent') { mentions(text, asks[current]).forEach((f) => { try { stage.ledger.highlight(f); } catch (e) { /* ignore */ } }); }
    else { lastPerson = text; step('answering'); }
  }
  function addNote(text) {
    const t = String(text || '').replace(/\s+/g, ' ').trim().slice(0, 140);
    if (!t || !stageOK || !live) return;
    noteCount++;
    morph(() => { try { stage.notes.add(t, { source: 'person' }); } catch (e) { /* ignore */ } });
  }
  function shortNote(text) {
    const w = String(text || '').replace(/\s+/g, ' ').trim().split(' ');
    return w.length > 10 ? w.slice(0, 10).join(' ') + '…' : w.join(' ');
  }
  function stageSending() {
    if (!stageOK || !live) return;
    step('sending');
    if (!noteCount && lastPerson) addNote(shortNote(lastPerson));
  }
  function stageSent() {
    if (!stageOK || !live) return;
    settle(); step('sent');
    stage.ledger.setAttribute('state', 'held');
  }
  function explain(topic) {
    if (!stageOK || !live || TOPICS.indexOf(topic) < 0) return;
    clearTimeout(explainTimer);
    morph(() => {
      stage.ledger.hidden = true; stage.explainer.hidden = false;
      try { stage.explainer.show(topic, ledgerData()); } catch (e) { /* ignore */ }
    });
    explainTimer = setTimeout(unexplain, 14000);  // the ledger comes back on its own
  }
  function unexplain() {  // back to the ledger; the explainer's own close button ends up here too
    clearTimeout(explainTimer);
    if (!stageOK || !live || !stage.ledger.hidden) return;
    morph(() => { stage.explainer.hidden = true; stage.ledger.hidden = false; });
  }
  function bindExplainer() { stage.explainer.addEventListener('explainer-hide', unexplain); }
  if (stageOK) bindExplainer();
  const clientTools = {  // called by the agent alongside its reply; fire and forget
    show_note: (p) => { addNote(p && p.text); },
    show_explainer: (p) => { explain(p && p.topic); },
  };

  // ---- sessions
  async function micCheck() {
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return 'insecure';
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((t) => t.stop());
      return null;
    } catch (e) {
      const name = e && e.name;
      if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'missing';
      if (name === 'NotReadableError' || name === 'AbortError') return 'busy';
      return 'denied';
    }
  }
  function isPermission(e) {
    const s = String((e && (e.name + ' ' + e.message)) || e);
    return /NotAllowedError|Permission|denied/i.test(s);
  }
  function startWithin(SDK, options, ms) {
    const p = SDK.Conversation.startSession(options);
    return new Promise((resolve, reject) => {
      const t = setTimeout(() => {
        reject(new Error('timeout'));
        p.then((c) => c.endSession()).catch(() => {});  // never leave a late session running
      }, ms);
      p.then((c) => { clearTimeout(t); resolve(c); }, (e) => { clearTimeout(t); reject(e); });
    });
  }

  let conversationEarly = null;
  function options(kind, my, type) {
    const mine = () => S.token === my;
    return {
      agentId: CFG.agentId,
      connectionType: type,
      textOnly: kind === 'chat',
      dynamicVariables: vars(current, kind),
      clientTools: {
        show_note: (p) => { if (mine()) clientTools.show_note(p); },
        show_explainer: (p) => { if (mine()) clientTools.show_explainer(p); },
      },
      onConversationCreated: (c) => { if (mine()) conversationEarly = c; },
      onConnect: (p) => { if (mine() && p && p.conversationId) el.panel.dataset.conversationId = p.conversationId; },
      onStatusChange: (p) => {
        if (!mine() || !p) return;
        if (p.status === 'connected') {
          if (kind === 'call' && S.ptt && S.conv === null && conversationEarly) { try { conversationEarly.setMicMuted(true); } catch (e) { /* ignore */ } }
          stageStart(my); if (S.phase === 'connecting') { S.phase = 'live'; render(); }
        }
      },
      onModeChange: (p) => { if (!mine() || !p) return; S.mode = p.mode; render(); },
      onMessage: (m) => { if (mine()) message(m); },
      onAgentToolRequest: (r) => {
        if (!mine() || !r || r.tool_name !== 'submit_answer') return;
        S.sending = true; render();
        stageSending();
      },
      onAgentToolResponse: (r) => {
        if (!mine() || !r || r.tool_name !== 'submit_answer') return;
        S.sending = false;
        if (r.is_error) {
          add({ kind: 'note', text: 'The answer did not reach finance, so nothing was recorded.' });
        } else if (!S.recorded) {
          S.recorded = true;
          stageSent();
          add({ kind: 'recorded' });
          announce('Sent to finance for approval. Nothing is recorded until a person approves it.');
        }
        render();
      },
      onDisconnect: (d) => {
        if (!mine() || S.phase === 'connecting') return;  // a failed start is handled where it was started
        S.conv = null; S.awaiting = false; S.sending = false; S.holding = false;
        if (d && d.reason === 'error') { S.phase = 'error'; S.problem = 'error'; showFallback('The connection dropped.'); }
        else S.phase = 'ended';
        render();
        announce(S.phase === 'error' ? 'The connection dropped.' : (kind === 'call' ? 'Call ended.' : 'Chat ended.'));
      },
      onError: (msg) => { if (mine()) console.warn('wafy:', msg); },
    };
  }

  function message(m) {
    const role = m.role || (m.source === 'ai' ? 'agent' : 'user');
    const text = String(m.message || '').trim();
    if (!text) return;
    if (role === 'user' && S.kind === 'chat' && S.echo === text) { S.echo = null; return; }  // our own words, echoed
    if (role === 'agent') S.awaiting = false;
    add({ kind: 'msg', role: role === 'agent' ? 'agent' : 'user', text: text });
    stageHears(role === 'agent' ? 'agent' : 'user', text);
    render();
  }

  async function start(kind) {
    if (S.phase === 'connecting' || S.phase === 'live') return;
    let my = ++S.token;
    const opener = el.msgs.childElementCount > 0 || kind === 'call';
    Object.assign(S, { conv: null, kind: kind, phase: 'connecting', mode: 'listening', muted: false, recorded: false,
                       awaiting: kind === 'chat', sending: false, echo: null, problem: null, holding: false });
    conversationEarly = null;
    if (kind === 'call') { resetCaptions(); el.capAgent.textContent = ''; }  // the first line arrives as Wafy speaks
    if (opener) add({ kind: 'divider', text: kind === 'call' ? 'Voice call' : 'Text chat' });
    render();
    if (small.matches) el.panel.scrollIntoView({ block: 'nearest', behavior: reduce.matches ? 'auto' : 'smooth' });
    announce(kind === 'call' ? 'Connecting the call.' : 'Starting the chat.');
    if (kind === 'call') {
      const problem = await micCheck();
      if (S.token !== my) return;
      if (problem) { S.phase = 'denied'; S.problem = problem; render(); announce(PROBLEMS[problem][0]); return; }
    }
    let SDK;
    try { SDK = await loadSdk(); } catch (e) {
      if (S.token === my) fail('The live console could not load.');
      return;
    }
    const other = CFG.voiceConnection === 'webrtc' ? 'websocket' : 'webrtc';
    const types = kind === 'chat' ? ['websocket'] : [CFG.voiceConnection, other];
    let lastErr = null;
    for (const type of types) {
      if (S.token !== my) return;
      my = ++S.token;  // a fresh attempt: callbacks from an earlier attempt are ignored
      try {
        const conv = await startWithin(SDK, options(kind, my, type), 20000);
        if (S.token !== my) { conv.endSession().catch(() => {}); return; }
        S.conv = conv;
        applyMic();  // hold to talk: shut until held
        el.panel.dataset.connection = type;
        stageStart(my);
        if (S.phase === 'connecting') S.phase = 'live';
        render();
        announce(kind === 'call' ? 'Connected. Wafy will speak first.' : 'Connected.');
        if (kind === 'chat' && !el.panels.text.hidden) el.input.focus({ preventScroll: true });
        return;
      } catch (e) {
        if (S.token !== my) return;
        lastErr = e;
        console.warn('wafy: ' + type + ' start failed', e);
        if (kind === 'call' && isPermission(e)) { S.phase = 'denied'; S.problem = 'denied'; render(); return; }
      }
    }
    fail('Wafy could not connect.', lastErr);
  }

  function fail(text) {
    settle();
    S.phase = 'error'; S.problem = 'error'; S.conv = null; S.awaiting = false;
    render();
    showFallback(text);
    announce(text);
  }

  async function end() {
    const c = S.conv;
    if (!c) { S.token++; S.phase = 'ended'; S.awaiting = false; render(); return; }
    try { await c.endSession(); } catch (e) { /* already closed */ }
    if (S.conv === c) { S.conv = null; S.phase = 'ended'; S.awaiting = false; render(); }
  }

  async function stopQuietly() {  // end any session without touching the UI (its callbacks are now stale)
    const c = S.conv;
    S.token++; S.conv = null; stopLevels();
    if (c) { try { await c.endSession(); } catch (e) { /* ignore */ } }
  }

  // ---- tabs (WAI-ARIA, automatic activation, roving tabindex)
  function activate(name, focus) {
    const tab = el.tabs.find((t) => t.dataset.tab === name);
    if (!tab) return;
    if (focus) tab.focus();
    if (tab.getAttribute('aria-disabled') === 'true') {
      el.hint.classList.remove('is-flash'); void el.hint.offsetWidth; el.hint.classList.add('is-flash');
      return;
    }
    el.tabs.forEach((t) => {
      const on = t === tab;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      el.panels[t.dataset.tab].hidden = !on;
    });
    el.tablist.dataset.active = name;
    if (name === 'text') {
      requestAnimationFrame(() => { el.thread.scrollTop = el.thread.scrollHeight; });
      if (S.kind === 'chat' && S.phase === 'live' && !focus) el.input.focus({ preventScroll: true });
    }
  }
  el.tabs.forEach((t) => t.addEventListener('click', () => activate(t.dataset.tab, false)));
  el.tablist.addEventListener('keydown', (e) => {
    const i = el.tabs.indexOf(document.activeElement);
    if (i < 0) return;
    let j = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') j = (i + 1) % el.tabs.length;
    else if (e.key === 'Home') j = 0;
    else if (e.key === 'End') j = el.tabs.length - 1;
    if (j === null) return;
    e.preventDefault();
    activate(el.tabs[j].dataset.tab, true);
  });

  // ---- voice controls
  el.start.addEventListener('click', () => start('call'));
  el.end.addEventListener('click', end);
  el.mute.addEventListener('click', () => {
    if (!S.conv || S.kind !== 'call') return;
    S.muted = !S.muted;
    try { S.conv.setMicMuted(S.muted); } catch (e) { /* ignore */ }
    render();
  });
  // Hold to talk: pointer (mouse, touch, pen) on the button, or the Space bar anywhere but a text field.
  function hold(on) {
    on = !!on && S.ptt && S.kind === 'call' && S.phase === 'live';
    if (S.holding === on) return;
    S.holding = on;
    applyMic();
    render();
  }
  el.talk.addEventListener('pointerdown', (e) => {
    if (e.button !== undefined && e.button > 0) return;
    e.preventDefault();
    try { el.talk.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    hold(true);
  });
  ['pointerup', 'pointercancel', 'lostpointercapture', 'pointerleave'].forEach((n) => el.talk.addEventListener(n, () => hold(false)));
  el.talk.addEventListener('contextmenu', (e) => e.preventDefault());
  el.talk.addEventListener('click', (e) => e.preventDefault());
  function typing(t) { return !!t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)); }
  document.addEventListener('keydown', (e) => {
    if (e.code !== 'Space' || typing(e.target) || !S.ptt || S.kind !== 'call' || S.phase !== 'live') return;
    e.preventDefault();  // no page scroll, no button activation
    if (!e.repeat) hold(true);
  });
  document.addEventListener('keyup', (e) => { if (e.code === 'Space' && S.holding) { e.preventDefault(); hold(false); } });
  window.addEventListener('blur', () => hold(false));
  document.addEventListener('visibilitychange', () => { if (document.hidden) hold(false); });
  el.ptt.addEventListener('click', () => {
    S.ptt = !S.ptt; S.holding = false; S.muted = false;
    try { localStorage.setItem('wafy.ptt', S.ptt ? '1' : '0'); } catch (e) { /* private mode */ }
    applyMic();  // takes effect mid-call too
    render();
    announce(S.ptt ? 'Hold to talk is on. The microphone is off until you hold the talk button or the Space bar.'
                   : 'Hold to talk is off. The microphone is open during the call.');
  });
  el.toText.addEventListener('click', () => { S.kind = null; S.phase = 'idle'; render(); activate('text', true); });

  // ---- text controls
  el.tstart.addEventListener('click', () => start('chat'));
  el.tagain.addEventListener('click', () => start('chat'));
  el.tstop.addEventListener('click', end);
  function grow() {
    el.input.style.height = 'auto';
    el.input.style.height = Math.min(el.input.scrollHeight + 2, 152) + 'px';
  }
  el.input.addEventListener('input', () => {
    grow();
    el.send.disabled = !el.input.value.trim();
    if (S.conv && S.kind === 'chat') { try { S.conv.sendUserActivity(); } catch (e) { /* ignore */ } }
  });
  el.input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
  });
  el.composer.addEventListener('submit', (e) => { e.preventDefault(); send(); });
  function send() {
    const text = el.input.value.trim();
    if (!text || !S.conv || S.kind !== 'chat' || S.phase !== 'live') return;
    add({ kind: 'msg', role: 'user', text: text });
    stageHears('user', text);
    S.echo = text; S.awaiting = true;
    try { S.conv.sendUserMessage(text); } catch (e) { add({ kind: 'note', text: 'That message did not send. Try again.' }); S.awaiting = false; }
    el.input.value = ''; grow(); el.send.disabled = true;
    render();
  }

  // ---- fallback: the pinned ElevenLabs widget, with the same three variables
  let widgetLoaded = false;
  function showFallback(text) { el.fallbackMsg.textContent = text; el.fallback.hidden = false; }
  function mountWidget() {
    document.querySelectorAll('elevenlabs-convai').forEach((n) => n.remove());
    const w = document.createElement('elevenlabs-convai');
    w.setAttribute('agent-id', CFG.agentId);
    w.setAttribute('dynamic-variables', JSON.stringify(vars(current, 'call')));
    document.body.appendChild(w);
  }
  el.useWidget.addEventListener('click', async () => {
    await stopQuietly();
    S.kind = null; S.phase = 'idle'; render();
    if (!widgetLoaded) {
      const s = document.createElement('script');
      s.src = CFG.widget; s.async = true; s.type = 'text/javascript';
      document.body.appendChild(s);
      widgetLoaded = true;
    }
    mountWidget();
    showFallback('The standard widget is open in the corner of the page.');
    el.useWidget.hidden = true;
  });

  // ---- the question: switching ends any live session first
  const picks = Array.from(document.querySelectorAll('.others li button'));
  async function select(i) {
    if (i === current && picks[i] && picks[i].getAttribute('aria-pressed') === 'true') return;
    await stopQuietly();
    current = i;
    picks.forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
    const b = picks[i];
    if (b) {
      for (const k of ['id', 'date', 'payee', 'amount', 'q']) {
        const from = b.querySelector('.o-' + k), to = $('c-' + k);
        if (from && to) to.textContent = from.textContent;
      }
    }
    $('c-pos').textContent = String(i + 1);
    model.length = 0;
    el.msgs.replaceChildren();
    Object.assign(S, { kind: null, phase: 'idle', mode: 'listening', muted: false, recorded: false, awaiting: false, sending: false, echo: null, problem: null });
    delete el.panel.dataset.conversationId;
    stageReset();
    resetCaptions();
    render();
    if (widgetLoaded) mountWidget();
  }
  picks.forEach((b, i) => b.addEventListener('click', async () => {
    await select(i);
    window.scrollTo({ top: 0, behavior: reduce.matches ? 'auto' : 'smooth' });
    announce('Question ' + (i + 1) + ' of ' + asks.length + ': bank line ' + asks[i].line_id + '.');
  }));

  // ---- presence size follows the layout
  function size() { el.presence.setAttribute('size', small.matches ? '132' : '168'); }
  small.addEventListener('change', size);
  size();
  window.addEventListener('pagehide', () => { if (S.conv) S.conv.endSession().catch(() => {}); });

  picks.forEach((b, j) => b.setAttribute('aria-pressed', String(j === current)));
  resetCaptions();
  render();
})();
"""


def _day(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso
    return f"{d.day} {d:%b %Y}"


def _context(a: dict, pos: int, total: int) -> str:
    """The stage: the line being asked about (rendered for the start line; the script swaps it on select),
    the live ledger and explainer that replace the card during a session, the notes and the journey."""
    e = html.escape
    return (
        '<div class="stage-head">'
        '<p class="kicker"><span class="badge b-ask">ask</span>'
        f'<span>Question <span class="fig" id="c-pos">{pos + 1}</span> of <span class="fig">{total}</span></span></p>'
        '<h1 id="call-h">Wafy has one question about this payment.</h1>'
        "</div>"
        # the scene: the static card, then (live) the ledger, or for a moment an explainer; one at a time
        '<div class="scene" id="scene">'
        '<article class="line" id="scene-card" aria-label="The bank line">'
        f'<div><div class="line__meta">Bank line <b id="c-id">{e(a["line_id"])}</b> · <span id="c-date">{e(_day(a.get("date", "")))}</span></div>'
        f'<div class="line__payee" id="c-payee">{e(a.get("description", ""))}</div></div>'
        f'<div class="line__amount"><small>Amount</small><span id="c-amount">{e(a.get("amount", ""))}</span></div>'
        "</article>"
        '<wafy-ledger id="ledger" hidden></wafy-ledger>'
        '<wafy-explainer id="explainer" hidden></wafy-explainer>'
        "</div>"
        '<figure class="ask" id="stage-ask">'
        f'<figcaption class="ask__label">{assets.mark()}Wafy asks</figcaption>'
        f'<blockquote class="ask__q" id="c-q">{e(a["question"])}</blockquote>'
        "</figure>"
        '<div class="stage-notes" id="stage-notes" aria-live="polite" hidden><wafy-notes id="notes"></wafy-notes></div>'
        '<div class="stage-journey"><wafy-journey id="journey" step="asked"></wafy-journey></div>'
    )


def _agent(a: dict) -> str:
    """The agent panel: one transcript, two ways to answer (Voice | Text)."""
    mark = assets.mark()
    return (
        '<section class="agent" aria-labelledby="agent-h">'
        '<h2 class="sr-only" id="agent-h">Answer Wafy</h2>'
        '<div class="panel" id="panel" data-phase="idle">'
        '<div class="panel__head">'
        '<div class="tabs" id="tabs" role="tablist" aria-label="How to answer" data-active="voice">'
        '<span class="tabs__thumb" aria-hidden="true"></span>'
        f'<button class="tab" type="button" role="tab" id="tab-voice" data-tab="voice" aria-controls="panel-voice" aria-selected="true" tabindex="0">{MIC}Voice</button>'
        f'<button class="tab" type="button" role="tab" id="tab-text" data-tab="text" aria-controls="panel-text" aria-selected="false" tabindex="-1">{CHAT}Text</button>'
        "</div>"
        '<p class="tabs__hint" id="tabs-hint"></p>'
        "</div>"
        '<div class="panel__body">'
        # Voice
        '<div class="voice" role="tabpanel" id="panel-voice" aria-labelledby="tab-voice" tabindex="0">'
        f'<div class="voice__stage"><wafy-presence id="presence" state="idle" size="168" label="Wafy">{mark}</wafy-presence></div>'
        '<p class="status" id="v-status">Ready when you are</p>'
        '<div class="captions" id="captions">'
        '<p class="cap cap--agent is-hint" id="cap-agent">Wafy asks the question above, then listens.</p>'
        '<p class="cap cap--you" id="cap-you" hidden><b>You</b> · <span id="cap-you-text"></span></p>'
        "</div>"
        '<div class="vnote" id="v-note" hidden><p id="v-note-body"></p>'
        '<button class="link" type="button" id="v-to-text">Answer by text instead</button></div>'
        '<div class="rec" id="v-rec" hidden><span class="badge b-proposed">waiting for approval</span>'
        "<p><b>Sent to finance for approval.</b> Nothing is recorded until a person approves it.</p></div>"
        '<div class="controls" id="v-controls">'
        f'<button class="btn btn--ask" type="button" id="v-start">{MIC}<span id="v-start-label">Answer Wafy</span></button>'
        '<div class="live-controls" id="v-live" hidden>'
        f'<button class="btn btn--ask talk" type="button" id="v-talk" aria-pressed="false" aria-describedby="v-ptt-hint" hidden>{MIC}'
        '<span id="v-talk-label">Hold to talk</span></button>'
        f'<button class="icon-btn" type="button" id="v-mute" aria-pressed="false" aria-label="Mute microphone">{MIC_ON}{MIC_OFF}</button>'
        '<button class="btn btn--secondary btn--compact" type="button" id="v-end">End call</button>'
        "</div></div>"
        # noisy rooms: the mic stays shut until the person holds the button (or Space)
        '<button class="ptt" type="button" id="v-ptt" aria-pressed="false" aria-describedby="v-ptt-hint">'
        '<span class="ptt__track" aria-hidden="true"><span class="ptt__knob"></span></span>'
        '<span class="ptt__label">Noisy room · hold to talk</span></button>'
        '<p class="sr-only" id="v-ptt-hint">When on, the microphone is off unless you hold the talk button or the Space bar.</p>'
        "</div>"
        # Text
        '<div class="text" role="tabpanel" id="panel-text" aria-labelledby="tab-text" tabindex="0" hidden>'
        '<div class="thread" id="thread">'
        '<div class="thread__empty" id="t-empty">'
        f'<wafy-presence state="idle" size="96" label="Wafy">{mark}</wafy-presence>'
        '<p class="thread__title">Chat with Wafy</p>'
        f'<p class="thread__lead">Wafy asks about bank line {html.escape(a["line_id"])}. Answer in your own words; '
        "it reads your answer back before sending it.</p>"
        '<button class="btn btn--ask" type="button" id="t-start">Start chat</button>'
        "</div>"
        '<ol class="msgs" id="msgs" role="log" aria-live="polite" aria-label="Conversation with Wafy"></ol>'
        '<div class="typing" id="typing" hidden>'
        f'<wafy-presence id="typing-presence" state="thinking" size="32" label="Wafy">{mark}</wafy-presence>'
        '<span id="typing-label">Wafy is thinking</span></div>'
        "</div>"
        '<div class="chatbar" id="chatbar" hidden><span class="live">Chat open</span>'
        '<button class="link" type="button" id="t-stop">End chat</button></div>'
        '<form class="composer" id="composer" hidden>'
        '<label class="sr-only" for="t-input">Your answer</label>'
        '<textarea id="t-input" rows="1" placeholder="Type your answer" enterkeyhint="send" autocomplete="off"></textarea>'
        f'<button class="send" type="submit" id="t-send" aria-label="Send" disabled>{SEND}</button>'
        "</form>"
        '<div class="text__foot" id="t-foot" hidden><span id="t-foot-msg"></span>'
        '<button class="btn btn--secondary btn--compact" type="button" id="t-again">Start chat</button></div>'
        "</div>"
        "</div>"
        '<div class="panel__foot" id="fallback" hidden><span id="fallback-msg"></span>'
        '<button class="link" type="button" id="use-widget">Use the standard widget</button></div>'
        "</div>"
        f'<p class="trust">{SHIELD}<span>{html.escape(TRUST)}</span></p>'
        "</section>"
    )


def _ledger(a: dict) -> dict:
    """What <wafy-ledger> shows for an ask, every string formatted here: the bank line, the closest book
    entry (or None) and the gap. Screen only; never sent to the agent."""
    return {
        "bank": {"date": _day(a.get("date", "")), "payee": a.get("description", ""), "amount": a.get("amount", "")},
        "book": a.get("book"),
        "difference": a.get("difference"),
    }


def safe(value) -> str:
    """JSON that cannot close or comment out the <script> it sits in."""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _script(js: str) -> str:
    """Trusted script text for an inline <script>: no sequence that could end the element early."""
    return re.sub(r"</(script)", r"<\\/\1", js, flags=re.I).replace("<!--", "<\\!--")


def _fill(template: str, **parts: str) -> str:
    """One pass over the template, so text inside one part is never read as another placeholder."""
    return re.sub(r"%%([A-Z_]+)%%", lambda m: parts[m.group(1).lower()], template)


def build_page(asks: list[dict], agent_id: str, start: int = 0, *, title: str = "Wafy · Answer Wafy",
               note: str = "") -> str:
    """The agent console. `note` is trusted HTML (our own copy), shown under the list."""
    e = html.escape
    start = max(0, min(start, len(asks) - 1)) if asks else 0
    if asks:
        rows = []
        for a in asks:
            rows.append(
                "<li><button type=\"button\" aria-pressed=\"false\">"
                f"<span class=\"o-meta\"><span class=\"o-id\">{e(a['line_id'])}</span> · "
                f"<span class=\"o-date\">{e(_day(a.get('date', '')))}</span> · "
                f"<span class=\"o-payee\">{e(a.get('description', ''))}</span></span>"
                f"<span class=\"o-amount\">{e(a.get('amount', ''))}</span>"
                f"<span class=\"o-q\">{e(a['question'])}</span>"
                "<span class=\"o-go\">Ask this one instead</span></button></li>"
            )
        others_hidden = " hidden" if len(asks) < 2 else ""
        items = (
            '<div class="console" id="console" data-live="false">' + _context(asks[start], start, len(asks)) + _agent(asks[start]) + "</div>"
            + f'<section class="others" aria-labelledby="others-h"{others_hidden}>'
            + '<h2 id="others-h">Other open questions</h2>'
            + '<p class="lead">Lines Wafy could not prove from the books. Pick one to ask about it instead; '
              "a call or chat in progress ends first.</p>"
            + "<ul>" + "".join(rows) + "</ul></section>"
        )
        header_end = f"{len(asks)} open question{'s' if len(asks) != 1 else ''}"
    else:
        items = ('<section class="context"><h1>Nothing to ask.</h1>'
                 '<p class="empty">No open questions. Run <code>recon agent</code> first.</p></section>')
        header_end = "No open questions"
    if note:
        items += f'<p class="note">{note}</p>'

    cfg = {"agentId": agent_id, "start": start, "sdk": SDK_SRC, "sdkIntegrity": SDK_INTEGRITY,
           "widget": WIDGET_SRC, "voiceConnection": VOICE_CONNECTION}
    return _fill(
        PAGE,
        title=e(title),
        css=assets.styles(CSS),
        brand=assets.nav_brand(),
        header_end=e(header_end),
        items=items,
        mark=assets.mark(),
        asks_json=safe([dict(a, ledger=_ledger(a)) for a in asks]),
        cfg_json=safe(cfg),
        presence_js=_script(assets.presence_js()),
        stage_js=_script(assets.stage_js()),
        console_js=_script(CONSOLE_JS),
    )


def write_test_page(out: Path = Path("voice/test.html")) -> Path:
    """voice/test.html: the same console for one fixed line, with the default agent."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_page([TEST_ASK], DEFAULT_AGENT_ID, title="Wafy · Console test", note=TEST_NOTE),
                   encoding="utf-8")
    return out


# The closest book entry shown next to an ask: a similar name and an amount within about £50.
BOOK_NEAR_PENCE = 5_000
BOOK_NAME_MIN = 0.6


def closest_book(line: BankLine, books: list[BookEntry], used: set[str]) -> BookEntry | None:
    """The book entry the code would compare this line with, or None. Code picks it, not the agent:
    the most similar name, then the smallest gap, then the nearest date. Books already used by a
    cleared or proposed line are never offered again."""
    near = [
        (name_similarity(line.description, b.supplier), b) for b in books
        if b.book_id not in used and abs(line.amount_pence - b.amount_pence) <= BOOK_NEAR_PENCE
    ]
    near = [(sim, b) for sim, b in near if sim >= BOOK_NAME_MIN]
    if not near:
        return None
    return min(near, key=lambda sb: (-sb[0], abs(line.amount_pence - sb[1].amount_pence),
                                     abs((line.date - sb[1].date).days), sb[1].book_id))[1]


def collect_asks(run_dir: Path) -> list[dict]:
    """Every open question, with the bank line and (for the screen only) the closest book entry and the
    gap, all formatted here. The agent is told none of this beyond the question itself."""
    bank = {b.line_id: b for b in load_bank(run_dir / "bank.csv")}
    books_path = run_dir / "books.csv"
    books = load_books(books_path) if books_path.exists() else []
    results = read_results(run_dir / "results.csv")
    used = {b for r in results if r.status in ("cleared", "proposed") for b in r.book_ids}
    asks = []
    for r in results:
        if r.status != "ask" or r.line_id not in bank:
            continue
        line = bank[r.line_id]
        book = closest_book(line, books, used)
        gap = line.amount_pence - book.amount_pence if book else 0
        asks.append({
            "line_id": r.line_id,
            "question": r.reason,
            "date": line.date.isoformat(),
            "description": line.description,
            "amount": fmt(line.amount_pence),
            "book": {"date": _day(book.date.isoformat()), "payee": book.supplier, "amount": fmt(book.amount_pence)} if book else None,
            "difference": fmt(abs(gap)) if gap else None,
        })
    return asks


def run(run_dir: Path, line: str | None = None, out: Path = Path("voice/index.html"), agent_id: str | None = None) -> int:
    asks = collect_asks(run_dir)
    start = 0
    if line:
        ids = [a["line_id"] for a in asks]
        if line not in ids:
            print(f"ask: {line} is not an open question; open questions: {', '.join(ids) or 'none'}")
            return 1
        start = ids.index(line)
    agent_id = agent_id or os.environ.get("ELEVENLABS_AGENT_ID") or DEFAULT_AGENT_ID
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_page(asks, agent_id, start), encoding="utf-8")
    print(f"ask: wrote {out} with {len(asks)} question(s)")
    return 0
