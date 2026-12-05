/*
 * A fake but believable voice level for demos and renders: syllables inside phrases, with pauses.
 * Deterministic and periodic, so rendered loops join without a seam.
 *   WafyDemoVoice.level(seconds, "person" | "agent") -> 0..1
 */
(() => {
  const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const VOICES = {
    // period (s), phrases [start, end], syllables per second, loudness
    person: { period: 3.2, phrases: [[0.2, 1.55], [1.9, 2.85]], rate: 4.6, gain: 0.42 },
    agent:  { period: 4.8, phrases: [[0.15, 2.1], [2.45, 4.25]], rate: 4.1, gain: 0.34 },
  };
  function level(seconds, who = "agent") {
    const v = VOICES[who] || VOICES.agent;
    const t = ((seconds % v.period) + v.period) % v.period;
    let gate = 0;
    for (const [a, b] of v.phrases) gate = Math.max(gate, smooth(a, a + 0.08, t) * (1 - smooth(b - 0.12, b, t)));
    if (gate <= 0) return 0;
    const n = Math.round(v.period * v.rate);           // whole syllables per period: the loop is seamless
    const x = (t / v.period) * n, i = Math.floor(x), f = x - i;
    const amp = 0.45 + 0.55 * hash(i + (who === "person" ? 17 : 3));
    const syl = Math.pow(Math.sin(Math.PI * f), 1.6);
    return Math.min(1, gate * v.gain * (0.25 + 0.75 * syl * amp));
  }
  window.WafyDemoVoice = { level, VOICES };
})();
