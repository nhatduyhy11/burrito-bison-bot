// Server answers for the isolated battle page: requests that would reach a socket / room server
// are logged or answered locally (player data, pause, team speed, QuitRoom).

export function stubNetwork({ M, report, step, myPid, summonerDerma, players = [] }) {
  const net = (what, extra) => {
    report.netCalls.push({ what, extra });
    if (report.netCalls.length <= 50) console.warn("[sim] stubbed net call", what, extra || "");
  };
  for (const name of ["SocketMgr", "GameRoomSocket"]) {
    const sock = M(name).Ins;
    sock.send = function (module, cmd, c2s) {
      let cmdName = cmd;
      try { cmdName = this.getCmdName(module, cmd); } catch (e) { /* keep number */ }
      net(`${name}.send`, { module, cmd: cmdName });
    };
  }
  const PlayerModule = M("PlayerModule");
  PlayerModule.Ins.getMultiPlayerData = async () => { net("PlayerModule.getMultiPlayerData (resolved locally)"); };
  // Shape of PlayerModule.updatePlayerInfo's holder; only playerId is known (from StartGameP).
  // derma: worn Summoner skin from the profile (summonerWorn); the battle reads it through
  // getSiglePlayerData -> SummonerUtils.getSummonerModel. Unset = default Summoner model.
  const me = players.find((p) => p.playerId === Number(myPid));
  // The profile's worn skin wins; without one, the capture's (Đêm Đỏ team info).
  const derma = summonerDerma ?? me?.derma ?? 0;
  const info = { playerId: myPid, name: me?.name, ...(derma ? { derma } : {}) };
  PlayerModule.Ins._playerInfo = { info, playerMoney: undefined, compressionFightCap: 0, speedCardEndDt: 0 };
  // Other players (Đêm Đỏ guest): the battle reads them through getSiglePlayerData, which serves the
  // base-info cache before asking the server. Seed it so the guest gets a name (not "undefined").
  // dt far ahead: the entry never expires (dt + CACHE_DURA >= server time).
  for (const p of players) {
    if (p === me) continue;
    PlayerModule.Ins._basePlayerCacheData.set(PlayerModule.Ins.getPlayerDataKey(p.playerId),
      { pInfo: { playerId: p.playerId, name: p.name, ...(p.derma ? { derma: p.derma } : {}) }, lastGetDataDt: 0, dt: 4e12 });
  }
  step("player", { playerId: PlayerModule.Ins.playerId, derma: info.derma || 0, players: players.map((p) => `${p.playerId}:${p.name}:${p.derma}`) });
}

// Pause button (TDBattleFrame._onClickClose): TDServerProxy.pauseBattle sends SetPause and opens
// TDBattlePausePanel only from SetPauseR. Answer locally (no reward preview). The open panel is a
// blocking view, so the director pauses the battle; Continue sends SetPause 0 and the director
// resumes when the panel closes. Quit dispatches AbandonBattle -> battle ends -> QuitRoom.
export function stubPause({ M, step }) {
  M("BuildProxy").Ins.SetPauseRequest = function (req, cbs) {
    step("SetPause (local)", { isPause: req.isPause, frame: req.frame });
    const cb = cbs && cbs[0];
    if (cb) setTimeout(() => cb({ err: 0, showRewards: null }), 0);
  };
}

// Speed button in team battles (TDBattleTeamFrame / TDBattleTeamHighFrame = Blood Night /
// TDBattleWerewolfFrame): _setTimeSpeed calls TDModule.setBattleSpeed, which sends
// BuildRoomProxy.SetSpeedRequest({speed: 10 * timeScale}) to the room server and commits the
// SetSpeed op only from its callback. There is no room server here: answer locally so the op
// goes through the Local path like campaign's.
export function stubRoomSpeed({ M, step }) {
  M("BuildRoomProxy").Ins.SetSpeedRequest = function (req, cbs) {
    step("SetSpeedRequest (local)", { speed: req.speed });
    const cb = cbs && cbs[0];
    if (cb) setTimeout(() => cb({ err: 0 }), 0);
  };
}

export function stubQuitRoom({ M, report, step, rb, play, onQuit }) {
  M("BuildProxy").Ins.QuitRoomRequest = function (req, cbs) {
    report.quit = { type: req.type, extra: req.extra, endFrame: req.endFrame, totalTime: req.totalTime, battleType: req.battleType };
    // Play mode: keep the op log the game would upload, so a played battle can be replayed.
    if (play) report.quit.operations = rb.listItems(req.operations).map((o) => ({ operationType: o.operationType, playerId: o.playerId, operFrame: o.operFrame, index: o.index, args: o.args }));
    step("QuitRoom (local)", { type: req.type, endFrame: req.endFrame, totalTime: req.totalTime });
    const cb = cbs && cbs[0];
    if (cb) setTimeout(() => cb({ err: 0, result: req.type, clientReward: null, otherReward: null, extra: req.extra }), 0);
    onQuit();
  };
}
