/*
 * Plays the scripted sample conversation on a stage. Needs wafy-presence.js, wafy-stage.js, demo-voice.js.
 *   WafyStageDemo.play(root, script)  -> stops any earlier run; returns a stop() function
 * `root` holds [data-role=presence|ledger|notes|explainer|journey|caption|who|line|state].
 * Script: { data, script: [[seconds, action, arg]...], length }.
 */
(() => {
  const WORDS = { idle: "Ready", connecting: "Connecting", listening: "Listening", thinking: "Checking", speaking: "Speaking",
                  recorded: "Saved for approval", ended: "Call ended", error: "Connection problem" };
  function play(root, S) {
    const $ = (r) => root.querySelector(`[data-role=${r}]`);
    const P = $("presence"), L = $("ledger"), N = $("notes"), X = $("explainer"), J = $("journey");
    if (root._stop) root._stop();
    const timers = [];
    let raf = 0, alive = true;
    // reset
    L.removeAttribute("state"); L.data = S.data; N.clear(); X.hide(); J.setAttribute("step", "asked");
    P.setAttribute("state", "idle");
    const cap = $("caption"), who = $("who"), line = $("line"), word = $("state");
    if (cap) { cap.style.opacity = "0"; }
    const setWord = (s) => { if (word) word.textContent = WORDS[s] || s; };
    setWord("idle");
    const say = (w, t) => {
      if (!cap) return;
      const a = cap.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(-4px)" }], { duration: 160, fill: "forwards" });
      a.finished.then(() => {
        who.textContent = w; line.textContent = t;
        cap.dataset.who = w === "Wafy" ? "wafy" : "person";
        a.cancel();
        cap.animate([{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 420, easing: "cubic-bezier(0.2,0,0,1)", fill: "forwards" });
      });
    };
    const act = {
      presence: (s) => { P.setAttribute("state", s); setWord(s); },
      journey: (s) => J.setAttribute("step", s),
      ledger: (s) => L.setAttribute("state", s),
      highlight: (f) => L.highlight(f),
      note: (t) => N.add(t, { source: "person" }),
      explain: (t) => X.show(t, S.data),
      hide: () => X.hide(),
      say: ([w, t]) => say(w, t),
    };
    for (const [t, a, arg] of S.script) timers.push(setTimeout(() => alive && act[a] && act[a](arg), t * 1000));
    // a believable voice level for the presence
    const t0 = performance.now();
    const drive = () => {
      if (!alive) return;
      const t = (performance.now() - t0) / 1000, s = P.getAttribute("state");
      P.level = s === "speaking" ? WafyDemoVoice.level(t, "agent") : s === "listening" ? WafyDemoVoice.level(t, "person") : 0;
      raf = requestAnimationFrame(drive);
    };
    raf = requestAnimationFrame(drive);
    const stop = () => { alive = false; timers.forEach(clearTimeout); cancelAnimationFrame(raf); root._stop = null; };
    root._stop = stop;
    timers.push(setTimeout(() => { root.dispatchEvent(new CustomEvent("stage-demo-end", { bubbles: true })); }, (S.length || 20) * 1000));
    return stop;
  }
  window.WafyStageDemo = { play };
})();
