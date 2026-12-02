"use strict";
// support-dict.json buildings: skins per building type.
const { SKIN_COLOR, keyed, rows, jsonField, isEventReward, eventUnlock } = require("./common");

const BUILDINGS = { door: 1, bed: 2, generator: 3, cat: 4 }; // EBuildType: Door, Bed, WoodenFish, GoldenToad
const BUILD_SLOT = { 0: "none", 1: "red", 2: "gold", 3: "special" };

function buildingCatalog({ M, vn, skillRef, starSkillsOf }) {
  // Building skins: BuildSkinLO rows are per star (code = skinId * 100 + star).
  const buildSkins = new Map();
  for (const r of rows(M("BuildSkinLO"))) {
    const prev = buildSkins.get(r.skinId);
    if (!prev || r.star > prev.maxStar) buildSkins.set(r.skinId, { row: prev?.row?.star === 1 ? prev.row : r, maxStar: r.star });
    if (r.star === 1) buildSkins.get(r.skinId).row = r;
  }
  // Per-star building-skin skill (BuildSkinLO._skill).
  const buildStarSkills = new Map();
  for (const r of rows(M("BuildSkinLO"))) {
    if (!r.skill) continue;
    const list = buildStarSkills.get(r.skinId) || [];
    list.push([r.star, skillRef(jsonField(r.skill)[0])]);
    buildStarSkills.set(r.skinId, list);
  }
  const buildings = {};
  for (const [id, buildType] of Object.entries(BUILDINGS)) {
    const own = [...buildSkins.values()].filter(({ row }) => row.buildType === buildType)
      .sort((a, b) => a.row.skinId - b.row.skinId);
    const skinKey = new Map(Object.entries(keyed(own.map(({ row }) => [row.name, row]))).map(([k, r]) => [r.skinId, k]));
    const skins = {};
    for (const { row, maxStar } of own) {
      const requires = JSON.parse(row.requirement || "[]").map(([skinId]) => skinKey.get(skinId));
      skins[skinKey.get(row.skinId)] = {
        skinId: row.skinId, name: row.name, name_vn: vn("BuildSkinLO", row.code), color: SKIN_COLOR[row.color] || row.color,
        slot: BUILD_SLOT[row.skillType] ?? row.skillType, maxStar,
        ...(buildStarSkills.has(row.skinId) ? { starSkills: starSkillsOf(buildStarSkills.get(row.skinId)) } : {}),
        ...(row.isInit ? { default: true } : {}), ...(requires.length ? { requires } : {}),
        ...(row.skillType === 3 && isEventReward(row) && row.hideStar ? {
          ...eventUnlock(row, row.cost1), skillCodes: jsonField(row.skill),
        } : {}),
      };
    }
    buildings[id] = { buildType, skins };
  }
  return buildings;
}

module.exports = { buildingCatalog };
