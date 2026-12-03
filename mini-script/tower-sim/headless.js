#!/usr/bin/env node
// Headless runner for the offline TowerGame port: plays many games with a
// simple policy at a fixed frame rate and prints the floor distribution.
//
//   node mini-script/tower-sim/headless.js --games 200 --fps 30 --policy balance
'use strict';

const { TowerGame, mulberry32 } = require('./tower_core');
const { POLICIES, shouldTap } = require('./policy');

function parseArgs(argv) {
  const args = { games: 100, fps: 30, jitter: 0, policy: 'balance', seed: 1, maxFloors: 1000, verbose: false };
  for (let i = 0; i < argv.length; i += 1) {
    const key = argv[i];
    const next = () => argv[++i];
    if (key === '--games') args.games = Number(next());
    else if (key === '--fps') args.fps = Number(next());
    else if (key === '--jitter') args.jitter = Number(next());
    else if (key === '--policy') args.policy = next();
    else if (key === '--seed') args.seed = Number(next());
    else if (key === '--max-floors') args.maxFloors = Number(next());
    else if (key === '--verbose') args.verbose = true;
    else if (key === '-h' || key === '--help') {
      console.log('options: --games N --fps F --jitter MS --policy naive|balance --seed S --max-floors N --verbose');
      process.exit(0);
    } else throw new Error(`unknown option ${key}`);
  }
  return args;
}

function playOne(args, seed) {
  const rand = mulberry32(seed);
  const game = new TowerGame({ random: rand });
  const policy = POLICIES[args.policy];
  if (!policy) throw new Error(`unknown policy ${args.policy}`);
  const frameMs = 1000 / args.fps;
  let now = 1000;
  game.start(now);
  let reason = 'limit';
  let perfect = 0;
  game.onEvent = (e) => {
    if (e.type === 'land' && e.perfect) perfect += 1;
    if (e.type === 'collapse') reason = 'collapse';
    if (e.type === 'miss' && reason === 'limit') reason = 'miss';
    if (args.verbose && e.type !== 'drop') console.log(JSON.stringify(e));
  };
  while (!game.ended && game.successCount < args.maxFloors) {
    game.frame(now);
    const next = now + frameMs + (args.jitter ? (rand() * 2 - 1) * args.jitter : 0);
    if (shouldTap(game, policy(game), next)) {
      // The touch event arrives between frames.
      game.tap(now + (next - now) * 0.5);
    }
    now = next;
    if (now > 1000 + 3.6e6 * 24) break;
  }
  if (game.ended && reason === 'limit') reason = 'out';
  return { floors: game.successCount, reason, perfect };
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const results = [];
  for (let g = 0; g < args.games; g += 1) results.push(playOne(args, args.seed + g));
  const floors = results.map((r) => r.floors).sort((a, b) => a - b);
  const pick = (q) => floors[Math.min(floors.length - 1, Math.floor(q * floors.length))];
  const reasons = {};
  for (const r of results) reasons[r.reason] = (reasons[r.reason] || 0) + 1;
  const mean = floors.reduce((a, x) => a + x, 0) / floors.length;
  console.log(JSON.stringify({
    games: args.games, fps: args.fps, jitter: args.jitter, policy: args.policy,
    mean: Number(mean.toFixed(1)), min: floors[0], p25: pick(0.25), median: pick(0.5),
    p75: pick(0.75), max: floors[floors.length - 1], reasons,
  }));
}

if (require.main === module) main();

module.exports = { POLICIES, shouldTap, playOne };
