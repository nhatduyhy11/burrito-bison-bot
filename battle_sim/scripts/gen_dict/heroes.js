"use strict";
// hero-dict.json: heroes with their skins and Dị Năng (avatar) nodes.
const { SKIN_COLOR, RARITY, keyed, rows, jsonField } = require("./common");

// Dị Năng (异能) skill nodes per hero subType: AvatarUpGradeLO rows with a skillcode, one per
// chapter 1-5, in chapter order (level N = the first N). Each swaps `replaces` for `skill` in
// hero.skills (adds it when replaces is null); the server builds hero.skills exactly by this rule.
// `skillUnlock` = [heroId, breakthrough]: the node only applies from that breakthrough on (the
// SkillReplaceLO level of the skill it replaces); the client never reads it, the server does.
// `skillInfo` / `replacesInfo` carry name + desc for the hover popover. Attribute nodes are left
// out (server-side attr, not modelled). See docs/planning/hero_gear.md.
// `showInfo` is the row the in-game Dị Năng screen actually displays (HeroModule
// .getOrginAwakeSkillCpde returns AvatarUpGradeLO.ShowSkillCode, never skillcode): a display-only
// SkillBaseLO row whose desc is the upgrade summary ("Công Thường【skill được nâng】hiệu ứng…"),
// not the battle skill's own desc. All 80 show rows are type PASSIVE — the game labels every
// node "Bị động", so no active/passive marker is stored (the granted battle skill may still be
// MANUAL 必杀; its type is not part of this dict).
function avatarNodesBySubType({ M, skillRef }) {
  const avatarRows = new Map();
  for (const row of rows(M("AvatarUpGradeLO"))) {
    if (!row.skillcode) continue;
    const point = M("AvatarLO").get(row.pointCode);
    const list = avatarRows.get(point.subType) || [];
    const minBreakThrough = jsonField(row.skillUnlock)[1];
    list.push({ chapter: point.chapter, node: { replaces: row.oldSkillCode || null, skill: row.skillcode,
      skillInfo: skillRef(row.skillcode),
      ...(row.ShowSkillCode ? { showInfo: skillRef(row.ShowSkillCode) } : {}),
      ...(row.oldSkillCode ? { replacesInfo: skillRef(row.oldSkillCode) } : {}),
      ...(minBreakThrough ? { minBreakThrough } : {}) } });
    avatarRows.set(point.subType, list);
  }
  return new Map([...avatarRows].map(([subType, list]) =>
    [subType, list.sort((a, b) => a.chapter - b.chapter).map(({ node }) => node)]));
}

function heroCatalog(ctx, derma) {
  const { M, vn, SkillBase, skillRef, starSkillsOf } = ctx;
  const heroSkins = derma.dermas.filter((d) => d.dermatype === 1);
  const avatarNodes = avatarNodesBySubType(ctx);

  // Heroes: base skills 10<NN><slot><lv=01>000 for slots 1-3.
  return keyed(rows(M("HeroLO")).filter((h) => h.isShow).sort((a, b) => a.code - b.code).map((h) => {
    const nn = String(h.code % 1000).padStart(2, "0");
    const baseSkills = [1, 2, 3].map((slot) => Number(`10${nn}0${slot}01000`)).filter((id) => SkillBase.get(id));
    // DermaLO.heroCode holds HeroLO.subType (DermaStarLO.heroCode holds the hero code).
    const own = heroSkins.filter((d) => d.heroCode === h.subType).sort((a, b) => a.index - b.index || a.code - b.code);
    const skinKey = new Map(Object.entries(keyed(own.map((d) => [d.name, d]))).map(([k, d]) => [d.code, k]));
    const skins = {};
    for (const d of own) {
      const requires = JSON.parse(d.requirement || "[]").map(([code]) => skinKey.get(code));
      skins[skinKey.get(d.code)] = {
        code: d.code, name: d.name, name_vn: vn("DermaLO", d.code), color: SKIN_COLOR[d.color] || d.color, maxStar: derma.maxStar.get(d.code) || 1,
        ...(derma.starSkills.has(d.code) ? { starSkills: starSkillsOf(derma.starSkills.get(d.code)) } : {}),
        ...(requires.length ? { requires } : {}),
      };
    }
    return [h.name, { code: h.code, name: h.name, name_vn: vn("HeroLO", h.code), color: RARITY[h.color] || h.color, baseSkills,
      // Popover data for the Thần Khí tier skills: each tier desc names the hero skill it upgrades.
      baseSkillRefs: baseSkills.map((id) => skillRef(id)),
      ...(own.length ? { skins } : {}), ...(avatarNodes.has(h.subType) ? { avatarNodes: avatarNodes.get(h.subType) } : {}) }];
  }));
}

module.exports = { heroCatalog };
