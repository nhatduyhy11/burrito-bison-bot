"use strict";
// Shared helpers for the gen_dict catalogs: row access, keying by English name, colour maps,
// and the skill refs that feed the hover popovers.

const SKIN_COLOR = { 4: "default", 6: "red", 7: "gold", 8: "colorful" };
// Rarity = card border in game (HeroLO / OrganLO / SummonCreatureLO .color). Spells have no rarity tiers.
const RARITY = { 3: "blue", 4: "purple", 5: "orange", 6: "red", 7: "gold" };

const slug = (s) => String(s).toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
function keyed(entries) { // [[name, value]] -> {slug: value}, codes appended on collisions
  const out = {};
  for (const [name, value] of entries) {
    // No English name in lang_en (e.g. unreleased skins keep the Chinese name): key by code.
    let key = slug(name) || `id_${value.skinId ?? value.code ?? value.type ?? value.id}`;
    if (Object.hasOwn(out, key)) key += "_" + (value.code ?? value.skinId ?? value.type ?? value.id);
    out[key] = value;
  }
  return out;
}
const rows = (lo) => { const list = []; lo.store.foreach((_k, v) => list.push(v)); return list; };
const jsonField = (value) => value ? JSON.parse(value) : [];
function maxBy(lo, field) { // mecType -> max of field
  const max = new Map();
  for (const r of rows(lo)) max.set(r.mecType, Math.max(max.get(r.mecType) || 0, r[field]));
  return max;
}
// simpleDesc cleanup: <br> becomes the " · " segment separator the popovers split on and rich-text
// tags go. The lang packs sometimes keep a stray hex tail right after an opening color tag
// (e.g. "<color=#FF6347>ff>Trống</c>" — ship data, not our parse), so drop that with the tag too.
const strip = (s) => String(s || "").replace(/<br\s*\/?>/gi, " · ").replace(/(<color[^>]*>)[0-9a-fA-F]{2,8}>/gi, "$1")
  .replace(/<[^>]+>/g, "").replace(/\s+/g, " ").replace(/\s*·\s*/g, " · ").trim();
const isEventReward = (row) => ["活动获得", "Obtained from events."].includes(row.sourceName);
const eventUnlock = (row, costs) => ({ source: row.sourceName, unlockCosts: jsonField(costs) });

// Context every catalog gets: M / V = en / vi table getters, plus the skill helpers.
// Hover-popover skill data: desc prefers lang_vi (the pack the game itself loads), the en desc is
// the fallback. `starSkillsOf` folds per-star rows into relic-style runs: consecutive stars with
// an identical payload become one {stars, ...payload} entry.
function makeContext(M, V) {
  const vn = (table, key) => V(table).get(key)?.name;
  const SkillBase = M("SkillBaseLO");
  const skillRef = (code) => ({ code, name: SkillBase.get(code)?.name, name_vn: vn("SkillBaseLO", code),
    desc_vn: V("SkillBaseLO").get(code)?.desc?.trim() || SkillBase.get(code)?.desc?.trim() });
  const starSkillsOf = (list) => { // [[star, payload]] -> [{stars, ...payload}]
    const out = [];
    for (const [star, payload] of [...list].sort((a, b) => a[0] - b[0])) {
      const last = out.at(-1);
      if (last) { const { stars, ...rest } = last;
        if (JSON.stringify(rest) === JSON.stringify(payload)) { last.stars.push(star); continue; } }
      out.push({ stars: [star], ...payload });
    }
    return out;
  };
  return { M, V, vn, SkillBase, skillRef, starSkillsOf };
}

module.exports = { SKIN_COLOR, RARITY, slug, keyed, rows, jsonField, maxBy, strip, isEventReward, eventUnlock, makeContext };
