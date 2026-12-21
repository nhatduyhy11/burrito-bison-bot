"use strict";
// Offline copies only: preserve account inputs, use YGG2's engine/config/maps.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { randomBytes } = require("node:crypto");
const { parseArgs } = require("node:util");
const { pathToFileURL } = require("node:url");
const { loadAll, loadCapture, listItems } = require("../lib/capture");
const { Sim } = require("../lib/sim");
const versions = require("../lib/versions");
const asList = (items) => ({ ...items, _length: items.length });
const TARGET = { battleVersion: "2.3.1-2_E150040_P150040_C150008", configVersion: "weixin_150360", mapVersion: "trunk_141409" };

function validateHeroes(sim, heroes) {
  for (const h of heroes) {
    assert(sim.req("HeroLO").HeroLO.get(h.code), `Missing YGG2 hero ${h.code}`);
    for (const s of listItems(h.skills)) assert(sim.req("SkillBaseLO").SkillBaseLO.get(s.code), `Missing YGG2 skill ${s.code}`);
  }
}

async function main() {
  const { values } = parseArgs({ options: { source: { type: "string" }, campaign: { type: "string" }, help: { type: "boolean", short: "h" } } });
  if (values.help) { console.log("node battle_sim/scripts/copy_pmain_to_ygg2.js [--source team.jsonl] [--campaign solo.jsonl]"); return; }
  const all = loadAll();
  const blood = (values.source ? loadCapture(values.source) : all).find((b) => b.start.battleType === 47 && b.team?.length === 2);
  const campaign = (values.campaign ? loadCapture(values.campaign) : all).find((b) => b.start.battleType === 3);
  assert(blood && campaign, "Need a complete VN campaign and a Blood Night capture with both rosters");
  const masterId = Number(blood.start.leaderId);
  const guest = blood.team.find((m) => m.playerId !== masterId);
  const { rosterHero } = await import(pathToFileURL(path.join(__dirname, "../web/battle/hero/roster.js")));
  const teamEvent = { kind: "sock", data: { msg: "refreshMemberInfosR(", obj: { members: asList(blood.team.map((m) => ({
    baseInfo: { playerId: m.playerId, name: m.name, fightCap: m.fightCap, derma: m.derma }, moduleDatas: { heros: m.heros },
  }))) } } };
  const outputs = [];
  const specs = [
    ["pmain-solo", campaign.start, masterId],
    ["guest-solo", campaign.start, guest.playerId],
    ["pmain-guest-blood", blood.start, masterId],
  ];
  for (const [label, template, pid] of specs) {
    const start = { ...structuredClone(template), ...TARGET, uuid: randomBytes(12).toString("hex") };
    const sim = new Sim(await versions.ygg2.resolveAssets(start));
    for (const member of blood.team) validateHeroes(sim, listItems(member.heros));
    if (label === "guest-solo") {
      const account = structuredClone(listItems(blood.start.playerInfos).find((p) => Number(p.playerId) === pid));
      assert(account, "Guest player data missing");
      const owned = listItems(guest.heros).map((h) => rosterHero(h, { listItems }));
      const ownedIds = new Set(owned.map((h) => h.uuid));
      const equipped = listItems(blood.start.playerInfos[0].heros).filter((h) => ownedIds.has(h.uuid));
      const picks = [...equipped, ...owned.filter((h) => !equipped.some((x) => x.code === h.code)).sort((a, b) => (b.fightCap || 0) - (a.fightCap || 0))].slice(0, 5);
      assert(picks.length === 5, "Need five guest heroes");
      account.heros = asList(picks);
      account.roomCode = start.playerInfos[0].roomCode;
      start.playerInfos[0] = account;
    }
    const omitted = [];
    for (const player of listItems(start.playerInfos)) {
      validateHeroes(sim, [...listItems(player.heros), player.support].filter((h) => h?.code));
      if (player.summonerInfos) player.summonerInfos = asList(listItems(player.summonerInfos).filter((skin) => {
        if (sim.req("DermaStarLO").DermaStarLO.get(skin.code * 100 + skin.level)) return true;
        // VN-exclusive Forgotten Adventurer has no YGG2 equivalent. Keep all captured
        // account/hero stats, omit this unavailable battle passive and report it.
        assert.equal(skin.code, 20200, `Unmapped Summoner skin ${skin.code}`);
        omitted.push({ player: player.playerId, field: "summonerInfos", code: skin.code, level: skin.level });
        return false;
      }));
      for (const skin of listItems(player.skinInfos)) assert(sim.req("BuildSkinLO").BuildSkinLO.get(skin.skinId * 100 + skin.skinLevel), `Missing building skin ${skin.skinId}`);
    }
    const map = sim.setup(start);
    await sim.start();
    sim.run([], { maxTick: 300 });
    assert.equal(sim.gameLog.filter(([level]) => level === "error").length, 0, "YGG2 smoke test logged errors");
    assert.deepEqual(versions.loadedVersions(sim), TARGET);
    const metadata = { label, source: path.basename(blood.file), sourceUuid: blood.start.uuid, campaignUuid: campaign.start.uuid,
      playOnly: true, account: pid, validatedTicks: sim.tick, omitted,
      limitations: ["Campaign robot teammates are retained from VN, not captured on YGG2", "Old roster may contain clipped artifact entries; rosterHero uses existing sim normalization"] };
    const events = [ { kind: "migration", data: metadata }, teamEvent,
      { kind: "room", data: { msg: "StartGameP", obj: start } },
      { kind: "sock", data: { msg: "QuitRoom(", obj: { battleType: start.battleType, operations: asList([]) } } },
    ];
    const file = path.join(versions.ygg2.CACHE, `events-${label}-${start.uuid}.jsonl`);
    fs.writeFileSync(file, events.map((e) => JSON.stringify(e)).join("\n") + "\n", { flag: "wx", mode: 0o600 });
    const round = loadCapture(file)[0];
    assert.equal(round.roster.playerId, pid);
    assert.equal(listItems(round.roster.heros).length, 36);
    const heroCatalog = require("../lib/catalogs").readCatalog("hero", "ygg2").heroes;
    const nameByCode = new Map(Object.entries(heroCatalog).map(([name, hero]) => [hero.code, name]));
    const names = (heroes) => heroes.map((h) => { assert(nameByCode.has(h.code)); return nameByCode.get(h.code); });
    const profile = { heroes: names(listItems(start.playerInfos[0].heros)) };
    if (start.battleType === 47) {
      const master = blood.team.find((m) => m.playerId === masterId);
      const owned = new Set(listItems(master.heros).map((h) => h.uuid));
      const heroes = listItems(start.playerInfos[0].heros);
      profile.heroes = names(heroes.filter((h) => owned.has(h.uuid)));
      profile.guestHeroes = names(heroes.filter((h) => !owned.has(h.uuid)));
      profile.map = { mode: "blood", level: start.level };
    } else profile.map = { mode: "campaign", stage: start.level };
    const profiles = path.join(versions.ygg2.CACHE, "profiles");
    fs.mkdirSync(profiles, { recursive: true });
    const profileFile = path.join(profiles, `${label}.json`);
    fs.writeFileSync(profileFile, JSON.stringify(profile, null, 2) + "\n", { mode: 0o600 });
    outputs.push({ label, omitted, profileFile, file, uuid: start.uuid, player: pid, map, roster: 36, smokeTicks: sim.tick });
  }
  fs.writeFileSync(path.join(versions.ygg2.CACHE, "copies.json"), JSON.stringify(outputs, null, 2) + "\n", { mode: 0o600 });
  console.log(JSON.stringify(outputs, null, 2));
}

if (require.main === module) main().catch((e) => { console.error(e.stack); process.exitCode = 1; });
module.exports = { validateHeroes, TARGET };
