"use strict";
// Config table loaders, one per language: *LO names are translated while rows parse, so the
// language pack is loaded before any table is read, and each loader keeps its own tables.
const fs = require("fs");
const { Sim } = require("../../lib/sim");
const versions = require("../../lib/versions");

async function loadTables(assets, configVersion, languageVersion = configVersion) {
  if (languageVersion !== configVersion) {
    // YGG2 embeds Chinese labels and has no LangParser. Borrow only matching row names
    // from VN language packs; all descriptions, stats and mechanics stay from YGG2.
    const vnAssets = await versions.resolveAssets({ configVersion: languageVersion,
      battleVersion: "2.3.1-2_E64067_P63528_C66664", mapVersion: "trunk_61543" });
    const labels = await loadTables(vnAssets, languageVersion);
    const req = new Sim(assets).req;
    const translate = (lookup) => (name) => {
      const table = req(name)[name];
      const wrap = (row, id) => row && new Proxy(row, { get(target, key) {
        return key === "name" ? lookup(name).get(id)?.name || target[key] : target[key];
      } });
      return new Proxy(table, { get(target, key) {
        if (key === "get") return (id) => wrap(target.get(id), id);
        if (key === "store") return { foreach: (fn) => target.store.foreach((id, row) => fn(id, wrap(row, id))) };
        return target[key];
      } });
    };
    return { M: translate(labels.M), V: translate(labels.V) };
  }
  async function tablesIn(lang) {
    const langFile = await versions.ensureLanguage(languageVersion, lang);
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
