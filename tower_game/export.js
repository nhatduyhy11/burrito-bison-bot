#!/usr/bin/env node
"use strict";
// Export the frozen TowerGame as a self-contained static site, outside this repo.
//
//   node tower_game/freeze.js
//   node tower_game/export.js --out D:/myData/tower-game-standalone
//
// Copies .tmp/tower_game/frozen, cuts each bundle config to the assets the page loaded
// (dist/loaded.json) plus the members of the packs it ships, turns off the record
// probe (build.json standalone: true) and writes a README. Re-running replaces the
// folder's site files; a .git folder or other files you add there are left alone.
// Options: --frozen <dir>, --dist <dir>, --out <dir> (required).
const fs = require("fs");
const path = require("path");
const { decodeUuid } = require("../battle_sim/lib/cocos_bundle");

const ROOT = path.join(__dirname, "..");
const SITE = ["index.html", "boot.js", "stubs.js", "view.js", "game.js", "build.json", "lang.json", "activity.json", "src", "assets"];

function parseArgs(argv) {
  const args = { frozen: path.join(ROOT, ".tmp", "tower_game", "frozen"), dist: path.join(ROOT, ".tmp", "tower_game", "dist"), out: null };
  for (let i = 0; i < argv.length; i += 1) {
    const k = argv[i];
    if (k === "--frozen") args.frozen = path.resolve(argv[++i]);
    else if (k === "--dist") args.dist = path.resolve(argv[++i]);
    else if (k === "--out") args.out = path.resolve(argv[++i]);
    else throw new Error(`unknown option ${k}`);
  }
  if (!args.out) throw new Error("--out <dir> is required");
  if (args.out.startsWith(ROOT + path.sep) || args.out === ROOT) throw new Error("--out must be outside this repo");
  return args;
}

// Keep config entries for loaded assets and for every member of a shipped pack, then
// renumber: uuids, paths, packs, versions, redirect and scenes all index into uuids.
function trimConfig(cfg, loaded, packExists) {
  const keep = new Set();
  cfg.uuids.forEach((u, i) => { if (loaded.has(decodeUuid(u))) keep.add(i); });
  const packs = Object.entries(cfg.packs || {}).filter(([id]) => packExists(id));
  for (const [, members] of packs) members.forEach((i) => keep.add(i));
  const order = [...keep].sort((a, b) => a - b);
  const map = new Map(order.map((old, i) => [old, i]));
  const packIds = new Set(packs.map(([id]) => id));
  const remapVersions = (list = []) => {
    const out = [];
    for (let i = 0; i < list.length; i += 2) {
      const key = list[i];
      if (typeof key === "number" ? map.has(key) : packIds.has(key)) out.push(typeof key === "number" ? map.get(key) : key, list[i + 1]);
    }
    return out;
  };
  const redirect = [];
  for (let i = 0; i < (cfg.redirect || []).length; i += 2) {
    if (map.has(cfg.redirect[i])) redirect.push(map.get(cfg.redirect[i]), cfg.redirect[i + 1]);
  }
  return Object.assign({}, cfg, {
    uuids: order.map((i) => cfg.uuids[i]),
    paths: Object.fromEntries(Object.entries(cfg.paths || {}).filter(([i]) => map.has(Number(i))).map(([i, v]) => [map.get(Number(i)), v])),
    packs: Object.fromEntries(packs.map(([id, members]) => [id, members.map((i) => map.get(i))])),
    scenes: Object.fromEntries(Object.entries(cfg.scenes || {}).filter(([, i]) => map.has(i)).map(([k, i]) => [k, map.get(i)])),
    redirect,
    versions: { import: remapVersions(cfg.versions && cfg.versions.import), native: remapVersions(cfg.versions && cfg.versions.native) },
  });
}

function readme(build) {
  return `# TowerGame standalone (Xây Nhà Mơ Ước)

The TowerGame minigame running on its own, fully offline: the game's Cocos 2.4 engine,
the TowerGame code, the original prefabs and assets, Vietnamese text. No login, no
server. Progress (games, total and best floors) stays in the browser's localStorage.

Private use only: the code and assets belong to the game's publisher.

## Run

Any static file server, from this folder:

\`\`\`
python -m http.server 8125
\`\`\`

then open http://127.0.0.1:8125/ (\`?fps=30\` for 30 fps). Opening index.html from disk
(file://) does not work: the page loads JSON with fetch.

## Deploy

Upload the folder as is to any static host (nginx, an internal web server, a private
Pages site). Everything is relative; no server code, no external requests.

## Version

Exported from game client ${build.client} (config ${build.config}), built ${build.builtAt}.
The export is frozen at that version. It is regenerated from the burrito-bison-bot repo
(tower_game/: build.js, serve.js --record, freeze.js, export.js), not from here.
`;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const build = JSON.parse(fs.readFileSync(path.join(args.frozen, "build.json"), "utf8"));
  const loadedFile = path.join(args.dist, "loaded.json");
  if (!fs.existsSync(loadedFile)) throw new Error(`no ${loadedFile}; record a game first`);
  const loaded = new Set(JSON.parse(fs.readFileSync(loadedFile, "utf8")));

  const site = build.engine.startsWith("src/") ? SITE : [...SITE, build.engine];
  fs.mkdirSync(args.out, { recursive: true });
  for (const name of fs.readdirSync(args.out)) {
    if (/^cocos2d-js-min\.[0-9a-f]+\.js$/.test(name)) fs.rmSync(path.join(args.out, name));
  }
  for (const name of [...site, "README.md"]) fs.rmSync(path.join(args.out, name), { recursive: true, force: true });
  for (const name of site) fs.cpSync(path.join(args.frozen, name), path.join(args.out, name), { recursive: true });
  fs.writeFileSync(path.join(args.out, "build.json"), JSON.stringify(Object.assign({}, build, { standalone: true }), null, 1));

  for (const [bundle, hash] of Object.entries(build.bundleVers)) {
    const file = path.join(args.out, "assets", bundle, `config.${hash}.json`);
    const cfg = JSON.parse(fs.readFileSync(file, "utf8"));
    const imp = (cfg.versions && cfg.versions.import) || [];
    const ver = {};
    for (let i = 0; i < imp.length; i += 2) if (typeof imp[i] === "string") ver[imp[i]] = imp[i + 1];
    const packExists = (id) => fs.existsSync(path.join(args.out, "assets", bundle, "import", id.slice(0, 2), `${id}.${ver[id]}.json`));
    const trimmed = trimConfig(cfg, loaded, packExists);
    const body = JSON.stringify(trimmed);
    console.log(`[export] ${bundle} config: ${cfg.uuids.length} -> ${trimmed.uuids.length} assets, ${(fs.statSync(file).size / 1024) | 0}KB -> ${(body.length / 1024) | 0}KB`);
    fs.writeFileSync(file, body);
  }
  fs.writeFileSync(path.join(args.out, "README.md"), readme(build));
  console.log(`[export] done: ${args.out}`);
}

main();
