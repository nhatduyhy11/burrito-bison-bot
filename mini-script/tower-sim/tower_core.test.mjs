// node --test mini-script/tower-sim/
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { TowerGame, STATUS, mulberry32 } = require('./tower_core.js');
const { playOne } = require('./headless.js');

const FRAME = 1000 / 30;

function startedGame(seed = 7) {
  const game = new TowerGame({ random: mulberry32(seed) });
  let now = 1000;
  game.start(now);
  // Run until the first block hangs on a resting hook.
  while (!(game.currentBlock() && game.hookStatus(now) === 'hookNormal')) {
    now += FRAME;
    game.frame(now);
  }
  return { game, now };
}

// Tap when the swing passes `target`, then run until the block resolves.
function dropAt(game, now, target) {
  let prev = game.currentBlock().x;
  for (let i = 0; ; i += 1) {
    assert.ok(i < 300, 'swing never crossed the target');
    now += FRAME;
    game.frame(now);
    const x = game.currentBlock().x;
    if (Math.sign(prev - target) !== Math.sign(x - target)) break;
    prev = x;
  }
  assert.equal(game.tap(now + 1), true);
  const block = game.currentBlock();
  for (let i = 0; ![STATUS.LAND, STATUS.OUT].includes(block.status) && !game.ended; i += 1) {
    assert.ok(i < 600, 'block never resolved');
    now += FRAME;
    game.frame(now);
  }
  return { block, now };
}

test('first block hangs below the hook at swing x', () => {
  const { game, now } = startedGame();
  const b = game.currentBlock();
  assert.equal(b.status, STATUS.SWING);
  assert.ok(Math.abs(b.x - game.swingX(now)) < 1e-9);
  assert.ok(Math.abs(game.initialAngle) >= Math.PI * 20 / 180);
  assert.ok(Math.abs(game.initialAngle) <= Math.PI * 25 / 180);
});

test('taps are ignored while the hook moves', () => {
  const game = new TowerGame({ random: mulberry32(1) });
  game.start(1000);
  game.frame(1000 + FRAME);
  game.frame(1600); // init done, first block spawned, hook going down
  game.frame(1600 + FRAME);
  assert.equal(game.hookStatus(1650), 'hookDown');
  assert.equal(game.tap(1650), false);
});

test('a centred drop lands and raises the line by one block', () => {
  const { game, now } = startedGame();
  const lineY = game.line.y;
  const { block } = dropAt(game, now, 0);
  assert.equal(block.status, STATUS.LAND);
  assert.equal(game.successCount, 1);
  assert.ok(Math.abs(game.line.y - (lineY + game.cfg.blockHeight)) < 1e-9);
  assert.equal(game.line.x, block.x);
  assert.equal(game.ended, false);
});

test('collision classes match the client thresholds', () => {
  const game = new TowerGame();
  const w = game.cfg.blockWidth;
  const b = { x: 0, y: game.line.y + game.cfg.blockHeight };
  const cls = (x) => game._collision(Object.assign({}, b, { x }));
  assert.equal(cls(0.04 * w), 5);
  assert.equal(cls(0.3 * w), 4);
  assert.equal(cls(-0.7 * w), 2);
  assert.equal(cls(0.7 * w), 3);
  assert.equal(cls(1.1 * w), 1);
  assert.equal(game._collision(Object.assign({}, b, { y: b.y + 1 })), 0);
});

test('an off-centre drop tips over and ends the game locally', () => {
  const { game, now } = startedGame(3);
  // Swing amplitude is under 0.5w, so a miss needs the tower off-centre:
  // land block 1 near one edge, then drop block 2 near the other.
  // Stay inside the edge check (top block edge must not pass +-360).
  const amp = () => Math.min(game.cfg.ropeHeight * Math.sin(Math.abs(game.initialAngle)) - 10, 150);
  const first = dropAt(game, now, amp());
  assert.equal(first.block.status, STATUS.LAND);
  let t = first.now;
  for (let i = 0; !(game.currentBlock() !== first.block && game.hookStatus(t) === 'hookNormal'); i += 1) {
    assert.ok(i < 300 && !game.ended, 'next block never spawned');
    t += FRAME;
    game.frame(t);
  }
  const target = -amp();
  const ends = [];
  game.onEvent = (e) => { if (e.type === 'end') ends.push(e); };
  dropAt(game, t, target);
  assert.equal(game.ended, true);
  assert.deepEqual(ends.map((e) => e.score), [1]);
});

test('headless play is deterministic per seed and balance beats naive', () => {
  const args = { fps: 30, jitter: 0, maxFloors: 400, verbose: false };
  const a = playOne(Object.assign({ policy: 'balance' }, args), 11);
  const b = playOne(Object.assign({ policy: 'balance' }, args), 11);
  assert.deepEqual(a, b);
  const naive = playOne(Object.assign({ policy: 'naive' }, args), 11);
  assert.equal(a.floors, 400);
  assert.ok(naive.floors < a.floors);
  assert.equal(naive.reason, 'collapse');
});
