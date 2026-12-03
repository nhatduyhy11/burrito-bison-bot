#!/usr/bin/env node
"use strict";
// Trim the import packs of a recorded TowerGame dist down to the assets the page loaded.
//
//   node tower_game/serve.js --record     play: start, a few floors, game over, close
//   node tower_game/freeze.js             copy dist to .tmp/tower_game/frozen, trimmed
//   node tower_game/serve.js --dist .tmp/tower_game/frozen    serve it offline
//
// Each pack the page requested is rebuilt from the original (mirror/cache) with only the
// entries listed in dist/loaded.json, and the bundle config's pack list is cut to match.
// Packs the page never requested are left alone (they are not in dist either).
// Fonts over 1MB (the game's CJK label fonts) are cut to the characters the page can
// show: every string in lang.json plus printable ASCII (fonttools via uvx).
// dist itself is not changed, so recording can go on there.
// Options: --dist <dir>, --out <dir>.
const fs = require("fs");
const path = require("path");
const { spawnSync } = require("child_process");
const assets = require("./lib/assets");

const ROOT = path.join(__dirname, "..");

function parseArgs(argv) {
  const args = { dist: path.join(ROOT, ".tmp", "tower_game", "dist"), out: path.join(ROOT, ".tmp", "tower_game", "frozen") };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--dist") args.dist = path.resolve(argv[++i]);
    else if (argv[i] === "--out") args.out = path.resolve(argv[++i]);
    else throw new Error(`unknown option ${argv[i]}`);
  }
  return args;
}

function listFiles(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const f = path.join(dir, e.name);
    if (e.isDirectory()) listFiles(f, out);
    else out.push(f);
  }
  return out;
}

function subsetFonts(out) {
  const chars = new Set();
  const add = (v) => {
    if (typeof v === "string") for (const c of v) chars.add(c);
    else if (v && typeof v === "object") Object.values(v).forEach(add);
  };
  add(JSON.parse(fs.readFileSync(path.join(out, "lang.json"), "utf8")));
  for (let i = 32; i < 127; i += 1) chars.add(String.fromCharCode(i));
  const textFile = path.join(out, "font-chars.txt");
  fs.writeFileSync(textFile, [...chars].join(""));
  for (const font of listFiles(path.join(out, "assets")).filter((f) => /\.ttf$/i.test(f) && fs.statSync(f).size > 1048576)) {
    const before = fs.statSync(font).size;
    const tmp = `${font}.subset`;
    const r = spawnSync("uvx", ["--from", "fonttools", "pyftsubset", font, `--text-file=${textFile}`, `--output-file=${tmp}`, "--layout-features=*", "--notdef-outline"], { encoding: "utf8" });
    if (r.status !== 0 || !fs.existsSync(tmp)) {
      console.log(`[freeze] WARN font kept whole (${(r.stderr || r.error || "").toString().trim().split("\n").pop()}): ${path.basename(font)}`);
      continue;
    }
    fs.renameSync(tmp, font);
    console.log(`[freeze] font ${path.basename(font)}: ${(before / 1048576).toFixed(1)}MB -> ${(fs.statSync(font).size / 1024) | 0}KB`);
  }
  fs.rmSync(textFile);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const build = JSON.parse(fs.readFileSync(path.join(args.dist, "build.json"), "utf8"));
  const loadedFile = path.join(args.dist, "loaded.json");
  if (!fs.existsSync(loadedFile)) throw new Error("no dist/loaded.json; play the game under serve.js --record first");
  const loaded = new Set(JSON.parse(fs.readFileSync(loadedFile, "utf8")));
  const mirrorDir = path.join(ROOT, ".tmp", "battle_sim", "mirror", build.client);
  fs.rmSync(args.out, { recursive: true, force: true });
  fs.cpSync(args.dist, args.out, { recursive: true, filter: (f) => !/[\\/](record|loaded)\.json$/.test(f) });
  let before = 0;
  let after = 0;

  for (const [bundle, hash] of Object.entries(build.bundleVers)) {
    const cfgRel = `assets/${bundle}/config.${hash}.json`;
    const cfg = JSON.parse(await assets.fetchAsset(mirrorDir, cfgRel));
    const cfgFull = await assets.bundleConfig(mirrorDir, bundle, hash);
    const imp = (cfg.versions && cfg.versions.import) || [];
    const ver = {};
    for (let i = 0; i < imp.length; i += 2) if (typeof imp[i] === "string") ver[imp[i]] = imp[i + 1];

    for (const [pack, idx] of Object.entries(cfg.packs || {})) {
      const rel = `assets/${bundle}/import/${pack.slice(0, 2)}/${pack}.${ver[pack]}.json`;
      const dest = path.join(args.out, rel);
      if (!fs.existsSync(dest)) continue;
      const original = await assets.fetchAsset(mirrorDir, rel);
      const data = JSON.parse(original);
      // Two pack layouts: serialized assets (data[5] = one entry per asset) and texture
      // packs ({type: "cc.Texture2D", data: "a|b|..."}).
      const textures = !Array.isArray(data) && data.type === "cc.Texture2D" && typeof data.data === "string";
      const entries = textures ? data.data.split("|") : Array.isArray(data) && data[5];
      if (!Array.isArray(entries) || entries.length !== idx.length) throw new Error(`unexpected pack layout in ${rel}`);
      const keep = idx.map((n, i) => i).filter((i) => loaded.has(cfgFull.fullUuids[idx[i]]));
      if (!keep.length) {
        console.log(`[freeze] ${rel}: no loaded entry, kept whole`);
        continue;
      }
      const kept = keep.map((i) => entries[i]);
      if (textures) data.data = kept.join("|");
      else data[5] = kept;
      cfg.packs[pack] = keep.map((i) => idx[i]);
      const body = JSON.stringify(data);
      fs.writeFileSync(dest, body);
      before += original.length;
      after += body.length;
      console.log(`[freeze] ${rel}: ${keep.length}/${idx.length} entries, ${(original.length / 1024) | 0}KB -> ${(body.length / 1024) | 0}KB`);
    }
    if (fs.existsSync(path.join(args.out, cfgRel))) fs.writeFileSync(path.join(args.out, cfgRel), JSON.stringify(cfg));
  }
  subsetFonts(args.out);
  console.log(`[freeze] ${path.relative(ROOT, args.out)}: packs ${(before / 1048576).toFixed(1)}MB -> ${(after / 1048576).toFixed(1)}MB`);
}

main().catch((e) => { console.error(e); process.exit(1); });
