/*
 * Wafy live stage: four elements that show what the conversation is about. One file, no dependencies.
 * Works as an ES module or a classic <script>. Spec: brand/agent/AGENT.md ("Live stage").
 *
 *   <wafy-ledger>     the payment: the bank statement next to the books
 *   <wafy-notes>      "What you told Wafy"
 *   <wafy-journey>    where the answer goes: asks, answer, sent, a person approves, a rule
 *   <wafy-explainer>  a small diagram that connects the ideas, with one or two plain sentences
 *
 * Type size follows the element's width; set --wafy-type (e.g. 20px) on an element to fix it.
 * Same motion language as <wafy-presence>: critically damped springs (no overshoot), a pen that
 * draws strokes, and the blue dot that always means "a person is asked". Motion runs on the
 * compositor through the Web Animations API (transform, opacity, stroke-dashoffset), so there is
 * no animation loop at all. Every figure comes from `data`; the copy is fixed and plain.
 */
(() => {
  if (typeof window === "undefined" || !window.customElements || customElements.get("wafy-ledger")) return;

  // ---- motion ---------------------------------------------------------------------------------
  const reduced = () => !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
  // A critically damped spring, x(t) = 1 - (1 + wt)e^-wt, sampled into a CSS linear() easing.
  const SPRING = (() => {
    const ok = window.CSS && CSS.supports && CSS.supports("transition-timing-function", "linear(0, 1)");
    if (!ok) return "cubic-bezier(0.2, 0, 0, 1)";
    const w = 8, pts = [];
    for (let i = 0; i <= 32; i++) { const t = i / 32; pts.push(i === 32 ? "1" : (1 - (1 + w * t) * Math.exp(-w * t)).toFixed(4)); }
    return `linear(${pts.join(", ")})`;
  })();
  const PEN = "cubic-bezier(0.65, 0, 0.35, 1)";      // the pen: ease-in-out, like a hand
  const FADE = "cubic-bezier(0.2, 0, 0, 1)";
  const wait = (ms) => new Promise((r) => setTimeout(r, reduced() ? 0 : ms));

  /** Animate, then commit the end state and drop the animation (nothing piles up). */
  function play(el, frames, o = {}) {
    if (!el || !el.animate) return Promise.resolve();
    const rm = reduced();
    const a = el.animate(frames, { duration: rm ? 0 : o.dur ?? 520, delay: rm ? 0 : o.delay || 0, easing: o.ease || SPRING, fill: "both" });
    return a.finished.then(() => { try { a.commitStyles(); } catch (e) { /* detached */ } a.cancel(); }, () => {});
  }
  const enter = (el, o = {}) => play(el, [{ opacity: 0, transform: `translateY(${o.y ?? 8}px)` }, { opacity: 1, transform: "none" }], o);
  const leave = (el, o = {}) => play(el, [{ opacity: 1 }, { opacity: 0 }], { dur: 180, ease: FADE, ...o });
  /** Draw an SVG path (pathLength="1") with the pen. */
  const draw = (path, o = {}) => play(path, [{ strokeDashoffset: 1.02, opacity: 0 }, { strokeDashoffset: 1.02, opacity: 1, offset: 0.02 }, { strokeDashoffset: 0, opacity: 1 }], { dur: 700, ease: PEN, ...o });

  const h = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const S = (markup) => { const t = document.createElement("template"); t.innerHTML = markup.trim(); return t.content.firstChild; };
  const norm = (s) => String(s || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const money = (s) => { const m = String(s || "").replace(/[, ]/g, "").match(/-?\d+(\.\d+)?/); return m ? Math.abs(parseFloat(m[0])) : NaN; };

  // the brand tick (from the mark), as a stroke in a 100x100 box, for the pen
  const TICK = "M18 54L36 72L80 24";

  const BASE = `
    :host{display:block;container-type:inline-size;font-family:var(--font-sans,"Plex",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif);
      color:var(--_ink);-webkit-font-smoothing:antialiased;
      --_ink:var(--color-text,#1a1a1a);--_sec:var(--color-text-secondary,#545454);--_muted:var(--color-text-muted,#6b6b6b);
      --_ask:var(--color-ask,#2f4bd8);--_ask-soft:var(--color-ask-soft,#eef1fd);--_border:var(--color-border,#e3e3e3);
      --_surface:var(--color-surface,#fff);--_canvas:var(--color-canvas,#f7f7f7);--_subtle:var(--color-surface-subtle,#f0f0f0);
      --_proved:var(--color-proved,#216e39);--_radius:var(--radius-card,24px);--_shadow:var(--shadow-soft,0 8px 24px rgb(0 0 0/6%))}
    :host([hidden]){display:none}
    *{box-sizing:border-box}
    .card{background:var(--_surface);border-radius:var(--_radius);box-shadow:var(--_shadow);position:relative}
    .label{font-size:.72em;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--_muted)}
    .pen{fill:none;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1 2;stroke-dashoffset:0}
    .dot{display:inline-block;width:.62em;height:.62em;border-radius:32%;background:var(--_ask);flex:none}
    .breathe{animation:breathe 2.4s cubic-bezier(.45,0,.55,1) infinite}
    @keyframes breathe{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.18);opacity:.8}}
    .halo{position:absolute;inset:0;border-radius:50%;border:1.5px solid var(--_ask);animation:halo 2.4s cubic-bezier(.2,0,0,1) infinite}
    @keyframes halo{0%{transform:scale(1);opacity:.45}100%{transform:scale(2.1);opacity:0}}
    @media (prefers-reduced-motion:reduce){.breathe,.halo{animation:none}.halo{opacity:.3;transform:scale(1.5)}}
  `;

  class Base extends HTMLElement {
    constructor(css) {
      super();
      this.root = this.attachShadow({ mode: "open" });
      const st = h("style"); st.textContent = BASE + css;
      this.root.append(st);
    }
  }

  // =============================================================================================
  // <wafy-ledger>: the payment, the bank statement next to the books
  // =============================================================================================
  const LEDGER_CSS = `
    .card{font-size:var(--wafy-type,clamp(14px,2.3cqi,26px));padding:1.15em 1.2em 1.2em;display:grid;grid-template-columns:minmax(0,1fr) 1.6em;column-gap:.5em}
    .head{grid-column:1/-1;display:flex;justify-content:space-between;align-items:baseline;margin-bottom:.75em;gap:1em}
    .row{grid-column:1;min-height:3.5em;display:grid;grid-template-columns:3.9em minmax(0,1fr) auto;align-items:center;gap:.8em;
      padding:.5em .9em;border-radius:.75em;background:var(--_canvas);position:relative;overflow:hidden}
    .row.empty{background:transparent;border:1.5px dashed var(--_border)}
    .tag{font-size:.68em;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--_muted)}
    .who{min-width:0;line-height:1.25}
    .f{position:relative;display:inline-block;will-change:transform}
    .payee{font-weight:600;white-space:normal;overflow-wrap:break-word;max-width:100%;vertical-align:bottom;line-height:1.25}
    .date{display:block;width:max-content;font-size:.8em;color:var(--_muted);font-variant-numeric:tabular-nums}
    .amt{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;font-size:1.06em}
    .none{grid-column:2/-1;color:var(--_muted);font-size:.95em}
    .scan{position:absolute;inset:0;width:40%;background:linear-gradient(90deg,transparent,rgb(26 26 26/5%),transparent);transform:translateX(-100%);pointer-events:none}
    .link{grid-column:1;height:3.4em;position:relative}
    .wire{position:absolute;left:calc(2.85em - 1px);top:.25em;bottom:.25em;width:2px;border-radius:2px;background:var(--_ink);transform-origin:top}
    .wire.dashed{background:none;border-left:2px dashed var(--color-border-control,#858585);width:0}
    .link:has(.ask) .wire{bottom:1.15em}
    .link .ask{position:absolute;left:calc(2.85em - .31em + 1px);bottom:.35em;width:.62em;height:.62em}
    .link .ask .dot{position:absolute;inset:0}
    .link .msg{position:absolute;left:4.1em;top:50%;transform:translateY(-50%);font-size:.86em;color:var(--_sec);white-space:nowrap}
    .pill{position:absolute;left:4.1em;top:50%;margin-top:-1.05em;height:2.1em;display:inline-flex;align-items:center;gap:.55em;padding:0 .9em;
      border:1.5px solid var(--color-proposed,#1a1a1a);border-radius:999px;font-size:.82em;font-weight:600;white-space:nowrap;background:var(--_surface)}
    .pill .dot{width:.55em;height:.55em}
    .gap{position:absolute;right:0;top:50%;transform:translateY(-50%);color:var(--_ask);font-weight:600;font-size:.92em;white-space:nowrap;font-variant-numeric:tabular-nums}
    .brk{grid-column:2;grid-row:2/5;position:relative}
    .brk .b{position:absolute;left:0;width:.8em;top:1.75em;bottom:1.75em}
    .brk .b i{position:absolute;background:var(--_ask);border-radius:2px}
    .brk .b .t1,.brk .b .t3{left:0;right:0;height:2px;transform-origin:left}
    .brk .b .t1{top:-1px} .brk .b .t3{bottom:-1px;transform-origin:right}
    .brk .b .t2{right:0;top:-1px;bottom:-1px;width:2px;transform-origin:top}
    .hl{position:absolute;left:0;right:0;bottom:-.18em;height:2px;border-radius:2px;background:var(--_ask);transform-origin:left;transform:scaleX(0);opacity:0}
    @container (max-width:420px){.card{font-size:14px}.row{grid-template-columns:3.2em minmax(0,1fr) auto;padding:0 .7em;gap:.6em}
      .wire{left:calc(2.3em - 1px)}.link .ask{left:calc(2.3em - .31em + 1px)}.link .msg,.pill{left:3.4em}.gap{font-size:.85em}}
  `;
  const LEDGER_COPY = {
    title: "The payment", bank: "Bank", books: "Books",
    searching: "Looking through the books", nomatch: "Nothing in the books matches",
    gap: (d) => `${d} not explained`, held: "Waiting for a person to approve",
    hint: { nomatch: "On the bank statement, not in the books", difference: "In both, but not to the penny", searching: "Checking", held: "Your answer is held" },
  };

  class WafyLedger extends Base {
    static get observedAttributes() { return ["state"]; }
    constructor() {
      super(LEDGER_CSS);
      this._data = { bank: { date: "[date]", payee: "[payee]", amount: "[amount]" }, book: null, difference: null };
      this._hq = Promise.resolve();
      this._queued = new Set();
      this._token = 0;
      const c = (this.$card = h("div", "card"));
      this.$head = h("div", "head");
      this.$title = h("span", "label", LEDGER_COPY.title);
      this.$hint = h("span", "label");
      this.$hint.style.letterSpacing = "0"; this.$hint.style.textTransform = "none"; this.$hint.style.fontWeight = "500";
      this.$head.append(this.$title, this.$hint);
      this.$bank = h("div", "row bank");
      this.$link = h("div", "link");
      this.$book = h("div", "row book");
      this.$brk = h("div", "brk");
      c.append(this.$head, this.$bank, this.$link, this.$book, this.$brk);
      this.root.append(c);
    }
    connectedCallback() {
      if (!this.hasAttribute("role")) this.setAttribute("role", "group");
      if (!this.hasAttribute("aria-label")) this.setAttribute("aria-label", "The payment: bank statement and books");
      this._renderRows();
      this._go(this._resolved(), false);
    }
    get data() { return this._data; }
    set data(d) {
      this._data = { bank: (d && d.bank) || {}, book: (d && d.book) || null, difference: (d && d.difference) || null };
      if (!this.isConnected) return;
      this._renderRows();
      this._go(this._resolved(), false);
    }
    get state() { return this._state; }
    set state(v) { this.setAttribute("state", v); }
    attributeChangedCallback(n, o, v) { if (this.isConnected && v !== this._state) this._go(this._resolved(), true); }

    _resolved() {
      const a = this.getAttribute("state");
      const def = this._data.book ? "difference" : "nomatch";
      if (a === "searching" || a === "held") return a;
      if (a === "difference" && this._data.book) return "difference";
      if (a === "nomatch") return "nomatch";
      return def;
    }

    _field(cls, text) { const s = h("span", "f " + cls, text || ""); s.append(h("span", "hl")); return s; }

    _renderRows() {
      const b = this._data.bank || {};
      this.$bank.replaceChildren(h("span", "tag", LEDGER_COPY.bank), this._who(b), this._field("amt", b.amount));
      this.$bank.setAttribute("aria-label", `Bank statement: ${b.payee || ""}, ${b.date || ""}, ${b.amount || ""}`);
    }
    _who(e) { const w = h("span", "who"); w.append(this._field("payee", e.payee), this._field("date", e.date)); return w; }

    async _go(state, animate) {
      const tok = ++this._token;
      const prev = this._state;
      this._state = state;
      const d = this._data, book = d.book;
      const anim = animate && !reduced();
      this.$hint.textContent = LEDGER_COPY.hint[state] || "";

      // the books row
      const bookKind = state === "searching" ? "searching" : book ? "entry" : "none";
      if (this._bookKind !== bookKind || !animate) {
        if (anim && this._bookKind) await leave(this.$book, { dur: 140 });
        if (tok !== this._token) return;
        this._bookKind = bookKind;
        this.$book.classList.toggle("empty", bookKind !== "entry");
        if (bookKind === "entry") {
          this.$book.replaceChildren(h("span", "tag", LEDGER_COPY.books), this._who(book), this._field("amt", book.amount));
          this.$book.setAttribute("aria-label", `Books: ${book.payee || ""}, ${book.date || ""}, ${book.amount || ""}`);
        } else {
          const msg = bookKind === "searching" ? LEDGER_COPY.searching : LEDGER_COPY.nomatch;
          this.$book.replaceChildren(h("span", "tag", LEDGER_COPY.books), h("span", "none", msg));
          this.$book.setAttribute("aria-label", "Books: " + msg);
        }
        this.$book.style.opacity = "";
        if (anim || (!animate && !reduced())) enter(this.$book, { y: 6, dur: 560 });
      }

      // the connector between the two rows: solid ink when the books have a near match, dashed when not
      const dashed = state !== "difference";
      const wire = h("span", "wire" + (dashed ? " dashed" : ""));
      const kids = [wire];
      let ask = null, extra = null;
      if (state === "nomatch") { ask = h("span", "ask"); ask.append(h("i", "dot breathe")); kids.push(ask); }
      if (state === "held") { extra = h("span", "pill"); extra.append(h("i", "dot"), document.createTextNode(LEDGER_COPY.held)); kids.push(extra); }
      if (state === "difference" && d.difference) { extra = h("span", "gap", LEDGER_COPY.gap(d.difference)); kids.push(extra); }
      if (state === "held" && book && d.difference) { const g = h("span", "gap", LEDGER_COPY.gap(d.difference)); g.style.opacity = ".55"; kids.push(g); }
      this.$link.replaceChildren(...kids);
      if (dashed) enter(wire, { y: -6, dur: 520 }); else play(wire, [{ transform: "scaleY(0)" }, { transform: "scaleY(1)" }], { dur: 600, ease: PEN });
      if (ask) enter(ask, { y: -10, dur: 640, delay: 260 });
      if (extra) enter(extra, { y: 6, dur: 560, delay: 200 });

      // the gap bracket, from one amount to the other
      const showBrk = !!(book && d.difference && (state === "difference" || state === "held"));
      if (showBrk && !this._brkOn) {
        // the pen draws the bracket in one movement: out from the bank amount, down, back to the books amount
        const s = S(`<span class="b" aria-hidden="true"><i class="t1"></i><i class="t2"></i><i class="t3"></i></span>`);
        this.$brk.replaceChildren(s);
        const [t1, t2, t3] = s.children;
        for (const t of s.children) t.style.opacity = "0";
        play(t1, [{ transform: "scaleX(0)", opacity: 1 }, { transform: "scaleX(1)", opacity: 1 }], { dur: 180, ease: "cubic-bezier(0.65,0,1,1)", delay: 240 });
        play(t2, [{ transform: "scaleY(0)", opacity: 1 }, { transform: "scaleY(1)", opacity: 1 }], { dur: 560, ease: "linear", delay: 420 });
        play(t3, [{ transform: "scaleX(0)", opacity: 1 }, { transform: "scaleX(1)", opacity: 1 }], { dur: 220, ease: "cubic-bezier(0,0,0.35,1)", delay: 980 });
      } else if (!showBrk && this._brkOn) {
        const s = this.$brk.firstChild;
        if (s) leave(s).then(() => { if (!this._brkOn) this.$brk.replaceChildren(); });
      }
      this._brkOn = showBrk;
      if (showBrk) this.$brk.firstChild.style.opacity = state === "held" ? ".55" : "";

      // searching: one soft pass over the books, then settle
      if (state === "searching") {
        const band = h("span", "scan");
        this.$book.append(band);
        play(wire, [{ transform: "scaleY(0)", opacity: 0 }, { transform: "scaleY(1)", opacity: 1 }], { dur: 1100, ease: PEN });
        await play(band, [{ transform: "translateX(-100%)" }, { transform: "translateX(260%)" }], { dur: 1500, ease: PEN, delay: 150 });
        band.remove();
        await wait(150);
        if (tok !== this._token || this.getAttribute("state") !== "searching") return;
        this._go(this._data.book ? "difference" : "nomatch", true);
        this.dispatchEvent(new CustomEvent("ledger-settled", { bubbles: true, composed: true, detail: { state: this._state } }));
      }
      void prev;
    }

    /** A calm blue underline sweep and lift on one field. Calls queue; they never strobe. */
    highlight(field) {
      if (!["amount", "payee", "date", "difference"].includes(field) || this._queued.has(field)) return this._hq;
      this._queued.add(field);
      this._hq = this._hq.then(async () => {
        this._queued.delete(field);
        const sel = field === "amount" ? ".amt" : field === "difference" ? ".gap" : "." + field;
        const els = [...this.root.querySelectorAll(sel)].filter((e) => e.isConnected && getComputedStyle(e).display !== "none");
        if (!els.length) return;
        const runs = els.map(async (el, i) => {
          if (field === "difference") {
            await play(el, [{ transform: "translateY(-50%)" }, { transform: "translateY(calc(-50% - .14em))" }], { dur: 420, delay: i * 120 });
            await wait(520);
            return play(el, [{ transform: "translateY(calc(-50% - .14em))" }, { transform: "translateY(-50%)" }], { dur: 520 });
          }
          const line = el.querySelector(".hl");
          await Promise.all([
            play(el, [{ transform: "none" }, { transform: "translateY(-.14em)" }], { dur: 420, delay: i * 140 }),
            line && play(line, [{ transform: "scaleX(0)", opacity: 1 }, { transform: "scaleX(1)", opacity: 1 }], { dur: 560, ease: PEN, delay: i * 140 }),
          ]);
          await wait(420);
          return Promise.all([
            play(el, [{ transform: "translateY(-.14em)" }, { transform: "none" }], { dur: 560 }),
            line && play(line, [{ opacity: 1, transform: "scaleX(1)" }, { opacity: 0, transform: "scaleX(1)" }], { dur: 420, ease: FADE }),
          ]);
        });
        await Promise.all(runs);
        await wait(120);
      });
      return this._hq;
    }
  }

  // =============================================================================================
  // <wafy-notes>: "What you told Wafy"
  // =============================================================================================
  const NOTES_CSS = `
    .card{font-size:var(--wafy-type,clamp(14px,2.2cqi,24px));padding:1.1em 1.2em 1.2em}
    .empty{color:var(--_muted);font-size:.92em;margin-top:.7em}
    ol{list-style:none;margin:.55em 0 0;padding:0;display:grid;gap:.2em}
    li{display:flex;align-items:baseline;gap:.7em;padding:.45em 0}
    li .dot{width:.5em;height:.5em;transform:translateY(-.08em)}
    li.wafy .dot{background:var(--_ink)}
    .t{position:relative;display:inline-block;line-height:1.35;padding-bottom:.3em}
    .t .u{position:absolute;left:0;right:0;bottom:0;height:2px;border-radius:2px;background:var(--_ink);transform-origin:left;transform:scaleX(0)}
    li.wafy .t{color:var(--_sec)}
  `;
  const NOTES_COPY = { title: "What you told Wafy", empty: "Your answer will appear here as notes." };

  class WafyNotes extends Base {
    constructor() {
      super(NOTES_CSS);
      const c = h("div", "card");
      this.$list = h("ol");
      this.$list.setAttribute("aria-live", "polite");
      this.$empty = h("p", "empty", NOTES_COPY.empty);
      c.append(h("div", "label", NOTES_COPY.title), this.$empty, this.$list);
      this.root.append(c);
      this._seen = new Set();
      this.max = 4;
    }
    connectedCallback() { if (!this.hasAttribute("role")) this.setAttribute("role", "region"); if (!this.hasAttribute("aria-label")) this.setAttribute("aria-label", NOTES_COPY.title); }
    get notes() { return [...this.$list.children].map((li) => ({ text: li.dataset.text, source: li.dataset.source })); }

    /** Add a note. Identical text is ignored. At most four stay visible. */
    add(text, opts = {}) {
      const clean = String(text || "").replace(/\s+/g, " ").trim().replace(/^["'“‘]+|["'”’]+$/g, "");
      const key = norm(clean);
      if (!key || this._seen.has(key)) return false;
      this._seen.add(key);
      const source = opts.source === "wafy" ? "wafy" : "person";
      const li = h("li", source);
      li.dataset.text = clean; li.dataset.source = source;
      const t = h("span", "t", source === "person" ? `“${clean}”` : clean);
      const pen = h("span", "u");
      t.append(pen);
      li.append(h("i", "dot"), t);

      // FLIP: remember where the others were
      const before = new Map([...this.$list.children].map((n) => [n, n.getBoundingClientRect().top]));
      if (this.$empty.isConnected) { leave(this.$empty, { dur: 160 }).then(() => this.$empty.remove()); }
      this.$list.append(li);
      const extra = this.$list.children.length - this.max;
      for (let i = 0; i < extra; i++) {
        const old = this.$list.children[0];
        this._seen.delete(norm(old.dataset.text));
        old.remove();
      }
      for (const [n, top] of before) {
        if (!n.isConnected) continue;
        const dy = top - n.getBoundingClientRect().top;
        if (Math.abs(dy) > 0.5) play(n, [{ transform: `translateY(${dy}px)` }, { transform: "none" }], { dur: 560 });
      }
      enter(li, { y: 10, dur: 600 });
      play(pen, [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { dur: 760, ease: PEN, delay: 220 })
        .then(() => play(pen, [{ opacity: 1 }, { opacity: 0.16 }], { dur: 900, ease: FADE, delay: 500 }));
      return true;
    }
    clear() { this.$list.replaceChildren(); this._seen.clear(); if (!this.$empty.isConnected) { this.$empty.style.opacity = ""; this.$list.before(this.$empty); } }
  }

  // =============================================================================================
  // <wafy-journey>: where the answer goes
  // =============================================================================================
  const JOURNEY_CSS = `
    ol{font-size:var(--wafy-type,clamp(13px,1.9cqi,22px));list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr))}
    li{position:relative;display:grid;justify-items:center;align-content:start;gap:.65em;text-align:center;padding:0 .2em}
    .node{position:relative;width:1.7em;height:1.7em;display:grid;place-items:center;z-index:1}
    .ring{position:absolute;inset:.32em;border-radius:50%;border:1.5px solid var(--color-border-control,#858585);background:var(--_surface)}
    .node .dot{width:.72em;height:.72em;border-radius:32%;position:relative}
    .node .halo{inset:.49em;border-radius:32%}
    .node svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
    .node svg path{stroke:var(--_ink);stroke-width:13}
    .lab{font-size:.88em;line-height:1.3;color:var(--_muted);max-width:10em}
    li.done .lab,li.now .lab{color:var(--_ink)}
    li.now .lab{font-weight:600}
    .seg{position:absolute;top:.85em;left:calc(50% + 1.05em);right:calc(-50% + 1.05em);height:2px;margin-top:-1px;background:var(--_border);border-radius:2px;overflow:hidden}
    .seg i{position:absolute;inset:0;background:var(--_ink);transform-origin:left;transform:scaleX(0)}
    li:last-child .seg{display:none}
    li.future .lab{color:var(--_muted)}
    @container (max-width:520px){
      ol{grid-template-columns:minmax(0,1fr);gap:.9em}
      li{grid-template-columns:1.7em minmax(0,1fr);justify-items:start;align-items:center;text-align:left;gap:.8em}
      .lab{max-width:none}
      .seg{top:calc(50% + 1.05em);bottom:calc(-50% - .9em + 1.05em);left:.85em;right:auto;width:2px;height:auto;margin:0 0 0 -1px}
      .seg i{transform-origin:top;transform:scaleY(0)}
    }
  `;
  const JOURNEY_STEPS = ["Wafy asks", "You answer", "Sent to finance", "A person approves", "Saved as a rule"];
  const JOURNEY_AT = { asked: 0, answering: 1, sending: 2, sent: 3 };   // which node is current

  class WafyJourney extends Base {
    static get observedAttributes() { return ["step"]; }
    constructor() {
      super(JOURNEY_CSS);
      this.$ol = h("ol");
      this.$items = JOURNEY_STEPS.map((txt) => {
        const li = h("li", "future");
        const node = h("span", "node"); node.append(h("span", "ring"));
        const seg = h("span", "seg"); seg.append(h("i"));
        li.append(node, h("span", "lab", txt), seg);
        this.$ol.append(li);
        return li;
      });
      this.root.append(this.$ol);
      this._at = -1;
    }
    connectedCallback() {
      if (!this.hasAttribute("role")) this.setAttribute("role", "list");
      if (!this.hasAttribute("aria-label")) this.setAttribute("aria-label", "Where your answer goes");
      this.$ol.setAttribute("role", "none");
      this._set(this.getAttribute("step") || "asked", false);
    }
    get step() { return this.getAttribute("step") || "asked"; }
    set step(v) { this.setAttribute("step", v); }
    attributeChangedCallback(n, o, v) { if (this.isConnected) this._set(v, true); }

    _set(step, animate) {
      const at = JOURNEY_AT[step] ?? 0;
      if (at === this._at) return;
      const from = this._at;
      this._at = at;
      const vertical = this.getBoundingClientRect().width <= 520;
      this.$items.forEach((li, i) => {
        const kind = i < at ? "done" : i === at ? "now" : "future";
        const was = li.dataset.kind;
        li.setAttribute("role", "listitem");
        li.setAttribute("aria-current", kind === "now" ? "step" : "false");
        li.querySelector(".lab").setAttribute("aria-label", `${JOURNEY_STEPS[i]}: ${kind === "done" ? "done" : kind === "now" ? "now" : "next"}`);
        const fill = li.querySelector(".seg i");
        const segDone = i < at;
        fill.getAnimations().forEach((a) => a.cancel());
        const axis = vertical ? "scaleY" : "scaleX";
        if (segDone && animate && i >= from) play(fill, [{ transform: `${axis}(0)` }, { transform: `${axis}(1)` }], { dur: 640, ease: PEN, delay: 200 + (i - Math.max(from, 0)) * 420 });
        else fill.style.transform = segDone ? `${axis}(1)` : `${axis}(0)`;
        if (was === kind) return;
        li.dataset.kind = kind;
        li.className = kind;
        const node = li.querySelector(".node");
        const delay = animate ? Math.max(0, i - Math.max(from, 0)) * 420 : 0;
        if (kind === "done") {
          const s = S(`<svg viewBox="0 0 100 100" aria-hidden="true"><path class="pen" pathLength="1" d="${TICK}"/></svg>`);
          node.replaceChildren(s);
          if (animate) draw(s.firstChild, { dur: 620, delay }); else s.firstChild.style.strokeDashoffset = "0";
        } else if (kind === "now") {
          const d = h("span", "dot"); const halo = h("span", "halo");
          node.replaceChildren(halo, d);
          d.classList.add("breathe");
          if (animate) play(d, [{ transform: "scale(.4)", opacity: 0 }, { transform: "scale(1)", opacity: 1 }], { dur: 600, delay: delay + 360 });
        } else {
          node.replaceChildren(h("span", "ring"));
        }
      });
    }
  }

  // =============================================================================================
  // <wafy-explainer>: a small diagram that connects the ideas
  // =============================================================================================
  const EXPLAINER_CSS = `
    .card{font-size:var(--wafy-type,clamp(14px,2.2cqi,24px));padding:1.1em 1.2em 1.3em;overflow:hidden}
    .top{display:flex;align-items:center;justify-content:space-between;gap:1em}
    .x{appearance:none;border:1px solid var(--_border);background:var(--_surface);color:var(--_ink);width:2em;height:2em;border-radius:50%;
      display:grid;place-items:center;cursor:pointer;font:inherit;line-height:1;transition:transform 160ms cubic-bezier(.2,0,0,1),border-color 160ms}
    .x:hover{border-color:var(--color-border-control,#858585)} .x:active{transform:scale(.94)}
    .x:focus-visible{outline:2px solid var(--color-focus,#2f4bd8);outline-offset:2px}
    .x svg{width:.8em;height:.8em} .x path{stroke:currentColor;stroke-width:2;stroke-linecap:round}
    .stack{display:grid;margin-top:.8em}
    .body{grid-area:1/1;display:grid;gap:1em;align-content:start}
    h3{margin:0;font-size:1.25em;line-height:1.2;letter-spacing:-.01em}
    p{margin:0;color:var(--_sec);line-height:1.5;max-width:38em}
    .dg{display:flex;align-items:center;gap:.6em;flex-wrap:nowrap;padding:1em;border-radius:1em;background:var(--_canvas);min-height:5.6em}
    .box{background:var(--_surface);border-radius:.7em;padding:.6em .8em;min-width:0;flex:1 1 0;box-shadow:0 1px 0 var(--_border)}
    .box small{display:block;font-size:.68em;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--_muted);margin-bottom:.2em}
    .box b{display:block;font-weight:600;font-size:.92em;line-height:1.3}
    .box.ghost{background:transparent;border:1.5px dashed var(--_border);box-shadow:none;color:var(--_muted)}
    .box.ask b{display:flex;align-items:center;gap:.5em}
    .box.later{opacity:.6}
    .arrow{flex:none;width:1.8em;height:1em;overflow:visible}
    .arrow path{stroke:var(--_ink);stroke-width:2}
    .arrow.dash path{stroke:var(--_muted);stroke-dasharray:3 4}
    .cols{display:grid;grid-template-columns:1fr auto 1fr;gap:.5em .7em;align-items:center;width:100%}
    .cols .h{font-size:.68em;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--_muted)}
    .bar{height:1.5em;border-radius:.4em;background:var(--_surface);box-shadow:0 1px 0 var(--_border);display:flex;align-items:center;padding:0 .6em;font-size:.78em;color:var(--_muted)}
    .bar.ghost{background:transparent;border:1.5px dashed var(--_border);box-shadow:none}
    .mid{width:1.4em;height:1.4em;display:grid;place-items:center}
    .mid svg{width:100%;height:100%;overflow:visible} .mid path{stroke:var(--_ink);stroke-width:12}
    .bars{display:grid;gap:.55em;width:100%}
    .bline{display:grid;grid-template-columns:minmax(0,9.5em) minmax(0,1fr);align-items:center;gap:.8em}
    .bline small{font-size:.78em;color:var(--_sec);line-height:1.25}
    .bline small b{display:block;color:var(--_ink);font-variant-numeric:tabular-nums}
    .track{position:relative;height:1.6em}
    .fill{position:absolute;left:0;top:0;bottom:0;border-radius:.4em;background:var(--_ink);transform-origin:left}
    .fill.book{background:var(--color-border-control,#858585)}
    .gapbar{position:absolute;top:-.25em;bottom:-.25em;border-radius:.45em;border:2px solid var(--_ask);background:var(--_ask-soft)}
    .gaplab{position:absolute;top:calc(100% + .45em);right:0;color:var(--_ask);font-weight:600;font-size:.8em;white-space:nowrap;font-variant-numeric:tabular-nums}
    .person{width:1.4em;height:1.4em;flex:none}
    .person path,.person circle{fill:none;stroke:var(--_ink);stroke-width:1.8;vector-effect:non-scaling-stroke}
    .tickmini{width:1.1em;height:1.1em;flex:none;overflow:visible} .tickmini path{stroke:var(--_proved);stroke-width:13}
    @container (max-width:560px){
      .dg{flex-direction:column;align-items:stretch}
      .dg .arrow{transform:rotate(90deg);align-self:center;margin:-.15em 0}
      .bline{grid-template-columns:minmax(0,1fr)} .bline small{order:0}
    }
  `;
  const arrow = (dash) => `<svg class="arrow${dash ? " dash" : ""}" viewBox="0 0 36 20" aria-hidden="true"><path class="pen" pathLength="1" d="M2 10H32M25 4L32 10L25 16"/></svg>`;
  const tickMini = (cls = "tickmini") => `<svg class="${cls}" viewBox="0 0 100 100" aria-hidden="true"><path class="pen" pathLength="1" d="${TICK}"/></svg>`;
  const PERSON = `<svg class="person" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4.5 21c.9-4 4-6 7.5-6s6.6 2 7.5 6"/></svg>`;
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // Each topic: a headline, one or two plain sentences, and a diagram. Figures only from data.
  const TOPICS = {
    why_asking: {
      title: "Why Wafy is asking you",
      text: () => "The code couldn't match this payment to anything in the books. So Wafy asks you, the person who knows, instead of guessing.",
      dg: (d) => `<div class="dg">
        <div class="box"><small>Bank</small><b>${d ? esc(d.bank.payee) + " · " + esc(d.bank.amount) : "A payment"}</b></div>${arrow(true)}
        <div class="box ghost"><small>Books</small><b>${d && d.book ? "Close, not exact" : "No match found"}</b></div>${arrow(false)}
        <div class="box ask"><small>So</small><b><i class="dot breathe"></i>Wafy asks you</b></div></div>`,
    },
    bank_vs_books: {
      title: "Two lists, one payment",
      text: () => "The bank statement and the company's books are two lists of the same money. Every payment should appear in both, to the penny.",
      dg: (d) => `<div class="dg"><div class="cols">
        <span class="h">Bank statement</span><span></span><span class="h">Company books</span>
        <span class="bar"></span><span class="mid">${tickMini("m")}</span><span class="bar"></span>
        <span class="bar"></span><span class="mid">${tickMini("m")}</span><span class="bar"></span>
        <span class="bar">${d ? esc(d.bank.amount) : ""}</span><span class="mid"><i class="dot breathe"></i></span><span class="bar ghost">${d && d.book ? esc(d.book.amount) : "?"}</span>
        </div></div>`,
    },
    bank_charge: {
      title: "Where a gap can come from",
      text: (d) => d && d.book && d.difference
        ? `The bank paid ${d.bank.amount}, and the invoice in the books is ${d.book.amount}. If the bank kept a fee, that fee is the ${d.difference} gap.`
        : "When a bank keeps a fee, the payment and the invoice differ by a small amount. That gap is the fee.",
      dg: (d) => {
        const a = d ? money(d.bank.amount) : NaN, b = d && d.book ? money(d.book.amount) : NaN;
        const bankBig = !(b > a);
        const bw = bankBig ? 100 : 80, kw = bankBig ? 80 : 100;
        const lab = d && d.difference ? `${esc(d.difference)} kept by the bank` : "The fee";
        return `<div class="dg"><div class="bars">
          <div class="bline"><small>Paid from the bank<b>${d ? esc(d.bank.amount) : ""}</b></small><div class="track"><span class="fill" style="width:${bw}%"></span></div></div>
          <div class="bline"><small>Invoice in the books<b>${d && d.book ? esc(d.book.amount) : ""}</b></small><div class="track"><span class="fill book" style="width:${kw}%"></span>
            <span class="gapbar" style="left:${Math.min(bw, kw)}%;right:0"></span><span class="gaplab">${lab}</span></div></div>
        </div></div>`;
      },
    },
    approval: {
      title: "What happens to your answer",
      text: () => "Your answer goes to a person in finance, who approves it. Nothing is recorded before that.",
      dg: () => `<div class="dg">
        <div class="box"><small>1</small><b>Your answer</b></div>${arrow(false)}
        <div class="box ask"><small>2</small><b>${PERSON}A person approves</b></div>${arrow(true)}
        <div class="box later"><small>3</small><b>Then it is recorded</b></div></div>`,
    },
    rule: {
      title: "Why your answer helps next month",
      text: () => "Once a person approves it, your answer becomes a rule. Next month, the same charge clears on its own.",
      dg: () => `<div class="dg">
        <div class="box"><small>Approved</small><b>Your answer</b></div>${arrow(false)}
        <div class="box"><small>Becomes</small><b>A rule</b></div>${arrow(false)}
        <div class="box"><small>Next month</small><b style="display:flex;gap:.5em;align-items:center">${tickMini()}Clears on its own</b></div></div>`,
    },
  };

  class WafyExplainer extends Base {
    constructor() {
      super(EXPLAINER_CSS);
      const c = (this.$card = h("div", "card"));
      const top = h("div", "top");
      this.$label = h("span", "label", "Explained");
      const x = (this.$x = S(`<button class="x" type="button" aria-label="Close"><svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 2L10 10M10 2L2 10"/></svg></button>`));
      x.addEventListener("click", () => this.hide());
      top.append(this.$label, x);
      this.$stack = h("div", "stack");
      c.append(top, this.$stack);
      this.root.append(c);
      this._topic = null;
    }
    connectedCallback() {
      if (!this._topic && !this._init) this.hidden = true;
      this._init = true;
      if (!this.hasAttribute("role")) this.setAttribute("role", "region"); if (!this.hasAttribute("aria-label")) this.setAttribute("aria-label", "Explained"); }
    get topic() { return this._topic; }
    static get topics() { return Object.keys(TOPICS); }

    /** Show the card for a topic. Unknown topics are ignored. Returns false if ignored. */
    show(topic, data) {
      const T = TOPICS[topic];
      if (!T) return false;
      const d = data && data.bank ? data : null;
      const key = topic + "|" + JSON.stringify(d || {});
      if (this._key === key && !this.hidden) return true;
      this._key = key;
      this._topic = topic;
      const body = h("div", "body");
      body.innerHTML = `<h3>${esc(T.title)}</h3>${T.dg(d)}<p>${esc(T.text(d))}</p>`;
      body.setAttribute("aria-live", "polite");
      const old = [...this.$stack.children];
      this.$stack.append(body);
      for (const o of old) leave(o, { dur: 220 }).then(() => o.remove());
      const opening = this.hidden || !this._init;
      this._init = true;
      if (opening) {
        this.hidden = false;
        enter(this.$card, { y: 14, dur: 620 });
      }
      this._animateBody(body, opening ? 120 : 160);
      this.dispatchEvent(new CustomEvent("explainer-show", { bubbles: true, composed: true, detail: { topic } }));
      return true;
    }
    _animateBody(body, d0) {
      const parts = [body.querySelector("h3"), ...body.querySelectorAll(".dg > *, .cols > *, .bline"), body.querySelector("p")].filter(Boolean);
      parts.forEach((p, i) => { if (!p.classList.contains("arrow")) enter(p, { y: 6, dur: 520, delay: d0 + Math.min(i, 12) * 55 }); });
      body.querySelectorAll(".pen").forEach((p, i) => draw(p, { dur: 600, delay: d0 + 260 + i * 110 }));
      body.querySelectorAll(".fill").forEach((f, i) => play(f, [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { dur: 760, ease: PEN, delay: d0 + 200 + i * 160 }));
      body.querySelectorAll(".gapbar, .gaplab").forEach((g) => play(g, [{ opacity: 0 }, { opacity: 1 }], { dur: 420, ease: FADE, delay: d0 + 900 }));
      body.querySelectorAll(".body .dot, .dg .dot").forEach((g) => play(g, [{ opacity: 0, transform: "scale(.4)" }, { opacity: 1, transform: "scale(1)" }], { dur: 600, delay: d0 + 700 }));
    }
    hide() {
      if (this.hidden) return Promise.resolve();
      this._key = null;
      return play(this.$card, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(8px)" }], { dur: 240, ease: FADE }).then(() => {
        this.hidden = true;
        this.$card.style.opacity = ""; this.$card.style.transform = "";
        this.$stack.replaceChildren();
        this._topic = null;
        this.dispatchEvent(new CustomEvent("explainer-hide", { bubbles: true, composed: true }));
      });
    }
  }

  customElements.define("wafy-ledger", WafyLedger);
  customElements.define("wafy-notes", WafyNotes);
  customElements.define("wafy-journey", WafyJourney);
  customElements.define("wafy-explainer", WafyExplainer);
  Object.assign(window, { WafyLedger, WafyNotes, WafyJourney, WafyExplainer });
})();
