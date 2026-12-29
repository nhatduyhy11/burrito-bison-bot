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

# Only the campaign runs a fully local, tick-driven simulation (robots included),
# so its speed can resume on the first tick, before the player is in bed.
_MAP_GUARDS = """
const isMap = (m) => {
  const vo = m.blackBoard && m.blackBoard.battleVo;
  const types = window.__require("BattleProto").EBattleType_Battle_Enum;
  const sync = window.__require("BattleRoomHelper").EFrameSyncType;
  return vo && !vo.isReplay && vo.battleType === types.EBattleTypeHangUpSystem
    && vo.moduleConfig.syncModel === sync.Local;
};
const isTicking = (m) =>
  m.curFSMState === window.__require("BattleFSMConfig").FSM_STATE.FIGHT_TICKING;
"""

APPLY_SCRIPT = (
    "([scale, reapply, rememberMaps]) => {"
    + _FIND_MAIN_LOOP
    + _MAP_GUARDS
    + """
  const m = findMainLoop();
  if (!m) return {applied: false, reason: "no battle"};
  let state = window.__hauntedRoomSpeed;
  const changed = !state || state.loop !== m || state.uuid !== m._battleUUID
    || state.sync !== m.frameSync;
  if (reapply && changed && (!rememberMaps || !state)) {
    return {applied: false, reason: "battle changed"};
  }
  // Never carry the speed into another mode, nor apply it while paused or settling.
  if (reapply && rememberMaps && (isMap(m) ? !isTicking(m) : changed)) {
    return {applied: false, reason: "waiting for battle"};
  }
  const before = m.frameSync.timeScale;
  if (!Number.isFinite(before)) return {applied: false, reason: "battle speed unavailable"};
  if (!reapply) {
    state = {};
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
