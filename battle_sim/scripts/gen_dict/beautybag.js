"use strict";
// beautybag-dict.json: Dị Vật (遗物 = BeautyBag), only the star skills the setup toggles. One entry
// per type (1-10): the red 4-piece suit and its gold item (subType 70T), which only enhances that
// suit. Pieces, names of items and attrs are left out (server-merged into hero.attr). In battle they
// are two separate index-0 skills the server picks: suit = 6000TT00N00 by suit star
// (BeautyBagSuitLO _isSkill levels 1/5/10 -> N1-3), gold = BeautyBagLO._suitSkill (6000TT10N00,
// stars 1-10). The gold skill only counts while that suit is on, at N <= the suit's N (client rule).
// See battle_sim/docs/planning/hero_gear.md, Dị Vật.
const { keyed, rows, jsonField } = require("./common");

function beautyBagCatalog({ M, vn, SkillBase, skillRef, starSkillsOf }) {
  const expect = (ok, what) => { if (!ok) throw new Error(`beautybag rule broken: ${what}`); };
  const suits = rows(M("BeautyBagSuitLO"));
  const items = rows(M("BeautyBagLO"));
  const skill = (code) => { expect(SkillBase.get(code), `skill ${code} missing from SkillBaseLO`); return skillRef(code); };
  return keyed(rows(M("BeautyBagTypeLO")).sort((a, b) => a.type - b.type).map((t) => {
    const TT = String(t.type).padStart(2, "0");
    const suitRows = suits.filter((s) => s.suitType === t.suitType).sort((a, b) => a.level - b.level);
    const tierStarts = suitRows.filter((s) => s.isSkill).map((s) => s.level);
    expect(JSON.stringify(tierStarts) === "[1,5,10]", `suit ${t.suitType} tier levels ${tierStarts}`);
    const enhance = new Set(suitRows.map((s) => s.enhanceSubType));
    expect(enhance.size === 1, `suit ${t.suitType} enhanceSubType`);
    const goldSub = [...enhance][0];
    const tierOf = (star) => tierStarts.filter((l) => star >= l).length;
    const suitTiers = starSkillsOf(suitRows.map((s) => [s.level, skill(Number(`6000${TT}00${tierOf(s.level)}00`))]));
    const goldRows = items.filter((b) => b.subType === goldSub && b.level > 0).sort((a, b) => a.level - b.level);
    expect(goldRows.length && goldRows.every((b) => b.color === 7 && b.type === t.type), `gold ${goldSub} rows`);
    const goldTiers = starSkillsOf(goldRows.map((b) => {
      expect(b.suitSkill === Number(`6000${TT}10${tierOf(b.level)}00`), `gold ${b.code} suitSkill ${b.suitSkill}`);
      expect(jsonField(b.suitUnlock)[0] === t.suitType, `gold ${b.code} suitUnlock`);
      return [b.level, skill(b.suitSkill)];
    }));
    return [t.name, { type: t.type, name: t.name, name_vn: vn("BeautyBagTypeLO", t.type),
      suit: { maxStar: suitRows.at(-1).level, starSkills: suitTiers },
      gold: { maxStar: goldRows.at(-1).level, starSkills: goldTiers } }];
  }));
}

module.exports = { beautyBagCatalog };
