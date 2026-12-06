"use strict";
// Dict writer: stamps `_generated` and applies vn-fixes.json. lang_vi sometimes keeps the Chinese
// source (client translation gaps): swap in vn-fixes.json by exact string, then list whatever
// Chinese is left so new gaps get a fix entry.
const fs = require("fs");
const path = require("path");

const DICT_DIR = path.join(__dirname, "..", "..", "web", "dict");
const CJK = /[一-鿿]/;

function makeWriter(stamp, outputDir = DICT_DIR, translations = null) {
  fs.mkdirSync(outputDir, { recursive: true });
  const { _note, ...vnFixes } = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "vn-fixes.json"), "utf8"));
  const fixVn = (o, file, at) => {
    if (typeof o === "string") {
      const base = vnFixes[o] ?? o;
      const fixed = translations?.[base] ?? translations?.[o] ?? base;
      if (translations && CJK.test(fixed)) throw new Error(`Missing Vietnamese translation in ${path.basename(file)} ${at}: ${fixed}`);
      if (CJK.test(fixed)) console.warn(`untranslated Chinese in ${path.basename(file)} ${at}: ${fixed}`);
      return fixed;
    }
    if (Array.isArray(o)) return o.map((v, i) => fixVn(v, file, `${at}[${i}]`));
    if (o && typeof o === "object") return Object.fromEntries(Object.entries(o).map(([k, v]) => [k, fixVn(v, file, `${at}.${k}`)]));
    return o;
  };
  // write("hero-dict.json", data) -> web/dict/hero-dict.json; returns the path relative to cwd.
  return (name, data) => {
    const file = path.join(outputDir, name);
    fs.writeFileSync(file, JSON.stringify(fixVn({ _generated: stamp, ...data }, file, ""), null, 2) + "\n");
    return path.relative(process.cwd(), file);
  };
}

module.exports = { makeWriter };
