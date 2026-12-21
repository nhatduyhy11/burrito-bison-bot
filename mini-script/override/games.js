// Per-game adapters for override-core.js (bbb-1zz). Each activity minigame here ends a round
// by calling one method that sends {id:2, score:encodeScore()} through
// ActivityModule.doCommonOperation; the core wraps that method. An adapter says:
//   ready()           true once the game's code is loaded, without forcing any module to load
//   proto()           prototype that owns the send method
//   method            name of the send method (the one place the score leaves the client)
//   guard             optional: other methods on proto() that do nothing while a send is held
//   running()         true while a round is in play (its rising edge marks round start)
//   active(self)      optional: should this call be overridden (default: a round was seen)
//   getScore/setScore read and write the score that encodeScore() reads
//   hold/beforeSend   optional: freeze the board while the send is held / undo it before send
//   minSeconds(self, target, spp)  shortest believable round for `target`; spp from the CLI or null
window.__ovrGames = window.__ovrGames || {
  // TowerGame (activity 1311332). Score = floors (successCount); addFailedCount sends it.
  tower: (() => {
    const T = () => __require('TowerGameModule').TowerGame;
    const C = () => __require('TowerGameConst').TowerGameConst;
    return {
      ready: () => typeof window.__require === 'function',
      proto: () => T().prototype,
      method: 'addFailedCount',
      running: () => !!(T().Ins && T().Ins.getVariable(C().gameStartNow)),
      active: self => !!self.getVariable(C().gameStartNow),
      getScore: self => self.getVariable(C().successCount),
      setScore: (self, n) => self.setVariable(C().successCount, n),
      hold: self => self.setVariable(C().gameStartNow, false),        // freeze the board
      beforeSend: self => self.setVariable(C().gameStartNow, true),   // the original flips it off itself
      // The runtime bot needs about 1.9-2.5 s per floor; faster than that is not humanly possible.
      minSeconds: (_self, target, spp) => target * (spp ?? 2),
    };
  })(),

  // Flappy-bird style game (MiniGameBirdView, activity 1014333). Score = tubes passed
  // (MiniGameBirdViewComponent.point); onSuccess/onFail both call onResult, which sends it.
  // By then the component has already stopped the round (BirdGlobal.started = false, lock = true),
  // so no extra freeze is needed.
  bird: (() => {
    const G = () => __require('BirdGlobal').BirdGlobal;
    return {
      // The component class is registered only once MiniGameBirdView (its only importer) has loaded.
      ready: () => !!window.cc?.js?.getClassByName('MiniGameBirdViewComponent'),
      proto: () => __require('MiniGameBirdView').MiniGameBirdView.prototype,
      method: 'onResult',
      // Closing is allowed without a prompt once the round stopped; that would drop the held send.
      guard: ['onClickClose'],
      running: () => !!G().started,
      getScore: self => self.birdViewComponent.point,
      setScore: (self, n) => {
        const c = self.birdViewComponent;
        c.point = n;
        if (c.pointLabel) c.pointLabel.string = String(n);
      },
      // No hold by default: the score is overwritten and sent as soon as the round ends (user
      // decision 2026-12-21). --sec-per-point still forces target * spp if given. For reference, a
      // tube spawns every tubeWidth / velocity * (1 + xSpacing) s (~2 s with live params [250,1.8,90]).
      minSeconds: (_self, target, spp) => (spp != null ? target * spp : 0),
    };
  })(),
};
