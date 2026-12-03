// Offline port of the TowerGame mini game logic (bbb-6k5.4).
//
// Ported from the client modules TowerGameModule, BlockComp, HookComp,
// LineComp and ActViewTowerEvn (bundle main.accf8). Cocos only drove the frame
// loop and drew sprites; every rule below is plain math, so this file has no
// engine, no assets and no server calls. The start op ({id:1}) and the score
// op ({id:2}) are gone: the game ends locally and reports the floor count.
//
// Coordinates are the game's design coordinates: origin at the centre of the
// play area, y up, x in [-360, 360], visible y in [-rootHeight/2, rootHeight/2].
// Blocks are anchored at their top centre (anchorY = 1), so block.y is the top
// edge and line.y is the top of the tower.
//
// Frame order follows the client: ActViewTowerEvn.update (fps tick, spawn,
// movement tick, block updates, edge check, cleanup), then HookComp.update,
// then LineComp.update, then tweens and timers.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.TowerCore = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // Sizes read at runtime from the live game (tower-runtime state.jsonl).
  const DEFAULTS = {
    blockWidth: 382,
    blockHeight: 278,
    ropeHeight: 450,   // hook node height
    evnHeight: 1680,   // background node height
    rootHeight: 1280,  // visible play area height
    halfWidth: 360,    // tower collapses when the top block edge passes this
    lineY: -420,       // -(rootHeight/2 - 220): top of the base
    angleBase: 20,     // degrees; hardMode would use 90 but nothing enables it
    hardMode: false,
  };

  const S = {
    SWING: 'SWING', BEFORE_DROP: 'BEFORE_DROP', DROP: 'DROP', LAND: 'LAND',
    ROTATE_LEFT: 'ROTATE_LEFT', ROTATE_RIGHT: 'ROTATE_RIGHT', OUT: 'OUT',
  };
  const M = {
    hookDown: 'HOOK_DOWN_MOVEMENT', hookUp: 'HOOK_UP_MOVEMENT',
    blockDown: 'BLOCK_DOWN_MOVEMENT', blockMove: 'BLOCK_MOVE_MOVEMENT',
    lineMove: 'lineMoveMovement', moveDown: 'moveDownMovement',
  };
  const FALL_DOWN_MS = 300;
  const INIT_DELAY_MS = 500;
  const HOOK_STATUS = { DOWN: 'hookDown', UP: 'hookUp', NORMAL: 'hookNormal' };

  // Small seeded PRNG so headless runs are reproducible.
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  class TowerGame {
    constructor(options = {}) {
      this.cfg = Object.assign({}, DEFAULTS, options.config || {});
      this.random = options.random || Math.random;
      this.onEvent = options.onEvent || null;
      this.reset();
    }

    reset() {
      const c = this.cfg;
      this.now = 0;
      this.started = false;   // gameStartNow
      this.ended = false;
      this.initDone = false;  // isInitDone
      this.fallDown = false;  // FALL_DOWN
      this.successCount = 0;
      this.failedCount = 0;
      this.blockCount = 0;
      this.initialAngle = 0;
      this.lastTime = 0;
      this.fps = 60;
      this.moves = {};
      this.startArr = [];
      this.endArr = [];
      this.blocks = [];
      this.topBlock = null;
      this.dropXStore = [];
      this.blockOffsetX = 0;
      this.timers = [];
      this.tweens = [];
      this.events = [];
      this.hook = { x: 0, y: c.evnHeight / 2 + c.ropeHeight, rotation: 0 };
      this.hookX = 0;
      this.hookY = this.hook.y;
      this.line = { x: 0, y: c.lineY };
      this.ground = { y: c.lineY };  // render only: base follows the camera scroll
    }

    // ActViewTowerEvn.startGame + ActViewTowerGame.initGame, without the server op.
    start(now) {
      this.reset();
      this.now = now;
      this.started = true;
      this._callLater(INIT_DELAY_MS, () => { this.initDone = true; });
    }

    // ActViewTowerEvn.clickGame (TOUCH_END on the play area).
    tap(now) {
      if (!this.started || this.hookStatus(now) !== HOOK_STATUS.NORMAL) return false;
      const block = this._block(this.blockCount);
      if (!block || block.status !== S.SWING) return false;
      this._setMove(M.hookUp, 500, now);
      block.status = S.BEFORE_DROP;
      return true;
    }

    hookStatus(now = this.now) {
      if (this._moving(M.hookDown, now)) return HOOK_STATUS.DOWN;
      if (this._moving(M.hookUp, now)) return HOOK_STATUS.UP;
      return HOOK_STATUS.NORMAL;
    }

    currentBlock() {
      return this._block(this.blockCount) || null;
    }

    // One rendered frame at page time `now` (ms).
    frame(now) {
      this.now = now;
      // ActViewTowerEvn.update
      this.fps = this.lastTime === 0 ? 60 : 1000 / (now - this.lastTime);
      this.lastTime = now;
      if (this.initDone) this._startAnimate();
      this._tickMoves();
      this._updateInstances();
      this._checkInstances();
      // HookComp.update, LineComp.update
      this._updateHook();
      this._updateLine();
      // Tweens and scheduled callbacks run after component updates.
      this._runTweens();
      this._runTimers();
    }

    swingX(now, angle = this.initialAngle) {
      const deg = 180 * angle * Math.sin(now / 400) / Math.PI;
      return -(this.hookX + this.cfg.ropeHeight * Math.cos((deg - 90) * Math.PI / 180));
    }

    snapshot() {
      const b = this.currentBlock();
      return {
        now: this.now, started: this.started, ended: this.ended, n: this.successCount,
        id: this.blockCount, fps: this.fps, hook: this.hookStatus(),
        status: b ? b.status : null, angle: this.initialAngle,
        bx: b ? b.x : null, by: b ? b.y : null, lx: this.line.x, ly: this.line.y,
        sum: this.dropXStore.reduce((a, x) => a + x, 0), offsetX: this.blockOffsetX,
      };
    }

    // --- TowerGameModule -------------------------------------------------

    _emit(type, data) {
      const event = Object.assign({ type, now: this.now }, data);
      this.events.push(event);
      if (this.onEvent) this.onEvent(event);
    }

    _block(id) {
      for (let i = this.blocks.length - 1; i >= 0; i -= 1) {
        if (this.blocks[i].id === id) return this.blocks[i];
      }
      return undefined;
    }

    _initialAngle() {
      const base = this.cfg.hardMode ? 90 : this.cfg.angleBase;
      const deg = this.random() * 5 + base;
      const sign = this.random() < 0.5 ? -1 : 1;
      return Math.PI * deg * sign / 180;
    }

    _ppf(value) {
      return value / this.fps;
    }

    _moveDownValue(ppf) {
      const h = this.cfg.blockHeight;
      return ppf(this.successCount <= 2 ? 1.25 * h : 2 * h);
    }

    _landVelocity(now) {
      return this.successCount < 5 ? 0 : 0.004 * Math.cos(now / 200) * this.blockOffsetX;
    }

    _startAnimate() {
      if (!this.started) return;
      const angle = this._initialAngle();
      const last = this._block(this.blockCount);
      // The client checks [LAND || OUT].indexOf(status), i.e. LAND only.
      if (last && last.status !== S.LAND) return;
      for (const key of [M.moveDown, M.hookUp, M.blockMove, M.lineMove]) {
        if (this._moving(key, this.now)) return;
      }
      this.blockCount += 1;
      this.initialAngle = angle;
      this._setMove(M.hookDown, 500, this.now);
      this._setMove(M.blockDown, 500, this.now);
      this._createBlock();
    }

    _createBlock() {
      const c = this.cfg;
      const y = c.evnHeight / 2 + c.blockHeight / 2;
      this.blocks.push({
        id: this.blockCount, name: 'block_' + this.blockCount, status: S.SWING,
        x: 0, y, angle: 0, initBlockY: y, blockY: 0, vy: 0, ay: 0, startDropTime: 0,
        outwardOffset: 0, outwardAngle: 0, originHypotenuse: 0, speed: 0,
        active: true, destroyed: false, perfect: false,
      });
    }

    _updateBlockOffsetX(x) {
      this.dropXStore.push(x);
      const sum = this.dropXStore.reduce((a, v) => a + v, 0);
      this.blockOffsetX = this.dropXStore.length * sum / 5;
    }

    _addFailedCount() {
      this.failedCount += 1;
      if (this.failedCount >= 1 && this.started) {
        this.started = false;
        this.ended = true;
        this._emit('end', { score: this.successCount });
      }
    }

    _updateInstances() {
      if (!this.started) return;
      for (const b of this.blocks) this._updateBlock(b);
      const top = this.topBlock;
      if (top && !top.destroyed) {
        const half = 0.5 * this.cfg.blockWidth;
        const edge = this.cfg.halfWidth;
        if (top.x + half > edge) {
          this.topBlock = null;
          this._blockFallDown(-30, 'right');
        } else if (top.x - half < -edge) {
          this.topBlock = null;
          this._blockFallDown(30, 'left');
        }
      }
    }

    _checkInstances() {
      // The client destroys these nodes but keeps updating them; they no
      // longer affect play (only the line and the top block do), so drop them
      // to keep long headless runs O(visible blocks) per frame.
      const limit = -this.cfg.evnHeight / 2;
      for (const b of this.blocks) if (b.y < limit) b.destroyed = true;
      if (this.blocks.length && this.blocks[0].destroyed) {
        this.blocks = this.blocks.filter((b) => !b.destroyed);
      }
    }

    _blockFallDown(angleDeg, side) {
      this.fallDown = true;
      let lowY = Number.MAX_VALUE;
      let lowX = 0;
      for (const b of this.blocks) if (b.y < lowY) { lowY = b.y; lowX = b.x; }
      const rad = Math.PI / 180 * angleDeg;
      for (const b of this.blocks) {
        const dx = b.x - lowX;
        const dy = b.y - lowY;
        const tx = dx * Math.cos(rad) - dy * Math.sin(rad) + lowX;
        const ty = dy * Math.cos(rad) + dx * Math.sin(rad) + lowY;
        this.tweens.push({ block: b, start: this.now, from: { x: b.x, y: b.y, angle: b.angle }, to: { x: tx, y: ty, angle: angleDeg } });
      }
      this._emit('collapse', { side, score: this.successCount });
      this._callLater(FALL_DOWN_MS, () => this._addFailedCount());
    }

    // --- time movements (setTimeMovement / getTimeMovement) --------------

    _setMove(key, duration, now) {
      this.moves[key] = { startTime: now, endTime: now + duration, duration, store: {} };
    }

    _moving(key, now) {
      const m = this.moves[key];
      return !!m && now <= m.endTime;
    }

    _getMove(key, ranges, apply, opts = {}) {
      const m = this.moves[key];
      if (!m) return;
      const name = opts.name || 'default';
      if (!m.processing) {
        this.startArr.push(key);
        m.store[name] = ranges.map(([start, end]) => ({ start, end }));
      }
      const store = m.store[name];
      const run = (finished) => {
        const elapsed = finished ? m.duration : this.now - m.startTime;
        if (store) apply(...store.map((s) => (s.end - s.start) * elapsed / m.duration + s.start));
      };
      if (this._moving(key, this.now)) run(false);
      else {
        this.endArr.push(key);
        run(true);
        if (opts.after) opts.after();
      }
    }

    _tickMoves() {
      for (const key of this.startArr) if (this.moves[key]) this.moves[key].processing = true;
      this.startArr = [];
      for (const key of this.endArr) delete this.moves[key];
      this.endArr = [];
    }

    // --- BlockComp -------------------------------------------------------

    _updateBlock(b) {
      if (!this.started) return;
      const c = this.cfg;
      const t = this.now;
      const line = this.line;
      switch (b.status) {
        case S.SWING:
          this._getMove(M.blockDown, [[b.initBlockY, b.initBlockY - c.ropeHeight / 2]], (v) => { b.initBlockY = v; }, { name: 'block' });
          this._swing(b);
          break;
        case S.BEFORE_DROP:
          b.ay = this._ppf(3e-4 * c.evnHeight);
          b.startDropTime = t;
          b.status = S.DROP;
          this._emit('drop', { id: b.id, x: b.x });
          break;
        case S.DROP: {
          const dt = t - b.startDropTime;
          b.startDropTime = t;
          b.vy += b.ay * dt;
          let y = b.y - b.vy * dt + 0.5 * b.ay * dt * dt;
          const hit = this._collision(b);
          if (y - c.blockHeight <= line.y && hit !== 1) y = line.y + c.blockHeight;
          b.y = y;
          const top = line.y + c.blockHeight;
          if (hit === 1) {
            this._checkBlockOut(b);
          } else if (hit === 2 || hit === 3) {
            b.status = hit === 2 ? S.ROTATE_LEFT : S.ROTATE_RIGHT;
            b.blockY = top;
            const pivot = hit === 2 ? line.x - 0.6 * c.blockWidth : line.x + 0.6 * c.blockWidth;
            b.outwardOffset = Math.abs(b.x - pivot);
            b.outwardAngle = Math.atan(c.blockHeight / Math.abs(b.outwardOffset));
            b.originHypotenuse = Math.sqrt(c.blockHeight ** 2 + b.outwardOffset ** 2);
            this._emit('miss', { id: b.id, x: b.x, line: line.x, side: hit === 2 ? 'left' : 'right' });
          } else if (hit === 4 || hit === 5) {
            b.status = S.LAND;
            b.perfect = hit === 5;
            this.successCount += 1;
            this._setMove(M.moveDown, 500, t);
            this._setMove(M.blockMove, 500, t);
            this._setMove(M.lineMove, 500, t);
            const dx = b.x - line.x;
            line.y = top;
            line.x = b.x;
            b.blockY = top;
            this._updateBlockOffsetX(b.x);
            this.topBlock = b;
            this._emit('land', { id: b.id, n: this.successCount, x: b.x, dx, perfect: b.perfect, offsetX: this.blockOffsetX });
          }
          break;
        }
        case S.ROTATE_LEFT:
        case S.ROTATE_RIGHT: {
          const right = b.status === S.ROTATE_RIGHT;
          b.speed += 5;
          const u = right ? -1 : 1;
          if (right ? b.angle < -60 : b.angle > 60) {
            b.angle += b.speed / 8 * u;
            b.y -= this._ppf(0.7 * c.evnHeight);
            b.x += this._ppf(216) * -u;
          } else {
            let d = (c.blockWidth / 2 - b.outwardOffset) / (c.blockWidth / 2);
            d = d > 0.5 ? d : 0.5;
            b.angle += b.speed * d * u;
            const deg = right
              ? 180 * b.outwardAngle / Math.PI + b.angle
              : 180 - 180 * b.outwardAngle / Math.PI + b.angle;
            const px = right ? line.x + c.blockWidth / 2 : line.x - c.blockWidth / 2;
            b.x = px + Math.cos(deg * Math.PI / 180) * b.originHypotenuse;
            b.y = line.y + Math.sin(deg * Math.PI / 180) * b.originHypotenuse;
          }
          this._checkBlockOut(b);
          break;
        }
        case S.LAND:
          if (this.fallDown) break;
          b.speed = 0;
          this._getMove(M.blockMove, [[b.blockY, b.blockY - this._moveDownValue((v) => v / 2)]], (v) => { b.y = v; }, { name: b.name });
          b.blockY = b.y;
          b.x += this._landVelocity(t);
          break;
        default:
          break;
      }
    }

    _swing(b) {
      if (b.status !== S.SWING) return;
      const o = this.initialAngle * Math.sin(this.now / 400);
      const deg = 180 * o / Math.PI;
      const r = this.cfg.ropeHeight;
      b.x = -(this.hookX + r * Math.cos((deg - 90) * Math.PI / 180));
      b.y = this.hookY + r * Math.sin((deg - 90) * Math.PI / 180) + 10;
    }

    // 0 = no contact, 1 = clean miss, 2/3 = tip over left/right, 4 = land, 5 = perfect.
    _collision(b) {
      const w = this.cfg.blockWidth;
      const line = this.line;
      if (!(b.y - this.cfg.blockHeight <= line.y)) return 0;
      if (b.x + w / 2 < line.x - w / 2 || b.x - w / 2 > line.x + w / 2) return 1;
      if (b.x < line.x - 0.5 * w) return 2;
      if (b.x > line.x + 0.5 * w) return 3;
      if (b.x > line.x - 0.05 * w && b.x < line.x + 0.05 * w) return 5;
      return 4;
    }

    _checkBlockOut(b) {
      if (b.y - this.cfg.blockHeight <= -this.cfg.evnHeight / 2) {
        b.status = S.OUT;
        b.active = false;
        this._addFailedCount();
      }
    }

    // --- HookComp / LineComp ---------------------------------------------

    _updateHook() {
      if (!this.started) return;
      const c = this.cfg;
      const hook = this.hook;
      this._getMove(M.hookUp, [[hook.y, hook.y + c.ropeHeight]], (v) => { hook.y = v; }, {
        after: () => { hook.y = c.evnHeight / 2 + c.ropeHeight; },
      });
      this._getMove(M.hookDown, [[hook.y, hook.y - c.ropeHeight]], (v) => { hook.y = v; }, { name: 'hook' });
      hook.rotation = 180 * this.initialAngle * Math.sin(this.now / 400) / Math.PI;
      this.hookX = hook.x;
      this.hookY = hook.y;
    }

    _updateLine() {
      if (!this.started) return;
      const line = this.line;
      const ground = this.ground;
      const half = (v) => v / 2;
      this._getMove(M.lineMove, [[line.y, line.y - this._moveDownValue(half)]], (v) => { line.y = v; }, { name: 'line' });
      this._getMove(M.lineMove, [[ground.y, ground.y - this._moveDownValue(half)]], (v) => { ground.y = v; }, { name: 'ground' });
      line.x += this._landVelocity(this.now);
    }

    // --- tweens and timers -----------------------------------------------

    _runTweens() {
      this.tweens = this.tweens.filter((tw) => {
        const k = Math.min(1, (this.now - tw.start) / FALL_DOWN_MS);
        for (const key of ['x', 'y', 'angle']) tw.block[key] = tw.from[key] + (tw.to[key] - tw.from[key]) * k;
        return k < 1;
      });
    }

    _callLater(ms, fn) {
      this.timers.push({ at: this.now + ms, fn });
    }

    _runTimers() {
      const due = this.timers.filter((t) => this.now >= t.at);
      this.timers = this.timers.filter((t) => this.now < t.at);
      for (const t of due) t.fn();
    }
  }

  return { TowerGame, DEFAULTS, STATUS: S, HOOK_STATUS, mulberry32 };
});
