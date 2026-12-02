"use strict";
// antique-dict.json: antiques with setup labels and battle rank codes.
const { RARITY, keyed, rows } = require("./common");

function antiqueCatalog({ M, V, vn, skillRef, starSkillsOf }) {
  // The engine looks up effects and level limits in AntiqueHaloLO by rank code.
  const haloRows = rows(M("AntiqueHaloLO"));
  // Per-star halo skill (AntiqueHaloLO._skillCode; 5 antiques have none). The desc is the one the
  // in-game antique detail view shows (AntiqueDetailView reads AntiqueHaloShowLO.text, rows only at
  // the tier stars 1/4/8/12/15), not the SkillBaseLO desc: those differ, e.g. Càn Long's skill desc
  // says "ST mà Anh Hùng…" while the game shows the hero-skin-star scaling. The live "(Hiện tại +X%)"
  // suffix needs the account's haloLevel and is left out.
  const haloShowText = (antiqueCode, star) => {
    const show = rows(V("AntiqueHaloShowLO")).filter((s) => s.antiqueCode === antiqueCode && s.star <= star && s.text)
      .sort((a, b) => b.star - a.star)[0];
    return show?.text?.trim();
  };
  const haloStarSkills = new Map();
  for (const r of haloRows) {
    if (!r.skillCode) continue;
    const list = haloStarSkills.get(r.antiqueCode) || [];
    const ref = skillRef(r.skillCode);
    list.push([r.star, { ...ref, desc_vn: haloShowText(r.antiqueCode, r.star) || ref.desc_vn }]);
    haloStarSkills.set(r.antiqueCode, list);
  }
  return keyed(rows(M("AntiqueLO")).map((row) => {
    const haloRanks = haloRows.filter((halo) => halo.antiqueCode === row.code)
      .sort((a, b) => a.star - b.star);
    const ranks = haloRanks.map(({ code, star }, index) => {
      if (star !== index + 1) throw new Error(`Antique ${row.code}: expected star ${index + 1}, got ${star}`);
      return code;
    });
    return [row.name, {
      code: row.code, name: row.name, name_vn: vn("AntiqueLO", row.code),
      color: RARITY[row.color] ?? row.color, maxStar: ranks.length, ranks,
      ...(haloStarSkills.has(row.code) ? { starSkills: starSkillsOf(haloStarSkills.get(row.code)) } : {}),
    }];
  }));
}

module.exports = { antiqueCatalog };
