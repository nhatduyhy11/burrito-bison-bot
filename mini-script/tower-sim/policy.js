// Auto-play policies shared by the headless runner and the browser page.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./tower_core'));
  else root.TowerPolicy = factory(root.TowerCore);
})(typeof self !== 'undefined' ? self : this, function (core) {
  'use strict';

  const { HOOK_STATUS, STATUS } = core;

  // Where the next block should land. naive: centre of the top block.
  // balance: pull the sum of landed x back to 0 (the tower sway grows with
  // n * sum(x)), staying within 0.3w of the top block so it still lands.
  const POLICIES = {
    naive: (game) => game.line.x,
    balance: (game) => {
      const w = game.cfg.blockWidth;
      const sum = game.dropXStore.reduce((a, x) => a + x, 0);
      return Math.max(game.line.x - 0.3 * w, Math.min(game.line.x + 0.3 * w, -sum));
    },
  };

  // After a frame the block sits at x_k; a tap now freezes it there. Tap when
  // x_k is the closest frame position to the target on this crossing.
  function shouldTap(game, target, nextNow) {
    const block = game.currentBlock();
    if (!block || block.status !== STATUS.SWING) return false;
    if (game.hookStatus(game.now) !== HOOK_STATUS.NORMAL) return false;
    if (game.hookStatus(nextNow) !== HOOK_STATUS.NORMAL) return false;
    const xNow = block.x - target;
    const xNext = game.swingX(nextNow) - target;
    if (Math.sign(xNow) === Math.sign(xNext) && xNow !== 0) return false;
    return Math.abs(xNow) <= Math.abs(xNext);
  }

  return { POLICIES, shouldTap };
});
