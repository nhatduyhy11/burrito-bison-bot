"use strict";
// Generate the playtest catalogs from the game's own config tables. Each catalog lives in its own
// module under gen_dict/; this script only loads the tables, runs them and writes web/dict/:
// - map-dict.json: what can be played: campaign stage range, capital (U Đô) battleType + boss ids (maps.js);
// - boss-dict.json: capital bosses with their preset variants (the 3 companion creeps, by id) (maps.js);
// - creeps-dict.json: the companion creeps the boss presets reference, deduped, + campaign creeps (maps.js);
// - campaign-dict.json: per campaign stage the boss and minion types (maps.js);
// - blood-dict.json: Blood Night (battleType 47) levels with their boss, mini bosses and creeps in one dict (blood.js);
// - antique-dict.json: antiques with setup labels and battle rank codes (antiques.js);
// - relic-dict.json: Thánh Khí (relics) by line and purification step, with their skills (relics.js);
// - beautybag-dict.json: Dị Vật (BeautyBag): per type the suit and gold star skills (beautybag.js);
// - artifact-dict.json: Thần Khí per hero (names, slot) + shared team buffs; rules in web/rules/artifacts.js (artifacts.js);
// - hero-dict.json: the hero side: heroes with their skins and Dị Năng (avatar) nodes (heroes.js);
// - support-dict.json: the non-hero side: Summoner skins, traps, pets, spells (daoists), Summoner
//   gear skills, building skins, mounts and mount privilege types (summoner.js, units.js, buildings.js).
// Entries are keyed by a slug of the English name. `name` / `name_vn` come from the game's language packs (lang_en /
// lang_vi.<ver>.bin, public CDN next to config.bin; downloaded once into
// .tmp/battle_sim/config/<configVersion>/). Skill refs that feed the hover popovers also carry
// `desc_vn` (lang_vi desc, en desc as fallback).
//
//   node battle_sim/scripts/gen_profile_dict.js [configVersion] [battleVersion]
const versions = require("../lib/versions");
const { makeContext } = require("./gen_dict/common");
const { loadTables } = require("./gen_dict/tables");
const { dermaTables } = require("./gen_dict/dermas");
const { heroCatalog } = require("./gen_dict/heroes");
const { trapCatalog, petCatalog, spellCatalog } = require("./gen_dict/units");
const { summonerSkinCatalog, summonerGearCatalog, mountCatalog, mountPrivilegeTypes } = require("./gen_dict/summoner");
const { buildingCatalog } = require("./gen_dict/buildings");
const { campaignStageRange, capitalCatalogs, campaignCatalogs } = require("./gen_dict/maps");
const { bloodNightCatalogs } = require("./gen_dict/blood");
const { antiqueCatalog } = require("./gen_dict/antiques");
const { relicCatalog } = require("./gen_dict/relics");
const { beautyBagCatalog } = require("./gen_dict/beautybag");
const { artifactCatalog } = require("./gen_dict/artifacts");
const { navalCatalogs } = require("./gen_naval_dict");
const { makeWriter } = require("./gen_dict/output");

const args = process.argv.slice(2).filter((arg) => arg !== "--ygg2");
const isYgg2 = process.argv.includes("--ygg2");
const CONFIG_VERSION = args[0] || "sea_65553";
const BATTLE_VERSION = args[1] || "2.3.1-2_E64067_P63528_C64067";
const ASSETS = { battleVersion: BATTLE_VERSION, configVersion: CONFIG_VERSION, mapVersion: args[2] || "trunk_61543" };

async function main() {
  const assets = await (isYgg2 ? versions.ygg2 : versions).resolveAssets(ASSETS);
  const { M, V } = await loadTables(assets, CONFIG_VERSION, isYgg2 ? "sea_67321" : CONFIG_VERSION);
  const ctx = makeContext(M, V);

  const derma = dermaTables(ctx);
  const heroes = heroCatalog(ctx, derma);
  const support = {
    summonerSkins: summonerSkinCatalog(ctx, derma), summonerGear: summonerGearCatalog(ctx),
    traps: trapCatalog(ctx), pets: petCatalog(ctx), spells: spellCatalog(ctx),
    buildings: buildingCatalog(ctx), mounts: mountCatalog(ctx), mountPrivilegeTypes,
  };
  const capital = capitalCatalogs(ctx);
  const campaign = campaignCatalogs(ctx);
  const blood = bloodNightCatalogs(ctx);
  const maps = { campaign: campaignStageRange(ctx),
    capital: { battleType: capital.battleType, bosses: Object.keys(capital.bosses) } };
  const antiques = antiqueCatalog(ctx);
  const relics = relicCatalog(ctx);
  const beautyBags = beautyBagCatalog(ctx);
  const artifacts = await artifactCatalog(ctx);

  const write = makeWriter(`Config ${CONFIG_VERSION}; ${isYgg2 ? "YGG2 mechanics, Vietnamese display: ygg2-vi.json" : "names: lang_en, vi: lang_vi"}`,
    isYgg2 ? require("path").join(__dirname, "../web/dict/ygg2") : undefined,
    isYgg2 ? require("./ygg2-vi.json") : null);
  if (isYgg2) write("naval-boss-dict.json", navalCatalogs(M, V));
  const out = {
    hero: write("hero-dict.json", { heroes }),
    support: write("support-dict.json", support),
    map: write("map-dict.json", maps),
    boss: write("boss-dict.json", { bosses: capital.bosses }),
    campaign: write("campaign-dict.json", { stages: campaign.stages }),
    creeps: write("creeps-dict.json", { creeps: capital.creeps, campaign: campaign.creeps }),
    blood: write("blood-dict.json", blood),
    antique: write("antique-dict.json", { antiques }),
    relic: write("relic-dict.json", relics),
    beautybag: write("beautybag-dict.json", { types: beautyBags }),
    artifact: write("artifact-dict.json", { heroes: artifacts.heroes, buffs: artifacts.buffs, skills: artifacts.skills }),
  };

  const count = (o) => Object.keys(o).length;
  console.log(`wrote ${out.artifact}: ${count(artifacts.heroes)} heroes (${artifacts.variantsChecked} variants checked), ` +
    `${count(artifacts.buffs)} team buffs, ${artifacts.rareCount} rainbow entries checked`);
  console.log(`wrote ${out.relic}: ${count(relics.lines)} relic lines`);
  console.log(`wrote ${out.beautybag}: ${count(beautyBags)} Dị Vật types (suit + gold)`);
  console.log(`wrote ${out.map}: campaign stages ${maps.campaign.minStage}-${maps.campaign.maxStage}, ` +
    `${maps.capital.bosses.length} capital boss ids`);
  console.log(`wrote ${out.boss}: ${count(capital.bosses)} capital bosses, ` +
    `${Object.values(capital.bosses).reduce((n, b) => n + b.presets.length, 0)} presets`);
  console.log(`wrote ${out.creeps}: ${count(capital.creeps)} creeps, ${count(campaign.creeps)} campaign creeps`);
  console.log(`wrote ${out.campaign}: ${count(campaign.stages)} campaign stages`);
  const kinds = Object.values(blood.monsters).reduce((n, m) => ({ ...n, [m.kind]: (n[m.kind] || 0) + 1 }), {});
  console.log(`wrote ${out.blood}: ${count(blood.levels)} Blood Night levels, ` +
    Object.entries(kinds).map(([k, n]) => `${n} ${k}`).join(", "));
  console.log(`wrote ${out.antique}: ${count(antiques)} antiques`);
  console.log(`wrote ${out.hero}: ${count(heroes)} heroes`);
  console.log(`wrote ${out.support}: ${count(support.traps)} traps, ` +
    `${count(support.pets)} pets, ${count(support.spells)} spells, ${count(support.summonerSkins)} Summoner skins, ` +
    `${count(support.mounts)} mounts, ${count(support.summonerGear)} Summoner gear skills, ` +
    Object.entries(support.buildings).map(([k, b]) => `${k} ${count(b.skins)} skins`).join(", "));
}

main().catch((e) => { console.error(e); process.exit(1); });
