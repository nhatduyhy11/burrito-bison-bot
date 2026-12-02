"use strict";
// Hero and Summoner skins share DermaLO and DermaStarLO.
const { rows, jsonField } = require("./common");

function dermaTables({ M, skillRef }) {
  const maxStar = new Map();
  for (const r of rows(M("DermaStarLO"))) maxStar.set(r.dermaCode, Math.max(maxStar.get(r.dermaCode) || 0, r.star));
  // Per-star skin skill (DermaStarLO._skill, one SkillBaseLO code per star): popover data for hero
  // and Summoner skins.
  const starSkills = new Map();
  for (const r of rows(M("DermaStarLO"))) {
    if (!r.skill) continue;
    const list = starSkills.get(r.dermaCode) || [];
    list.push([r.star, skillRef(jsonField(r.skill)[0])]);
    starSkills.set(r.dermaCode, list);
  }
  return { dermas: rows(M("DermaLO")), maxStar, starSkills };
}

module.exports = { dermaTables };
