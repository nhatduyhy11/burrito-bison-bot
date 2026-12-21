// Shared in-page score override (bbb-1zz). Needs window.__ovrCfg = {game, target, spp} and
// window.__ovrGames (games.js). Injected on a timer and returns early until the game's code is
// loaded; installs once.
//
// The adapter's send method is wrapped: when a round ends below cfg.target, the score the game
// is about to encode is set to cfg.target right before the game's own code encodes and sends it,
// so the packet (format, salt, order) is the client's own. If the round was shorter than the
// adapter's minSeconds, the send is held until it is not. Rounds at or above target pass through.
(() => {
  if (window.__ovr) return;
  const cfg = window.__ovrCfg, A = window.__ovrGames && window.__ovrGames[cfg.game];
  if (!A || !A.ready()) return;
  const proto = A.proto();                         // throws until loaded; the timer retries
  const orig = proto[A.method];
  if (typeof orig !== 'function') return;
  const report = (msg, obj) => {
    try { window.__recordBattle(JSON.stringify({ kind: 'ovr', t: Date.now(), data: { msg, obj } })).catch(() => {}); } catch {}
  };

  let was = false, seen = false, startAt = 0, sendAt = 0, pending = false;
  // Status banner, always on, so it is clear what the round is doing (frozen while a send is held).
  const banner = document.createElement('div');
  banner.style.cssText = 'position:fixed;top:8px;left:50%;transform:translateX(-50%);z-index:99999;'
    + 'background:rgba(0,0,0,.8);color:#ffd84d;font:bold 15px sans-serif;padding:6px 12px;'
    + 'border-radius:6px;pointer-events:none;white-space:nowrap';
  document.body.appendChild(banner);
  const head = `Override ${cfg.game} ON (target ${cfg.target}, `
    + (cfg.spp != null ? `min ${Math.round(cfg.target * cfg.spp)}s)` : 'min auto)');
  setInterval(() => {
    let s = false;
    try { s = !!A.running(); } catch {}
    if (s && !was) { startAt = performance.now(); seen = true; report('start', {}); }
    was = s;
    const now = performance.now();
    banner.textContent = sendAt
      ? `Override ${cfg.game}: holding round, sending score ${cfg.target} in ${Math.ceil(Math.max(0, sendAt - now) / 1000)}s - do not reload or close`
      : s ? `${head} - round ${Math.floor((now - startAt) / 1000)}s` : `${head} - waiting for a round`;
  }, 200);

  proto[A.method] = function () {
    const args = arguments;
    if (pending) return;                           // send already scheduled
    const real = A.getScore(this);
    const active = A.active ? A.active(this) : seen;
    if (!active || real >= cfg.target) {
      seen = false;
      report('pass', { real });
      return orig.apply(this, args);
    }
    const elapsed = performance.now() - (startAt || performance.now());
    const minMs = A.minSeconds(this, cfg.target, cfg.spp) * 1000;
    const wait = Math.max(0, minMs - elapsed);
    report('override', { real, target: cfg.target, elapsedMs: Math.round(elapsed), minMs: Math.round(minMs), waitMs: Math.round(wait) });
    const send = () => {
      sendAt = 0;
      pending = false;
      seen = false;
      if (A.beforeSend) A.beforeSend(this);
      A.setScore(this, cfg.target);
      return orig.apply(this, args);
    };
    if (wait <= 0) return send();
    pending = true;
    if (A.hold) A.hold(this);
    sendAt = performance.now() + wait;
    setTimeout(send, wait);
  };
  for (const name of A.guard || []) {
    const fn = proto[name];
    if (typeof fn !== 'function') continue;
    proto[name] = function () {
      if (pending) { report('blocked', { method: name }); return; }
      return fn.apply(this, arguments);
    };
  }
  window.__ovr = true;
  report('installed', cfg);
})();
