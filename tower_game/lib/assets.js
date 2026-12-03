"use strict";
// Game asset files by their host path ("assets/<bundle>/..."), looked up in the
// battle_sim mirror first, then the tower_game cache, then the live host.
const fs = require("fs");
const path = require("path");
const { get } = require("../../battle_sim/lib/http");
const { GAME } = require("../../battle_sim/lib/deploy");
const { decodeUuid } = require("../../battle_sim/lib/cocos_bundle");

const CACHE = path.join(__dirname, "..", "..", ".tmp", "tower_game", "cache");

function safeRel(rel) {
  const clean = path.posix.normalize(rel.replace(/\\/g, "/")).replace(/^\/+/, "");
  if (clean.startsWith("..")) throw new Error(`bad asset path ${rel}`);
  return clean;
}

// Returns { body, from } or throws when the host does not have it.
async function fetchAssetFrom(mirrorDir, rel) {
  rel = safeRel(rel);
  const local = [mirrorDir && path.join(mirrorDir, rel), path.join(CACHE, rel)].filter(Boolean);
  for (const f of local) if (fs.existsSync(f)) return { body: fs.readFileSync(f), from: f === local[0] && mirrorDir ? "mirror" : "cache" };
  const body = await get(GAME + rel);
  const dest = path.join(CACHE, rel);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, body);
  return { body, from: "host" };
}

async function fetchAsset(mirrorDir, rel) {
  return (await fetchAssetFrom(mirrorDir, rel)).body;
}

async function bundleConfig(mirrorDir, bundle, hash) {
  const cfg = JSON.parse(await fetchAsset(mirrorDir, `assets/${bundle}/config.${hash}.json`));
  cfg.fullUuids = cfg.uuids.map(decodeUuid);
  return cfg;
}

function pathInfo(cfg, p) {
  for (const [i, entry] of Object.entries(cfg.paths)) if (entry[0] === p) return { index: Number(i), uuid: cfg.fullUuids[i] };
  return null;
}

// Import files holding the asset at config index idx: its own file or the packs listing it.
function importFiles(cfg, idx) {
  const imp = (cfg.versions && cfg.versions.import) || [];
  const packs = new Set(Object.entries(cfg.packs || {}).filter(([, v]) => v.includes(idx)).map(([k]) => k));
  const out = [];
  for (let i = 0; i < imp.length; i += 2) {
    const key = imp[i];
    const name = typeof key === "number" ? cfg.fullUuids[key] : key;
    if ((typeof key === "number" && key === idx) || packs.has(name)) out.push(`import/${name.slice(0, 2)}/${name}.${imp[i + 1]}.json`);
  }
  return out;
}

module.exports = { CACHE, fetchAsset, fetchAssetFrom, bundleConfig, pathInfo, importFiles, safeRel };
