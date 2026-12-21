// Runs mini-script/override (games.js + override-core.js) against fake Tower/Bird games with a
// fake clock. Usage: node override_core_harness.cjs <scenario>; prints a JSON result.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const DIR = path.join(__dirname, '..', '..', 'mini-script', 'override');
const GAMES = fs.readFileSync(path.join(DIR, 'games.js'), 'utf8');
const CORE = fs.readFileSync(path.join(DIR, 'override-core.js'), 'utf8');

function makeWorld(cfg) {
  let now = 1000;
  let timers = [];
  let nextId = 1;
  const events = [];
  const sent = [];
  const encode = (score, salt) => [...String(score)].reverse().map(ch => ch.charCodeAt(0) + salt);

  // --- fake TowerGame ---
  const TC = { gameStartNow: 'gameStartNow', successCount: 'successCount' };
  function TowerGame() { this.vars = { gameStartNow: false, successCount: 0 }; }
  TowerGame.prototype.getVariable = function (k) { return this.vars[k]; };
  TowerGame.prototype.setVariable = function (k, v) { this.vars[k] = v; };
  TowerGame.prototype.addFailedCount = function () {
    this.setVariable(TC.gameStartNow, false);
    sent.push({ game: 'tower', score: encode(this.getVariable(TC.successCount), -20), startNow: this.vars.gameStartNow });
  };
  TowerGame.Ins = new TowerGame();

  // --- fake Bird ---
  const BirdGlobal = { started: false, velocity: 300, xSpacing: 1 };
  function MiniGameBirdView() {
    this.birdViewComponent = { point: 0, pointLabel: { string: '0' }, tubeTopPrefab: { width: 150 } };
    this.closed = false;
  }
  MiniGameBirdView.prototype.onResult = function () {
    sent.push({ game: 'bird', score: encode(this.birdViewComponent.point, -29) });
  };
  MiniGameBirdView.prototype.onClickClose = function () { this.closed = true; };

  const modules = {
    TowerGameModule: { TowerGame }, TowerGameConst: { TowerGameConst: TC },
    BirdGlobal: { BirdGlobal }, MiniGameBirdView: { MiniGameBirdView },
  };
  const window = {
    __ovrCfg: cfg,
    __require: name => { if (!modules[name]) throw new Error('module ' + name); return modules[name]; },
    cc: { js: { getClassByName: n => (n === 'MiniGameBirdViewComponent' ? function () {} : null) } },
    __recordBattle: payload => { events.push(JSON.parse(payload)); return Promise.resolve(); },
  };
  const ctx = {
    window,
    __require: window.__require,
    document: { createElement: () => ({ style: {}, textContent: '' }), body: { appendChild: () => {} } },
    performance: { now: () => now },
    Date: { now: () => now },
    setTimeout: (fn, ms) => { timers.push({ id: nextId, at: now + ms, fn, every: 0 }); return nextId++; },
    setInterval: (fn, ms) => { timers.push({ id: nextId, at: now + ms, fn, every: ms }); return nextId++; },
    JSON, Math, String, Promise, Error,
  };
  ctx.window.window = window;
  vm.createContext(ctx);
  // Same order as minigame_override.init_scripts: adapters, then the core (retried on a timer).
  vm.runInContext(GAMES.replace('window.__ovrGames = window.__ovrGames ||', 'window.__ovrGames ='), ctx);
  const install = () => { try { vm.runInContext(CORE, ctx); } catch (e) { /* retried */ } };

  const advance = ms => {
    const end = now + ms;
    for (;;) {
      timers.sort((a, b) => a.at - b.at);
      const t = timers[0];
      if (!t || t.at > end) break;
      now = t.at;
      if (t.every) t.at += t.every; else timers.shift();
      t.fn();
    }
    now = end;
  };
  return { window, TowerGame, MiniGameBirdView, BirdGlobal, install, advance, events, sent, encode };
}

const scenarios = {
  bird_default_sends_target_at_once() {
    const w = makeWorld({ game: 'bird', target: 50, spp: null });
    w.install();
    const view = new w.MiniGameBirdView();
    w.BirdGlobal.started = true; w.advance(400);
    w.advance(3000);                                          // dies after 3 s
    view.birdViewComponent.point = 1;
    w.BirdGlobal.started = false;
    view.onResult();
    return { sent: w.sent, label: view.birdViewComponent.pointLabel.string,
             override: w.events.find(e => e.data.msg === 'override').data.obj };
  },
  bird_explicit_spp_is_held_then_sent_as_target() {
    const w = makeWorld({ game: 'bird', target: 50, spp: 1 });
    w.install();
    const view = new w.MiniGameBirdView();
    w.BirdGlobal.started = true; w.advance(400);           // round starts (seen by the poll)
    w.advance(10000);                                         // 10 s of play
    view.birdViewComponent.point = 4;
    w.BirdGlobal.started = false;                             // the component stops the round itself
    view.onResult();
    const heldSent = w.sent.length;
    view.onClickClose();                                      // guarded while held
    const closedWhileHeld = view.closed;
    view.onResult();                                          // second call while held: ignored
    // min = 50 * 1 s
    w.advance(60000);
    view.onClickClose();
    return { heldSent, closedWhileHeld, sent: w.sent, closedAfter: view.closed,
             label: view.birdViewComponent.pointLabel.string,
             override: w.events.find(e => e.data.msg === 'override').data.obj };
  },
  bird_round_at_target_passes_through() {
    const w = makeWorld({ game: 'bird', target: 5, spp: null });
    w.install();
    const view = new w.MiniGameBirdView();
    w.BirdGlobal.started = true; w.advance(400);
    view.birdViewComponent.point = 7; w.BirdGlobal.started = false;
    view.onResult();
    return { sent: w.sent, msgs: w.events.map(e => e.data.msg) };
  },
  bird_result_without_a_seen_round_passes_through() {
    const w = makeWorld({ game: 'bird', target: 50, spp: 1 });
    w.install();
    const view = new w.MiniGameBirdView();
    view.birdViewComponent.point = 2;
    view.onResult();
    return { sent: w.sent };
  },
  tower_short_round_freezes_then_sends_target() {
    const w = makeWorld({ game: 'tower', target: 30, spp: null });
    w.install();
    const T = w.TowerGame.Ins;
    T.setVariable('gameStartNow', true); w.advance(400);
    w.advance(5000);
    T.setVariable('successCount', 2);
    T.addFailedCount();
    const frozen = T.getVariable('gameStartNow');
    const heldSent = w.sent.length;
    w.advance(30 * 2 * 1000);                                 // default 2 s per floor
    return { frozen, heldSent, sent: w.sent, override: w.events.find(e => e.data.msg === 'override').data.obj };
  },
  tower_explicit_spp_and_long_round_sends_at_once() {
    const w = makeWorld({ game: 'tower', target: 10, spp: 1 });
    w.install();
    const T = w.TowerGame.Ins;
    T.setVariable('gameStartNow', true); w.advance(400);
    w.advance(12000);
    T.setVariable('successCount', 3);
    T.addFailedCount();
    return { sent: w.sent };
  },
  installs_once_after_game_loads() {
    const w = makeWorld({ game: 'bird', target: 50, spp: null });
    const getClass = w.window.cc.js.getClassByName;
    w.window.cc.js.getClassByName = () => null;               // game code not loaded yet
    w.install();
    const before = w.window.__ovr === true;
    w.window.cc.js.getClassByName = getClass;
    w.install(); w.install();
    const view = new w.MiniGameBirdView();
    w.BirdGlobal.started = true; w.advance(400);
    view.birdViewComponent.point = 60; w.BirdGlobal.started = false;
    view.onResult();
    return { before, after: w.window.__ovr === true, sent: w.sent,
             installed: w.events.filter(e => e.data.msg === 'installed').length };
  },
};

const name = process.argv[2];
if (!scenarios[name]) { console.error('unknown scenario ' + name); process.exit(2); }
console.log(JSON.stringify(scenarios[name]()));
