"use strict";
// support-dict.json units: traps (OrganLO), pets (SummonCreatureLO) and spells (DaoistLO).
const { RARITY, keyed, rows, jsonField, maxBy } = require("./common");

function trapCatalog({ M, vn, skillRef, starSkillsOf }) {
  const organLevel = maxBy(M("OrganUpGradeLO"), "level"), organStar = maxBy(M("OrganStarLO"), "star");
  // Per-star trap skill (OrganStarLO._skillCode); repalceSkillCodes (sic) lists the variants this
  // star swaps out (Phantom Mirror stars 7-10 swap in a ...X100 variant).
  const organStarSkills = new Map();
  for (const r of rows(M("OrganStarLO"))) {
    if (!r.skillCode) continue;
    const replaces = jsonField(r.repalceSkillCodes);
    const list = organStarSkills.get(r.mecType) || [];
    list.push([r.star, { ...skillRef(r.skillCode), ...(replaces.length ? { replaces } : {}) }]);
    organStarSkills.set(r.mecType, list);
  }
  // A selectable trap needs its unlock items and the tags the battle UI renders.
  const availableTrap = (organ) =>
    jsonField(organ.cost).every(([type, item]) => type !== 3 || M("ItemLO").get(item)) &&
    jsonField(organ.tag).every((tag) => M("HeroTagLO").get(tag));
  return keyed(rows(M("OrganLO")).filter(availableTrap).sort((a, b) => a.code - b.code).map((o) => [o.name,
    { code: o.code, name: o.name, name_vn: vn("OrganLO", o.code), color: RARITY[o.color] || o.color,
      maxLevel: organLevel.get(o.mecType) || 1, maxStar: organStar.get(o.mecType) || 1,
      ...(organStarSkills.has(o.mecType) ? { starSkills: starSkillsOf(organStarSkills.get(o.mecType)) } : {}) }]));
}

function petCatalog({ M, vn, skillRef, starSkillsOf }) {
  const petLevel = maxBy(M("SummonCreatureUpGradeLO"), "level"), petStar = maxBy(M("SummonCreatureStarLO"), "star");
  // Pet battle skills: SummonCreatureLO._skill holds SummonCreatureSkillLO._type group codes (not
  // SkillBaseLO codes — why pets looked skill-less); each group is one battle skill whose levels
  // unlock by star (_starRequire), one SkillBaseLO code per level.
  const petSkillGroups = new Map();
  for (const r of rows(M("SummonCreatureSkillLO"))) {
    const list = petSkillGroups.get(r.type) || [];
    list.push([r.starRequire, skillRef(r.skillCode)]);
    petSkillGroups.set(r.type, list);
  }
  return keyed(rows(M("SummonCreatureLO")).sort((a, b) => a.code - b.code).map((p) => {
    const groups = jsonField(p.skill).filter((t) => petSkillGroups.has(t))
      .map((t) => ({ type: t, starSkills: starSkillsOf(petSkillGroups.get(t)) }));
    return [p.name, { code: p.code, name: p.name, name_vn: vn("SummonCreatureLO", p.code), color: RARITY[p.color] || p.color,
      maxLevel: petLevel.get(p.mecType) || 1, maxStar: petStar.get(p.mecType) || 1,
      ...(groups.length ? { skills: groups } : {}) }];
  }));
}

function spellCatalog({ M, vn, skillRef, starSkillsOf }) {
  const spellStar = maxBy(M("DaoistStarLO"), "star");
  // Per-star spell skill (DaoistStarLO._skillCode) with the cast params the popover shows.
  const spellStarSkills = new Map();
  for (const r of rows(M("DaoistStarLO"))) {
    if (!r.skillCode) continue;
    const list = spellStarSkills.get(r.mecType) || [];
    list.push([r.star, { ...skillRef(r.skillCode), cd: r.skillCd, range: r.ranges }]);
    spellStarSkills.set(r.mecType, list);
  }
  return keyed(rows(M("DaoistLO")).sort((a, b) => a.code - b.code).map((d) => [d.name,
    { code: d.code, name: d.name, name_vn: vn("DaoistLO", d.code), maxStar: spellStar.get(d.mecType) || 1,
      ...(spellStarSkills.has(d.mecType) ? { starSkills: starSkillsOf(spellStarSkills.get(d.mecType)) } : {}) }]));
}

module.exports = { trapCatalog, petCatalog, spellCatalog };
