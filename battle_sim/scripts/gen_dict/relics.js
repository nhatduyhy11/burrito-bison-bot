"use strict";
// relic-dict.json: Thánh Khí (圣器, RelicLO type 2) by line and purification step, with their skills.
// Quality 6-8 relics come in 7 lines (code 82QQLL01, LL = line): red (Q=06) -> gold (07) ->
// colorful (08), each step a purification (thanh tẩy, RelicQualityUpLO, star kept). Per line: one
// star-tier skill (same codes at every purification) and, from gold on, one fixed skill. Quality
// 1-5 relics (no skill) are left out. Stats are left out: they reach battle already merged into
// hero.attr by the server, the client computes none; see docs/planning/hero_gear.md.
const { RARITY, keyed, rows, jsonField } = require("./common");

function relicCatalog({ M, V, vn, skillRef }) {
  const RELIC_COLOR = { ...RARITY, 8: "colorful" };
  const relicStars = rows(M("RelicStarLO"));
  const relicFields = (r) => ({ code: r.code, quality: r.quality, color: RELIC_COLOR[r.quality] ?? r.quality,
    name: r.name, name_vn: vn("RelicLO", r.code) });
  const thanhKhi = rows(M("RelicLO")).filter((r) => r.type === 2).sort((a, b) => a.code - b.code);
  const lines = keyed(thanhKhi.filter((r) => r.quality === 6).map((red) => {
    const line = Math.floor(red.code / 100) % 100;
    const tiers = [6, 7, 8].map((q) => M("RelicLO").get(82000001 + q * 10000 + line * 100)).filter(Boolean);
    const starRows = (r) => relicStars.filter((s) => s.code === r.code).sort((a, b) => a.star - b.star);
    const tierSkill = (s) => jsonField(s.skill).find((c) => Math.floor(c / 1e7) === 5206);
    const starSkills = [];
    for (const s of starRows(red)) {
      const last = starSkills.at(-1);
      if (last?.code === tierSkill(s)) last.stars.push(s.star); else starSkills.push({ stars: [s.star], ...skillRef(tierSkill(s)) });
    }
    return [red.name, { line, name: red.name, name_vn: vn("RelicLO", red.code), starSkills, purifications: tiers.map((r, times) => {
      const stars = starRows(r);
      if (stars.some((s, i) => tierSkill(s) !== tierSkill(starRows(red)[i]))) throw new Error(`relic ${r.code}: star skills differ from red`);
      const fixed = jsonField(stars[0].skill).find((c) => Math.floor(c / 1e7) !== 5206);
      return { times, ...relicFields(r), ...(fixed ? { fixedSkill: skillRef(fixed) } : {}), maxStar: stars.at(-1)?.star };
    }) }];
  }));
  const purifyItem = Number(jsonField(rows(M("RelicQualityUpLO"))[0].cost)[0][1]);
  const relicConst = (name) => M("ConstLO").get(name)?.constValue;
  return {
    purification: {
      maxTimes: 2, steps: [{ from: "red", to: "gold" }, { from: "gold", to: "colorful", needsGoldRelics: Number(relicConst("relicAgainImproveColorRequite")) }],
      item: { code: purifyItem, name: M("ItemLO").get(purifyItem)?.name, name_vn: vn("ItemLO", purifyItem), desc_vn: V("ItemLO").get(purifyItem)?.desc },
    },
    lines,
  };
}

module.exports = { relicCatalog };
