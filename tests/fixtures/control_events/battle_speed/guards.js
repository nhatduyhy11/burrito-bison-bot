const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const scripts = JSON.parse(fs.readFileSync(0, 'utf8'));

// API shapes/dispatch order follow the extracted SEA index.accf8 bundle:
// TDServer.commitInfoToDelegate -> BattleEngineDelegate.onOperationPush ->
// dispatchEvent(OperationPush, operation, affectedEntityId).
function fixture() {
  const listeners = [];
  let m;
  let ownDoor;
  let engineEntityId = 42;
  const td = {
    playerId: 100, myRoomId: 5, myCampId: 7,
    myPlayerEntity: {getBuildByUuid: uuid => ownDoor?.uuid === uuid ? ownDoor : null},
  };
  const player = {playerId: 100};
  const server = {
    addListener(event, fn, context) { listeners.push({event, fn, context}); },
    removeListener(event, fn, context) {
      const i = listeners.findIndex(l => l.event === event && l.fn === fn && l.context === context);
      if (i >= 0) listeners.splice(i, 1);
    },
  };
  const modules = {
    BattleMainLoop: {BattleMainLoop: class {}},
    TDServer: {TDServer: {Ins: server}}, TDModule: {TDModule: {Ins: td}},
    PlayerModule: {PlayerModule: {Ins: player}},
    BuildProto: {EBuildType_Build_Enum: {Door: 1}, EOperationType_Build_Enum: {Upgrade: 9}},
    TDServerEventType: {TDServerEventType: {OperationPush: 11}},
    BattleProto: {EBattleType_Battle_Enum: {EBattleTypeHangUpSystem: 3}},
    BattleRoomHelper: {EFrameSyncType: {Local: 0}},
    BattleFSMConfig: {FSM_STATE: {FIGHT_TICKING: 6}},
  };
  const context = vm.createContext({
    window: {__require: name => modules[name]},
    cc: {director: {getScene: () => ({getComponentInChildren: () => m})}},
  });
  const applyFn = vm.runInContext(`(${scripts.apply})`, context);
  const restoreFn = vm.runInContext(`(${scripts.restore})`, context);
  const calls = [];
  function newMap(uuid, original = 1) {
    ownDoor = {uuid: `door-${uuid}`, type: 1, level: 10}; // high initial level is NOT proof
    const delegate = {getAliveEntityIdByUuid: (uuid, camp) =>
      uuid === ownDoor?.uuid && camp === td.myCampId ? engineEntityId : null};
    m = {
      _battleUUID: uuid, frameSync: {timeScale: original}, curFSMState: 6,
      blackBoard: {delegateServer: delegate,
        battleVo: {battleType: 3, moduleConfig: {syncModel: 0}, isReplay: false}},
      setTimeScale(scale) { calls.push([this._battleUUID, scale]); this.frameSync.timeScale = scale; },
    };
    server._delegate = delegate;
    return m;
  }
  function upgrade(options = {}) {
    const op = {
      OperationType: 9,
      playerInfo: {playerId: td.playerId, roomId: td.myRoomId, campId: td.myCampId},
      info: {...ownDoor, level: ownDoor.level + 1},
    };
    Object.assign(op, options.op);
    Object.assign(op.playerInfo, options.owner);
    Object.assign(op.info, options.info);
    if (options.commit !== false && op.info.uuid === ownDoor?.uuid) ownDoor.level = op.info.level;
    const id = Object.hasOwn(options, 'entityId') ? options.entityId : engineEntityId;
    for (const l of [...listeners]) l.fn.call(l.context, 11, [op, id]);
  }
  return {
    newMap, upgrade, td, player, server, calls, listeners,
    loop: () => m, leave: () => {m = null; server._delegate = null;},
    apply: (scale = 2.8, reapply = true, remember = true) => applyFn([scale, reapply, remember]),
    restore: restoreFn, state: () => context.window.__hauntedRoomSpeed,
  };
}
function started() {
  const f = fixture();
  f.newMap('a', 1.6);
  assert.equal(f.apply(2.8, false).applied, true);
  assert.equal(f.listeners.length, 1);
  return f;
}
function waiting(f) {
  assert.equal(f.apply().applied, false);
  assert.equal(f.loop().frameSync.timeScale, 1);
}

// Loading, high initial levels, other players/camps/rooms, non-door buildings,
// Create requests, failed engine results, uncommitted VO, and mismatched UUIDs.
const rejected = [
  {owner: {playerId: 101}}, {owner: {roomId: 6}}, {owner: {campId: 8}},
  {info: {type: 2}}, {info: {uuid: 'another-door'}}, {op: {OperationType: 8}},
  {entityId: -1}, {entityId: null}, {entityId: undefined}, {entityId: 0},
  {entityId: 99}, {commit: false}, {info: {level: NaN}},
];
for (const invalid of rejected) {
  const f = started();
  f.leave();
  assert.equal(f.apply().reason, 'no battle');
  f.newMap('b');
  waiting(f);
  f.upgrade(invalid);
  waiting(f);
  assert.equal(f.state().door, undefined);
}
for (const mutation of [
  f => {f.td.playerId = 101;}, // spectating another player
  f => {f.loop().blackBoard.battleVo.battleType = 47;},
  f => {f.loop().blackBoard.battleVo.moduleConfig.syncModel = 1;},
  f => {f.loop().blackBoard.battleVo.isReplay = true;},
  f => {f.server._delegate = {};},
]) {
  const f = started();
  f.newMap('b');
  mutation(f);
  f.upgrade();
  waiting(f);
}

// A genuine own-door upgrade can happen between watcher polls; remember it,
// wait through HOLDING, and save THIS battle's original speed for Shift+[.
{
  const f = started();
  f.newMap('b', 1.6);
  f.upgrade();
  f.loop().curFSMState = 7;
  assert.equal(f.apply().applied, false);
  assert.equal(f.loop().frameSync.timeScale, 1.6);
  f.loop().curFSMState = 6;
  assert.equal(f.apply(3.1).resumed, true);
  assert.equal(f.loop().frameSync.timeScale, 3.1);
  assert.equal(f.restore().speed, 1.6);
  assert.equal(f.listeners.length, 0);
  assert.equal(f.state(), undefined);
}
// Previous-map proof cannot unlock the next map, even when reusing the loop.
{
  const f = started();
  f.newMap('b');
  f.upgrade();
  const loop = f.loop();
  loop._battleUUID = 'c';
  loop.frameSync = {timeScale: 1};
  waiting(f);
}
// A replaced frameSync with the same UUID also invalidates the confirmation.
{
  const f = started();
  f.newMap('b');
  f.upgrade();
  f.loop().frameSync = {timeScale: 1};
  waiting(f);
}
// New map needs its own confirmation; non-auto flows never resume implicitly.
{
  const f = started();
  f.newMap('b');
  f.upgrade();
  assert.equal(f.apply().resumed, true);
  f.newMap('c');
  waiting(f);
  f.upgrade();
  assert.equal(f.apply(2.8, true, false).reason, 'battle changed');
  assert.equal(f.loop().frameSync.timeScale, 1);
  assert.equal(f.apply().resumed, true);
}
// Shift+[ while loading/waiting removes the listener without changing a new map.
for (const loading of [true, false]) {
  const f = started();
  if (loading) f.leave(); else f.newMap('b');
  assert.equal(f.restore().restored, false);
  assert.equal(f.listeners.length, 0);
  assert.equal(f.state(), undefined);
  f.newMap('c');
  f.upgrade();
  assert.equal(f.apply().applied, false);
  assert.equal(f.loop().frameSync.timeScale, 1);
}
// A repeated manual activation cleans up the old listener.
{
  const f = started();
  f.apply(3.1, false);
  assert.equal(f.listeners.length, 1);
  f.restore();
  assert.equal(f.listeners.length, 0);
}
console.log('speed guards passed');
