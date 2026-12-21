"use strict";
// Mirror the live deploy's battle assets to disk, same URL layout as the game host.
//   node battle_sim/scripts/mirror.js plan      # list what would be fetched (counts per group)
//   node battle_sim/scripts/mirror.js fetch     # download into .tmp/battle_sim/mirror/<ClientVer>/
//   node battle_sim/scripts/mirror.js bundles   # every bundle of the deploy, marked mirrored or not
//   add --bundle a,b to plan/fetch to include bundles not listed in MODE_BUNDLES yet
//   add --ygg2 to mirror YGG2 into .tmp/battle_sim_ygg2/mirror/<ClientVer>/ (includes compressed textures)
//   add --gat to mirror the live GAT deploy into .tmp/battle_sim_gat/mirror/<ClientVer>/ (keeps tw assets)
// Public static files only (game host /, /assets, /ext-res), anonymous GETs, no login,
// nothing sent to game servers. Already-present files are skipped, so re-running resumes.
//
// Native file extensions are not in the bundle config; they are probed per asset type
// (engine rule: native/<xx>/<uuid>.<ver><ext>, fonts native/<xx>/<uuid>.<ver>/<name>.ttf).
// Natives that resolve to nothing go to missing.json; serve.js logs any 404 at runtime.
const fs = require("fs");
const path = require("path");
const { BUNDLES, liveDeploy, mirrorRoot, plan } = require("./mirror/plan");
const { fetchAll } = require("./mirror/fetch");

async function main() {
  const cmd = process.argv[2] || "plan";
  if (cmd === "plan") {
    const { d, jobs } = await plan();
    const groups = {};
    for (const j of jobs) {
      const g = (groups[j.group] = groups[j.group] || { files: 0, natives: 0 });
      j.native ? g.natives++ : g.files++;
    }
    console.log(`ClientVer ${d.clientVer}; ${jobs.length} entries -> ${path.relative(process.cwd(), mirrorRoot(d.clientVer))}`);
    for (const [g, c] of Object.entries(groups)) console.log(`  ${g.padEnd(24)} files ${String(c.files).padStart(5)}  natives ${String(c.natives).padStart(5)}`);
  } else if (cmd === "fetch") {
    await fetchAll();
  } else if (cmd === "bundles") {
    const d = await liveDeploy();
    const root = mirrorRoot(d.clientVer);
    console.log(`ClientVer ${d.clientVer}: * = in BUNDLES, + = config on disk`);
    for (const b of Object.keys(d.bundleVers).sort()) {
      const onDisk = fs.existsSync(path.join(root, "assets", b, `config.${d.bundleVers[b]}.json`));
      console.log(`  ${BUNDLES.includes(b) ? "*" : " "}${onDisk ? "+" : " "} ${b}`);
    }
  } else {
    throw new Error("usage: mirror.js plan|fetch|bundles [--bundle a,b] [--gat|--ygg2]");
  }
}

main().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
