"use strict";
// support-dict.json Summoner side: skins, gear skills, mounts and mount privilege types.
const { SKIN_COLOR, RARITY, keyed, rows, jsonField, isEventReward, eventUnlock } = require("./common");

function summonerSkinCatalog({ M, vn, SkillBase, starSkillsOf }, derma) {
  return keyed(derma.dermas.filter((d) => d.dermatype === 2).sort((a, b) => a.code - b.code).map((d) => [d.name, {
    code: d.code, name: d.name, name_vn: vn("DermaLO", d.code), color: SKIN_COLOR[d.color] || d.color,
    maxStar: derma.maxStar.get(d.code) || 1, model: d.deco,
    ...(d.skills?.length ? { skill: SkillBase.get(d.skills.get(0))?.name, skill_vn: vn("SkillBaseLO", d.skills.get(0)) } : {}),
    ...(derma.starSkills.has(d.code) ? { starSkills: starSkillsOf(derma.starSkills.get(d.code)) } : {}),
    ...(!d.skills?.length && isEventReward(d) && d.hideStar ? {
      ...eventUnlock(d, d.costs),
      passiveAttr: jsonField(M("DermaStarLO").get(d.code * 100 + 1)?.attr),
    } : {}),
    ...(d.exclusion ? { excludes: d.exclusion } : {}),
  }]));
}

// Summoner gear (EquipmentLO, 6 slots): the only battle skills are EquipmentEntryLO rows with a
// skillCode (one "unique" entry per piece type). EquipmentLO code = 60 P SS QQ (P = piece type,
// SS = tier/stage); a piece rolls entries from its _entryPool. In StartGameP these skills sit on
// builds[type 2].skills. Stats are left out (server merges them). See docs/planning/hero_gear.md.
function summonerGearCatalog({ M, vn, SkillBase, skillRef }) {
  const entrySkill = new Map(rows(M("EquipmentEntryLO")).filter((e) => e.skillCode).map((e) => [e.entryPool, e.skillCode]));
  const gearSkillPieces = new Map();
  for (const eq of rows(M("EquipmentLO"))) {
    const code = entrySkill.get(eq.entryPool);
    if (!code) continue;
    const list = gearSkillPieces.get(code) || [];
    list.push(eq);
    gearSkillPieces.set(code, list);
  }
  return keyed([...gearSkillPieces].sort(([a], [b]) => a - b).map(([code, pieces]) => {
    const pieceTypes = new Set(pieces.map((p) => Math.floor(p.code / 1e5) % 10));
    if (pieceTypes.size !== 1) throw new Error(`gear skill ${code}: on several piece types`);
    const first = pieces.reduce((a, b) => (b.stage < a.stage || (b.stage === a.stage && b.quality < a.quality) ? b : a));
    const stages = pieces.map((p) => p.stage);
    return [SkillBase.get(code)?.name, { ...skillRef(code), piece: [...pieceTypes][0],
      example: { code: first.code, name: first.name, name_vn: vn("EquipmentLO", first.code) },
      minStage: Math.min(...stages), maxStage: Math.max(...stages),
      qualities: [...new Set(pieces.map((p) => p.quality))].sort((a, b) => a - b) }];
  }));
}

const mountPrivilegeTypes = { 1: "MoveSpeed", 2: "PassWall", 3: "GVGEnergy", 4: "GVGShow" };

function mountCatalog({ M, vn, skillRef }) {
  const mountRanks = rows(M("MountStarLO"));
  return keyed(rows(M("MountLO")).map((mount) => [mount.name, {
    code: mount.id, name: mount.name, name_vn: vn("MountLO", mount.id),
    color: RARITY[mount.color] ?? mount.color,
    ...(mount.displayA ? { frontModel: mount.displayA } : {}),
    backModel: mount.displayB, hiddenUntilOwned: !!mount.bHideCond,
    ranks: mountRanks.filter((rank) => rank.mecType === mount.id).sort((a, b) => a.star - b.star).map((rank) => ({
      code: rank.code, star: rank.star, attr: Object.fromEntries(jsonField(rank.attr)),
      privileges: jsonField(rank.privilege),
      ...(rank.showSkill ? { showSkill: skillRef(rank.showSkill) } : {}),
    })),
  }]));
}

module.exports = { summonerSkinCatalog, summonerGearCatalog, mountCatalog, mountPrivilegeTypes };
