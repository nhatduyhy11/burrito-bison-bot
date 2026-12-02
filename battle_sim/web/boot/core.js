// Boot page state and small async helpers shared by boot.js and boot/game-env.js.
// sim = window.__sim: progress steps, checks and the error (read by sandbox and the status panel).
export const sim = (window.__sim = { state: "booting", steps: [], checks: {}, error: null });
const statusEl = () => document.getElementById("simStatus");
export function step(name, extra) {
  sim.steps.push({ t: Math.round(performance.now()), name, extra });
  const el = statusEl();
  if (el) el.textContent = sim.steps.slice(-12).map((s) => `${(s.t / 1000).toFixed(1)}s ${s.name}${s.extra ? " " + JSON.stringify(s.extra) : ""}`).join("\n");
  console.log("[sim]", name, extra || "");
}
export function fail(where, e) {
  sim.state = "error";
  sim.error = { where, message: String((e && e.message) || e), stack: e && e.stack ? String(e.stack).split("\n").slice(0, 8).join("\n") : null };
  step("ERROR " + where, sim.error.message);
}
export const loadScript = (src) => new Promise((ok, ko) => {
  const s = document.createElement("script");
  s.src = src; s.async = false;
  s.onload = () => ok(); s.onerror = () => ko(new Error("script failed: " + src));
  document.head.appendChild(s);
});
export const getJson = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(`HTTP ${r.status} ${url}`); return r.json(); };
export const getBytes = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(`HTTP ${r.status} ${url}`); return new Uint8Array(await r.arrayBuffer()); };
export const cb2p = (fn) => new Promise((ok, ko) => fn((err, v) => (err ? ko(err) : ok(v))));
export const R = (name) => window.__require(name);
