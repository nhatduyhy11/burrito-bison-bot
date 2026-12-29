from playwright.async_api import Error as PlaywrightError

"""Temporarily override the live speed of the current battle loop."""

_FIND_MAIN_LOOP = """
const findMainLoop = () => {
  if (typeof window.__require !== "function" || typeof cc === "undefined") return null;
  const scene = cc.director.getScene();
  if (!scene) return null;
  const L = window.__require("BattleMainLoop").BattleMainLoop;
  const m = scene.getComponentInChildren(L);
  return m && m._battleUUID && m.frameSync && typeof m.setTimeScale === "function" ? m : null;
};
"""

# Bundle: TDServer.commitInfoToDelegate emits OperationPush AFTER the engine
# returns the affected entity ID (null/-1 on failure). Do not use UI clicks or
# an absolute door level: maps can start with different building levels.
_DOOR_MONITOR = """
const installDoorMonitor = (state) => {
  const server = window.__require("TDServer").TDServer.Ins;
  const td = window.__require("TDModule").TDModule.Ins;
  const player = window.__require("PlayerModule").PlayerModule.Ins;
  const proto = window.__require("BuildProto");
  const event = window.__require("TDServerEventType").TDServerEventType.OperationPush;
  const battleType = window.__require("BattleProto").EBattleType_Battle_Enum;
  const syncType = window.__require("BattleRoomHelper").EFrameSyncType;
  const states = window.__require("BattleFSMConfig").FSM_STATE;
  state.isMap = (m) => {
    const vo = m && m.blackBoard && m.blackBoard.battleVo;
    return vo && !vo.isReplay && vo.battleType === battleType.EBattleTypeHangUpSystem
      && vo.moduleConfig.syncModel === syncType.Local;
  };
  state.isTicking = (m) => m.curFSMState === states.FIGHT_TICKING;
  state.onOperation = (_event, args) => {
    // A listener must never interrupt the game's own event dispatch.
    try {
      const [op, entityId] = args || [];
      const m = findMainLoop();
      if (!state.isMap(m) || server._delegate !== m.blackBoard.delegateServer) return;
      if (!op || op.OperationType !== proto.EOperationType_Build_Enum.Upgrade
          || !Number.isFinite(entityId) || entityId <= 0) return;
      const info = op.info;
      const owner = op.playerInfo;
      if (!owner || !td.playerId || td.playerId !== player.playerId
          || owner.playerId !== td.playerId || !td.myRoomId
          || owner.roomId !== td.myRoomId || owner.campId !== td.myCampId) return;
      if (!info || info.type !== proto.EBuildType_Build_Enum.Door
          || !info.uuid || !Number.isFinite(info.level) || info.level <= 0) return;
      const ownDoor = td.myPlayerEntity && td.myPlayerEntity.getBuildByUuid(info.uuid);
      if (!ownDoor || ownDoor.type !== proto.EBuildType_Build_Enum.Door
          || ownDoor.uuid !== info.uuid || ownDoor.level !== info.level) return;
      if (server._delegate.getAliveEntityIdByUuid(info.uuid, owner.campId) !== entityId) return;
      state.door = {loop: m, uuid: m._battleUUID, sync: m.frameSync,
                    playerId: td.playerId, roomId: td.myRoomId, doorUuid: info.uuid};
    } catch (_) {
      // Missing/changed game APIs fail closed: leave the next map at normal speed.
    }
  };
  server.addListener(event, state.onOperation, state);
  state.cleanup = () => server.removeListener(event, state.onOperation, state);
  state.ownsDoor = () => {
    const d = state.door;
    const ownDoor = d && td.myPlayerEntity && td.myPlayerEntity.getBuildByUuid(d.doorUuid);
    return d && d.playerId === td.playerId && td.playerId === player.playerId
      && d.roomId === td.myRoomId && ownDoor && ownDoor.type === proto.EBuildType_Build_Enum.Door;
  };
};
"""

APPLY_SCRIPT = (
    "([scale, reapply, rememberMaps]) => {"
    + _FIND_MAIN_LOOP
    + _DOOR_MONITOR
    + """
  const m = findMainLoop();
  if (!m) return {applied: false, reason: "no battle"};
  let state = window.__hauntedRoomSpeed;
  const changed = !state || state.loop !== m || state.uuid !== m._battleUUID
    || state.sync !== m.frameSync;
  if (reapply && changed) {
    if (!rememberMaps || !state) return {applied: false, reason: "battle changed"};
    const d = state.door;
    if (!state.isMap(m) || !state.isTicking(m) || !d || d.loop !== m
        || d.uuid !== m._battleUUID || d.sync !== m.frameSync || !state.ownsDoor()) {
      return {applied: false, reason: "waiting for own door upgrade"};
    }
  }
  // Do not re-apply during pauses, room selection or settlement either.
  if (reapply && rememberMaps && state.isMap(m) && !state.isTicking(m)) {
    return {applied: false, reason: "waiting for battle"};
  }
  const before = m.frameSync.timeScale;
  if (!Number.isFinite(before)) return {applied: false, reason: "battle speed unavailable"};
  if (!reapply) {
    if (state && state.cleanup) state.cleanup();
    state = {};
    installDoorMonitor(state);
    window.__hauntedRoomSpeed = state;
  }
  if (!reapply || changed) {
    state.loop = m;
    state.uuid = m._battleUUID;
    state.sync = m.frameSync;
    state.original = before;
  }
  if (before !== scale) m.setTimeScale(scale);
  return {applied: true, before, timeScale: m.frameSync.timeScale, resumed: reapply && changed};
}"""
)

READ_SCRIPT = (
    "() => {"
    + _FIND_MAIN_LOOP
    + """
  const m = findMainLoop();
  if (!m) return {found: false, reason: "no battle"};
  const speed = m.frameSync.timeScale;
  if (!Number.isFinite(speed)) return {found: false, reason: "battle speed unavailable"};
  return {found: true, speed};
}"""
)

RESTORE_SCRIPT = (
    "() => {"
    + _FIND_MAIN_LOOP
    + """
  const state = window.__hauntedRoomSpeed;
  if (!state) return {restored: false};
  delete window.__hauntedRoomSpeed;
  if (state.cleanup) state.cleanup();
  const m = findMainLoop();
  if (!m || state.loop !== m || state.uuid !== m._battleUUID
      || state.sync !== m.frameSync) return {restored: false};
  m.setTimeScale(state.original);
  return {restored: true, speed: state.original};
}"""
)


async def find_game_frame(page):
    """Return the frame that hosts the Cocos game module loader."""
    for frame in [page.main_frame, *page.frames]:
        try:
            if await frame.evaluate(
                "() => typeof window.__require === 'function' && typeof cc !== 'undefined'"
            ):
                return frame
        except PlaywrightError:
            continue
    return None


async def apply_battle_speed(
    frame, scale: float, *, reapply: bool = False, remember_maps: bool = False
) -> dict:
    return await frame.evaluate(APPLY_SCRIPT, [scale, reapply, remember_maps])


async def read_battle_speed(frame) -> dict:
    return await frame.evaluate(READ_SCRIPT)


async def restore_battle_speed(frame) -> dict:
    return await frame.evaluate(RESTORE_SCRIPT)
