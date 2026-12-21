"use strict";
// Verify every selectable YGG2 campaign/Blood Night level against its own config.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { Sim } = require("../lib/sim");
const versions = require("../lib/versions");
const { TARGET } = require("./copy_pmain_to_ygg2");
const { rows } = require("./gen_dict/common");
const { bloodNightCatalogs } = require("./gen_dict/blood");
const { campaignCatalogs, campaignStageRange } = require("./gen_dict/maps");
const { loadAll, loadCapture, listItems } = require("../lib/capture");
const { readCatalog } = require("../lib/catalogs");

async function main() {
  const sim = new Sim(await versions.ygg2.resolveAssets(TARGET));
  const M = (name) => sim.req(name)[name];
  const ctx = { M, V: M };
  const blood = bloodNightCatalogs(ctx), campaign = campaignCatalogs(ctx);
  const selectedBlood = readCatalog("blood", "ygg2"), selectedCampaign = readCatalog("campaign", "ygg2");
  const monsterCodes = (catalog, level) => ({
    ...level, boss: { ...level.boss, monster: catalog.monsters[level.boss.monster].code },
    miniBosses: level.miniBosses.map((b) => ({ ...b, monster: catalog.monsters[b.monster].code })),
    creeps: level.creeps.map((key) => catalog.monsters[key].code),
  });
  for (const [id, level] of Object.entries(blood.levels)) {
    assert.deepEqual(monsterCodes(selectedBlood, selectedBlood.levels[id]), monsterCodes(blood, level));
    assert(M("BattleGroundLO").get(level.battleGroundCode), `Missing YGG2 map ${id}`);
  }
  assert.deepEqual(Object.keys(selectedBlood.levels), Object.keys(blood.levels));
  assert.deepEqual(selectedCampaign.stages, campaign.stages);
  const vnFile = path.join(__dirname, "../../.tmp/ygg2-content-check/vntables.json");
  const vnTables = fs.existsSync(vnFile) ? JSON.parse(fs.readFileSync(vnFile, "utf8")) : {};
  // Comparison is optional: the simulator itself does not depend on the research dump.
  const compare = {};
  for (const name of ["AdventuretdLevelLO", "AdventuretdRoundLO", "TeamExpandLO", "TeamExpandRoundLO"]) {
    const target = rows(M(name));
    const source = vnTables[name];
    const oldRows = Array.isArray(source) ? source : Object.values(source || {});
    const old = new Map(oldRows.map((r) => [r._id ?? r.id, r]));
    const canonical = (value) => {
      if (typeof value === "string" && /^[\[{]/.test(value)) {
        try { return JSON.stringify(JSON.parse(value)); } catch { /* plain config string */ }
      }
      return JSON.stringify(value);
    };
    const keys = new Set(); let changed = 0, shared = 0;
    for (const row of target) {
      const prev = old.get(row.id);
      if (!prev) continue;
      shared++;
      const diffs = Object.keys(row).filter((key) => !/name|desc|reward|showSize|img_|atkSource|atkPos|nextCode|nextId/i.test(key) && canonical(row[key]) !== canonical(prev[key]));
      if (diffs.length) changed++;
      diffs.forEach((key) => keys.add(key));
    }
    compare[name] = { ygg2Rows: target.length, vnRows: old.size, shared, changed, changedFields: [...keys].sort() };
  }
  const copies = JSON.parse(fs.readFileSync(path.join(versions.ygg2.CACHE, "copies.json")));
  const checks = [];
  for (const copy of copies) {
    const battle = loadCapture(copy.file)[0];
    const levels = battle.start.battleType === 47 ? [1001, 1071, 1090] : [1, 316, 440];
    for (const level of levels) {
      const start = { ...structuredClone(battle.start), level };
      const engine = new Sim(await versions.ygg2.resolveAssets(start));
      const map = engine.setup(start);
      assert(fs.existsSync(path.join(engine.mapsDir, map.tiledBg + ".json")));
      await engine.start();
      const donor = loadAll().find((b) => b.start.battleType === start.battleType && listItems(b.quit.operations).length);
      assert(donor, "Need recorded init/room operations");
      const originalPid = donor.start.playerInfos[0].playerId;
      // Later VN lottery results depend on the old engine and RNG. Only reuse room
      // initialization; these copies are for new play, not cross-version replay.
      const ops = listItems(donor.quit.operations).filter((op) => [1, 2, 3].includes(op.operationType)).map((op) => ({ ...op,
        playerId: op.playerId === originalPid ? start.playerInfos[0].playerId : op.playerId }));
      const run = engine.run(ops, { maxTick: 2100 }); // includes boss spawn at 190s in Blood Night
      const failed = run.applied.filter((op) => !op.r?.success);
      assert.equal(failed.length, 0, JSON.stringify(failed));
      assert.equal(engine.gameLog.filter(([kind]) => kind === "error").length, 0);
      checks.push({ label: copy.label, level, map: map.tiledBg, ticks: engine.tick, appliedOps: run.applied.length, roster: listItems(battle.roster.heros).length });
    }
  }
  const report = { versions: TARGET, campaign: campaignStageRange(ctx), bloodLevels: Object.keys(blood.levels).length,
    bloodLast: monsterCodes(blood, blood.levels[1090]), comparison: compare, checks };
  const file = path.join(versions.ygg2.CACHE, "content-check.json");
  fs.writeFileSync(file, JSON.stringify(report, null, 2) + "\n");
  console.log(JSON.stringify(report, null, 2));
}
if (require.main === module) main().catch((e) => { console.error(e.stack); process.exitCode = 1; });
