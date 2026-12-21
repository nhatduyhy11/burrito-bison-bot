"use strict";
// What to mirror: region (--gat/--ygg2), bundle lists (--bundle), ext-res filters, and the job list
// (boot files, bundle files + native candidates, ext-res) built from the live deploy.
const path = require("path");
const http = require("../../lib/http");
const cocos = require("../../lib/cocos_bundle");
const { liveDeploy: liveDeployOf } = require("../../lib/deploy");
const regions = require("../../lib/versions");

const GAT = process.argv.includes("--gat");
const YGG2 = process.argv.includes("--ygg2");
if (GAT && YGG2) throw new Error("Choose one region: --gat or --ygg2");
const versions = YGG2 ? regions.ygg2 : GAT ? regions.gat : regions.vn;
const GAME = versions.GAME;
const liveDeploy = () => liveDeployOf(GAME);

// Bundles every battle loads (boot, engine, battle UI; hangup/summonCreature/hero are lobby UI
// the battle view still pulls in).
const CORE_BUNDLES = ["internal", "main", "resources", "login", "battle", "battleConfig", "battleSkillRes", "towerDefense", "organ", "hangup", "summonCreature", "hero"];
// Per battle mode: its own view bundle plus bundles its prefabs/code load at runtime. A bundle's
// config `deps` only lists resources/login/internal, so cross-refs are found from serve.js 404s
// (`assets/<bundle>/config.*.json`): add them here. `mirror.js bundles` lists what the deploy has.
const MODE_BUNDLES = {
  21: ["guildPVP", "climbTower", "worldBoss"], // U Đô (GuildNavalWar)
  42: ["guildPvpPromotion", "guildPVP", "climbTower", "worldBoss"], // Tranh Bá event
  43: ["worldBossMatch"], // Ác Mộng / World Boss tháng
  47: ["teamExpeHigh", "teamExpe"], // Blood Night (TeamExpedition16); teamExpe = 404 seen in sandbox
};
// `--bundle a,b` adds bundles for a one-off fetch (e.g. trying a new mode before listing it above).
const extraArg = process.argv.indexOf("--bundle");
const EXTRA_BUNDLES = extraArg > 0 ? process.argv[extraArg + 1].split(",").filter(Boolean) : [];
const BUNDLES = [...new Set([...CORE_BUNDLES, ...Object.values(MODE_BUNDLES).flat(), ...EXTRA_BUNDLES])];
// ext-res: battle models + frames + data, plus the shuzhi/ image folders the battle UI loads
// (portraits, half-body portraits, item, skill, artifact, trap and building icons). Region variants other than base/_sea are skipped.
// Keep all shuzhi UI assets: battle also loads AvatarFrame and other shared folders.
const EXT_RES_KEEP = /^(model\/|model_frame\/|userProto\/|data\/|shuzhi\/)/;
// GAT runs the tw locale, so its tw variants are kept.
const SKIP_REGIONS = GAT ? "jp|kr|us" : "jp|kr|tw|us";
const EXT_RES_REGION = new RegExp(String.raw`^(model\/([^/]*_(${SKIP_REGIONS})|(${SKIP_REGIONS})_[^/]*)\/|shuzhi\/.*(^|[/_])(${SKIP_REGIONS})(_|\.))`);

const TEXTURE_EXTS = [".png", ".jpg", ".webp", ".jpeg"];
const COMPRESSED_TEXTURE_EXTS = [".astc", ".pvr", ".pkm", ".ktx"];
const NATIVE_EXTS_BY_TYPE = {
  "cc.Texture2D": TEXTURE_EXTS,
  "sp.SkeletonData": [".bin", ".skel", ".json"],
  "cc.AudioClip": [".mp3", ".ogg", ".wav", ".m4a"],
  "cc.JsonAsset": [".json"],
  "cc.TextAsset": [".txt", ".atlas", ".json"],
  "dragonBones.DragonBonesAsset": [".json", ".dbbin"],
  "cc.VideoClip": [".mp4"],
};
const FALLBACK_EXTS = [".png", ".jpg", ".bin", ".json", ".mp3", ".atlas", ".txt", ".webp", ".plist", ".fnt", ".skel"];

function mirrorRoot(clientVer) {
  return path.join(versions.CACHE, "mirror", clientVer);
}

// Static files for one bundle: config, script, imports (exact), natives (candidates).
async function bundleJobs(name, hash) {
  const cfg = await cocos.loadBundleConfig(name, hash, versions.ASSET_HOST);
  const base = `assets/${name}/`;
  const jobs = [
    { group: name, path: `${base}config.${hash}.json` },
    { group: name, path: `${base}index.${hash}.js` },
  ];
  const imports = cocos.importUrls(name, cfg);
  const importByName = new Map(imports.map((f) => [f.name, f]));
  const nativeHints = new Map();
  for (const [pack, indexes] of Object.entries(cfg.packs || {})) {
    const file = importByName.get(pack);
    if (file) indexes.forEach((idx, index) => nativeHints.set(idx, { path: file.url.slice(GAME.length), index }));
  }
  for (const f of imports) jobs.push({ group: name, path: f.url.slice(GAME.length) });

  const uuids = cfg.uuids.map(cocos.decodeUuid);
  uuids.forEach((uuid, idx) => {
    const file = importByName.get(uuid);
    if (!nativeHints.has(idx) && file) nativeHints.set(idx, { path: file.url.slice(GAME.length), index: null });
  });
  const info = {}; // uuid index -> [path, type]
  for (const [idx, v] of Object.entries(cfg.paths)) info[idx] = [v[0], cfg.types[v[1]]];
  const nat = (cfg.versions && cfg.versions.native) || [];
  for (let i = 0; i < nat.length; i += 2) {
    const key = nat[i];
    const uuid = typeof key === "number" ? uuids[key] : cocos.decodeUuid(key);
    const ver = nat[i + 1];
    const [assetPath, type] = info[key] || [];
    const dir = `${base}native/${uuid.slice(0, 2)}/`;
    const cands = [];
    const pathExt = assetPath ? path.extname(assetPath) : "";
    if (type === "cc.TTFFont" || pathExt === ".ttf") {
      cands.push(`${dir}${uuid}.${ver}/${path.basename(assetPath || "font", ".ttf")}.ttf`);
    } else {
      const exts = [...new Set([pathExt, ...(NATIVE_EXTS_BY_TYPE[type] || []), ...FALLBACK_EXTS].filter(Boolean))];
      for (const e of exts) cands.push(`${dir}${uuid}.${ver}${e}`);
    }
    jobs.push({ group: name, native: true, uuid, type: type || "?", asset: assetPath || null, candidates: cands,
      ...(nativeHints.has(key) ? { hint: nativeHints.get(key) } : {}),
      ...(YGG2 && type === "cc.Texture2D" ? { variants: COMPRESSED_TEXTURE_EXTS.map((ext) => `${dir}${uuid}.${ver}${ext}`) } : {}) });
  }
  return jobs;
}

async function extResJobs(clientVer) {
  const manifestPath = `ext-res/version_${clientVer}.json`;
  const manifest = await http.getJson(GAME + manifestPath);
  const jobs = [{ group: "ext-res", path: manifestPath }];
  for (const [logical, hashed] of Object.entries(manifest)) {
    if (!EXT_RES_KEEP.test(logical) || EXT_RES_REGION.test(logical)) continue;
    jobs.push({ group: "ext-res/" + logical.split("/")[0], path: "ext-res/" + hashed });
  }
  return jobs;
}

// index.html and its local scripts/images (third-party SDK hosts are skipped).
function bootJobs(d) {
  const jobs = [{ group: "boot", path: "index.html", body: d.html }];
  jobs.push({ group: "boot", path: d.manifestFile });
  for (const f of [...d.manifest.initial, ...d.manifest.game]) jobs.push({ group: "boot", path: f });
  for (const f of d.jsList) jobs.push({ group: "boot", path: "src/" + f });
  const refs = [...d.html.matchAll(/(?:src|href)="(?:\.\/|\/)?([^":?#]+\.(?:js|png|jpg|json|css))"/g)].map((m) => m[1]);
  for (const r of new Set(refs)) jobs.push({ group: "boot", path: r });
  return jobs;
}

async function plan() {
  const d = await liveDeploy();
  const jobs = [...bootJobs(d)];
  for (const b of BUNDLES) {
    if (!d.bundleVers[b]) throw new Error(`bundle ${b} not in bundleVers`);
    jobs.push(...(await bundleJobs(b, d.bundleVers[b])));
  }
  jobs.push(...(await extResJobs(d.clientVer)));
  return { d, jobs };
}

module.exports = { versions, GAME, BUNDLES, liveDeploy, mirrorRoot, plan, extResJobs };
