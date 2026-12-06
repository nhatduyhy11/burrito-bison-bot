"use strict";
// Captured-battle routes: /__sim/battles.json (list) and /__sim/battle/<uuid>.json (one battle).
const path = require("path");
const capture = require("../lib/capture");

// Captured battles, read fresh on each request (captures are small).
function battleRoute(urlPath, reqRegion) {
  if (urlPath === "/__sim/battles.json") {
    return reqRegion.loadBattles().map((b) => {
      const extra = JSON.parse(b.quit.extra || "{}");
      return { uuid: b.start.uuid, level: b.start.level, battleType: b.start.battleType, result: extra.result,
        ops: capture.listItems(b.quit.operations).length, file: path.basename(b.file),
        ...(b.migration ? { label: b.migration.label, playOnly: true } : {}),
        ...(b.team ? { team: teamSummary(b) } : {}) };
    });
  }
  const m = /^\/__sim\/battle\/([0-9a-f]{24})\.json$/.exec(urlPath);
  if (!m) return undefined;
  const b = reqRegion.loadBattles().find((x) => x.start.uuid === m[1]);
  // roster = this account's hero roster (lib/capture.js): heroes outside the lineup for the profile engine and setup.
  return b ? { start: b.start, quit: b.quit, ...(b.team ? { team: b.team } : {}), ...(b.roster ? { roster: b.roster } : {}) } : null;
}

// Đêm Đỏ capture: per member, master (leaderId) first: name, account fightCap and the summed
// fightCap of the heroes it put in the battle lineup (matched by uuid in its roster).
function teamSummary({ start, team }) {
  const lineup = capture.listItems(capture.listItems(start.playerInfos)[0]?.heros);
  return [...team].sort((a, b) => (b.playerId === Number(start.leaderId)) - (a.playerId === Number(start.leaderId)))
    .map((m) => {
      const own = new Set(capture.listItems(m.heros).map((h) => h.uuid));
      const heroes = lineup.filter((h) => own.has(h.uuid));
      return { playerId: m.playerId, name: m.name, side: m.playerId === Number(start.leaderId) ? "master" : "guest",
        fightCap: m.fightCap, lineupFightCap: heroes.reduce((n, h) => n + (h.fightCap || 0), 0), lineup: heroes.map((h) => h.code) };
    });
}

module.exports = { battleRoute };
