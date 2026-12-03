#!/usr/bin/env node
// Check the port against real runs logged by tower-runtime (state.jsonl).
// Logs stay local (.tmp/, gitignored), so this is a script, not a unit test.
//
//   node mini-script/tower-sim/validate.js [state.jsonl ...]
'use strict';

const fs = require('fs');
const path = require('path');
const { TowerGame, DEFAULTS } = require('./tower_core');

function defaultLogs() {
  const dir = path.join(__dirname, '..', '..', '.tmp', 'minigame');
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir)
    .filter((d) => d.startsWith('tower-runtime-'))
    .map((d) => path.join(dir, d, 'state.jsonl'))
    .filter((f) => fs.existsSync(f));
}

function records(file) {
  return fs.readFileSync(file, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
}

function quantiles(values) {
  const v = [...values].sort((a, b) => a - b);
  const q = (p) => v[Math.min(v.length - 1, Math.floor(p * v.length))];
  return { count: v.length, p50: q(0.5), p90: q(0.9), p99: q(0.99) };
}

function main() {
  const files = process.argv.length > 2 ? process.argv.slice(2) : defaultLogs();
  if (!files.length) {
    console.error('no tower-runtime state.jsonl found under .tmp/minigame/');
    process.exit(1);
  }
  const game = new TowerGame();
  const sizes = new Set();
  const swing = [];
  const landRise = [];
  const drift = [];
  for (const file of files) {
    let prev = null;
    let beforeLand = null;
    for (const r of records(file)) {
      const s = r.state;
      if (!s) continue;
      sizes.add(`${s.w}x${s.h} rope ${s.rope} evn ${s.height}`);
      // Swing: the snapshot is read some time after the last frame, so
      // search the last frame interval for the frame that drew bx.
      if (s.status === 'SWING' && s.normal && s.bx != null && s.angle != null) {
        let best = Infinity;
        for (let k = 0; k <= 1; k += 0.02) {
          best = Math.min(best, Math.abs(game.swingX(s.now - k * (s.frameMs || 33), s.angle) - s.bx));
        }
        if (best < 50) swing.push(best); // larger = stale/skip snapshot
      }
      if (r.kind === 'land' && beforeLand != null) landRise.push(Math.abs(s.ly - beforeLand - s.h));
      if (r.kind === 'tap' || r.kind === 'ready') beforeLand = s.ly;
      // Tower drift between two snapshots of the same floor (frame phase unknown).
      if (prev && prev.n === s.n && s.n >= 5 && s.now > prev.now && s.now - prev.now < 1500) {
        const off = s.n * s.sum / 5;
        const observed = s.lx - prev.lx;
        if (Math.abs(observed) > 1) {
          let best = Infinity;
          for (let ph = 0; ph < 1; ph += 0.05) {
            let d = 0;
            for (let t = prev.now + ph * s.frameMs; t <= s.now; t += s.frameMs) d += 0.004 * Math.cos(t / 200) * off;
            best = Math.min(best, Math.abs(d - observed));
          }
          drift.push(best / Math.abs(observed));
        }
      }
      prev = s;
    }
  }
  console.log(JSON.stringify({
    files: files.length,
    sizes: [...sizes],
    defaults: `${DEFAULTS.blockWidth}x${DEFAULTS.blockHeight} rope ${DEFAULTS.ropeHeight} evn ${DEFAULTS.evnHeight}`,
    swingErrorPx: quantiles(swing),
    landRiseErrorPx: quantiles(landRise),
    driftRelError: quantiles(drift),
  }, null, 2));
}

main();
