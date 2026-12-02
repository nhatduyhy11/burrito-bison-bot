"use strict";
// Config table loaders, one per language: *LO names are translated while rows parse, so the
// language pack is loaded before any table is read, and each loader keeps its own tables.
const fs = require("fs");
const { Sim } = require("../../lib/sim");
const versions = require("../../lib/versions");

async function loadTables(assets, configVersion) {
  async function tablesIn(lang) {
    const langFile = await versions.ensureLanguage(configVersion, lang);
    const req = new Sim(assets).req;
    const reader = new (req("BinaryReader").BinaryReader)();
    reader.init(req("QuickLZ").QuickLZ.decompress(new Uint8Array(fs.readFileSync(langFile))));
    if (!new (req("LangParser").LangParser)().writeBinaryDataImmediately(reader)) throw new Error(`${lang} pack failed`);
    return (n) => req(n)[n];
  }
  const M = await tablesIn("en");
  const V = await tablesIn("vi");
  return { M, V };
}

module.exports = { loadTables };
