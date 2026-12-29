const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const scripts = JSON.parse(fs.readFileSync(0, 'utf8'));
const START = 3, TICKING = 6, HOLDING = 7;

// API shapes follow the extracted game bundle.
function fixture() {
  let m;
  const modules = {
    BattleMainLoop: {BattleMainLoop: class {}},
    BattleProto: {EBattleType_Battle_Enum: {EBattleTypeHangUpSystem: 3}},
    BattleRoomHelper: {EFrameSyncType: {Local: 0}},
    BattleFSMConfig: {FSM_STATE: {FIGHT_TICKING: TICKING}},
  };
  const context = vm.createContext({
    window: {__require: name => modules[name]},
    cc: {director: {getScene: () => ({getComponentInChildren: () => m})}},
  });
  const applyFn = vm.runInContext(`(${scripts.apply})`, context);
  const restoreFn = vm.runInContext(`(${scripts.restore})`, context);
  return {
    newMap(uuid, original = 1) {
      m = {
        _battleUUID: uuid, frameSync: {timeScale: original}, curFSMState: TICKING,
        blackBoard: {battleVo: {battleType: 3, moduleConfig: {syncModel: 0}, isReplay: false}},
        setTimeScale(scale) { this.frameSync.timeScale = scale; },
      };
    },
    loop: () => m, leave: () => {m = null;},
    apply: (scale = 2.8, reapply = true, remember = true) => applyFn([scale, reapply, remember]),
    restore: restoreFn, state: () => context.window.__hauntedRoomSpeed,
  };
}
function started() {
  const f = fixture();
  f.newMap('a', 1.6);
  assert.equal(f.apply(2.8, false).applied, true);
  return f;
}
function waiting(f) {
  assert.equal(f.apply().reason, 'waiting for battle');
  assert.equal(f.loop().frameSync.timeScale, 1);
}

// The next map resumes as soon as it ticks, and saves ITS original speed for Shift+[.
{
  const f = started();
  f.leave();
  assert.equal(f.apply().reason, 'no battle');
  f.newMap('b');
  f.loop().curFSMState = START;
  waiting(f);
  f.loop().curFSMState = TICKING;
  assert.equal(f.apply(3.1).resumed, true);
  assert.equal(f.loop().frameSync.timeScale, 3.1);
  assert.equal(f.restore().speed, 1);
  assert.equal(f.state(), undefined);
}
// Other modes, networked battles and replays never inherit the speed.
for (const mutate of [
  vo => {vo.battleType = 47;},
  vo => {vo.moduleConfig.syncModel = 1;},
  vo => {vo.isReplay = true;},
]) {
  const f = started();
  f.newMap('b');
  mutate(f.loop().blackBoard.battleVo);
  waiting(f);
}
// Within one battle: re-apply after a game reset, but not while paused.
{
  const f = started();
  f.loop().frameSync.timeScale = 1;
  f.loop().curFSMState = HOLDING;
  waiting(f);
  f.loop().curFSMState = TICKING;
  const result = f.apply();
  assert.equal(result.applied, true);
  assert.equal(result.resumed, false);
  assert.equal(f.restore().speed, 1.6);
}
// Non-auto flows never resume implicitly.
{
  const f = started();
  f.newMap('b');
  assert.equal(f.apply(2.8, true, false).reason, 'battle changed');
  assert.equal(f.loop().frameSync.timeScale, 1);
}
// Shift+[ while loading/waiting forgets the speed without changing a new map.
for (const loading of [true, false]) {
  const f = started();
  if (loading) f.leave(); else f.newMap('b');
  assert.equal(f.restore().restored, false);
  f.newMap('c');
  assert.equal(f.apply().reason, 'battle changed');
  assert.equal(f.loop().frameSync.timeScale, 1);
}
console.log('speed guards passed');
