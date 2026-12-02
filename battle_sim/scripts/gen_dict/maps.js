"use strict";
// map-dict.json / boss-dict.json / campaign-dict.json / creeps-dict.json: campaign stages and the
// capital (U Đô) bosses with their companion creeps.
const { keyed, rows, strip } = require("./common");

// Campaign stages: AdventuretdLevelLO id = stage * 10, with a BattleGround (same check as profile.js).
function campaignStageRange({ M }) {
  const stages = rows(M("AdventuretdLevelLO")).map((r) => r.id / 10)
    .filter((stage) => Number.isInteger(stage) && M("BattleGroundLO").get(M("AdventuretdLevelLO").get(stage * 10).battleGroundCode))
    .sort((a, b) => a - b);
  return { minStage: stages[0], maxStage: stages[stages.length - 1], stages: stages.length };
}

// Capital (U Đô, GuildNavalWar, battleType 21). Battle level = day*10000 + pos*100 + index and the
// game reads GuildNavalWarLO.get(day*10000 + pos*100): index is ignored, and every row has the
// same creep stat levels, so a room's size never changes the battle. A row only picks the boss and
// its 3 creep types (showCreep = [boss, creepA, creepB, creepC]; the round list follows from it).
// Rows with the same showCreep play the same battle, so each is one preset (level = the first row
// it appears on, +1; the other rows differ only in day/room). See battle_sim/docs/planning/capital.md.
// Split into three catalogs: map-dict.json keeps the map and the boss ids, boss-dict.json the boss
// records with their presets (creeps referenced by id), creeps-dict.json the deduped creeps.
function capitalCatalogs({ M, V }) {
  const creep = (code) => {
    const row = M("CreepLO").get(code);
    return { code, name: row.name, name_vn: V("CreepLO").get(code)?.name };
  };
  const bosses = new Map();
  for (const row of rows(M("GuildNavalWarLO")).sort((a, b) => a.id - b.id)) {
    const [bossCode, ...creepCodes] = JSON.parse(row.showCreep);
    if (!bosses.has(bossCode)) bosses.set(bossCode, new Map());
    const presets = bosses.get(bossCode);
    if (!presets.has(row.showCreep)) presets.set(row.showCreep, { level: row.id + 1, creeps: creepCodes });
  }
  // Companion creeps, deduped across every boss preset (bosses themselves live in boss-dict.json).
  const creepCodes = [...new Set([...bosses.values()].flatMap((presets) => [...presets.values()].flatMap((p) => p.creeps)))].sort((a, b) => a - b);
  const creeps = keyed(creepCodes.map((code) => [creep(code).name, creep(code)]));
  const creepKey = new Map(Object.entries(creeps).map(([key, c]) => [c.code, key]));
  const list = [...bosses].sort(([a], [b]) => a - b).map(([code, presets]) => {
    const row = M("CreepLO").get(code);
    const vi = V("CreepLO").get(code);
    return [row.name, {
      ...creep(code), avatar: row.avatar, desc: strip(row.simpleDesc), desc_vn: strip(vi?.simpleDesc),
      presets: [...presets.values()].map((p) => ({ ...p, creeps: p.creeps.map((c) => creepKey.get(c)) })),
    }];
  });
  return { battleType: 21, bosses: keyed(list), creeps };
}

// Campaign (AdventuretdLevelLO, id = stage*10, battleGroundCode must exist — same check as the
// stage range above). Each stage's _round list references AdventuretdRoundLO rows: _roundType 3 is
// the stage boss (one elite creep spawning at the back row, pos 7 — stages 1-2 have none), 1/2/4
// are the trash waves, 8 the stage 1-2 tutorial rounds, and 9 the enemy fountain (Suối Dị Thú, a
// spawner building with a placeholder desc — left out entirely). The stage hover popover only
// needs boss + the distinct minion types, so stages keep boss + deduped minion codes (not the
// full round/wave dump), and creeps-dict.json's `campaign` section carries name + desc per creep
// code (same simpleDesc weakness/resistance/trait format as the capital bosses).
function campaignCatalogs({ M, V }) {
  const creep = (code) => {
    const row = M("CreepLO").get(code);
    if (!row) throw new Error(`campaign creep ${code} missing from CreepLO`);
    const vi = V("CreepLO").get(code);
    // star = CreepLO._type: same-name star variants differ (20s/30s waves), so the stage popover
    // can label the repeat instead of leaving it to read as a dup.
    return { code, name: row.name, name_vn: vi?.name, star: row._type, desc: strip(row.simpleDesc), desc_vn: strip(vi?.simpleDesc) };
  };
  const creeps = {};
  const stages = {};
  for (const row of rows(M("AdventuretdLevelLO")).sort((a, b) => a.id - b.id)) {
    const stage = row.id / 10;
    if (!Number.isInteger(stage) || !M("BattleGroundLO").get(row.battleGroundCode)) continue;
    const minions = new Set();
    let boss = null;
    for (const code of JSON.parse(row._round)) {
      const round = M("AdventuretdRoundLO").get(code);
      if (!round) continue;
      const codes = JSON.parse(round._creep);
      if (round._roundType === 3) boss = codes[0];
      else if (round._roundType !== 9) codes.forEach((c) => minions.add(c));
    }
    minions.delete(boss);
    if (boss) creeps[boss] = creep(boss);
    [...minions].sort((a, b) => a - b).forEach((code) => { creeps[code] = creep(code); });
    stages[stage] = { boss, minions: [...minions].sort((a, b) => a - b) };
  }
  return { stages, creeps };
}

module.exports = { campaignStageRange, capitalCatalogs, campaignCatalogs };
