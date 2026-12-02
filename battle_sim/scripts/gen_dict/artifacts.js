"use strict";
// artifact-dict.json: Thần Khí (神器) per hero (names, slot) + shared team buffs. Item code, stage
// skills, holes and entry codes follow web/rules/artifacts.js; every config row is checked against it, so
// the dict keeps one record per hero and one shared buff table. Stats (ArtifactLO.attr, entryType 1)
// are left out: the battle gets them in hero.attr.
const path = require("path");
const { pathToFileURL } = require("url");
const { rows, jsonField } = require("./common");

async function artifactCatalog({ M, vn, SkillBase, skillRef }) {
  const A = await import(pathToFileURL(path.join(__dirname, "..", "..", "web", "rules", "artifacts.js")).href);
  const expect = (ok, what) => { if (!ok) throw new Error(`artifact rule broken: ${what}`); };
  const artifactRows = rows(M("ArtifactLO")).sort((a, b) => a.code - b.code);
  const heroes = {};
  const skillCodes = new Set();
  const poolHero = new Map();
  for (const row of artifactRows) {
    const pool = row.entryPool / 100000;
    const hero = heroes[row.hero] ??= { pool, variants: 0 };
    poolHero.set(row.entryPool, row.hero);
    const name = row.quality === 7 ? "name7" : "name";
    const nameVn = vn("ArtifactLO", row.code);
    expect((hero[name] ??= row.name) === row.name && (hero[`${name}_vn`] ??= nameVn) === nameVn, `${row.code} name`);
    expect(hero.pool === pool && row.code === A.artifactCode(pool, row.quality, row.stage), `${row.code} code/pool`);
    expect(row.stage >= 1 && row.stage <= A.MAX_STAGE[row.quality], `${row.code} stage`);
    expect(JSON.stringify(jsonField(row.skillList)) === JSON.stringify(A.stageSkills(row.hero, row.stage)), `${row.code} skillList`);
    expect(row.holeNum === A.holeNum(row.quality, row.stage) && row.maxHoleNum === A.maxHoleNum(row.quality), `${row.code} holes`);
    hero.variants++;
  }
  for (const [code, hero] of Object.entries(heroes)) {
    const total = Object.values(A.MAX_STAGE).reduce((a, b) => a + b, 0);
    expect(hero.variants === total && hero.name !== hero.name7, `${code} variants/names`);
    delete hero.variants;
    A.stageSkills(Number(code), 5).forEach((skill) => skillCodes.add(skill));
  }
  // Team buffs (quality 3-7) are identical in every pool apart from the pool prefix of the code.
  const buffs = {};
  for (const row of rows(M("ArtifactEntryLO")).sort((a, b) => a.code - b.code)) {
    const heroCode = poolHero.get(row.entryPool);
    if (!heroCode || row.entryType !== 2 || !row.skillCode) continue;
    const { pool, family, quality } = A.parseEntryCode(row.code);
    expect(pool * 100000 === row.entryPool && quality === row.quality, `entry ${row.code} code`);
    skillCodes.add(row.skillCode);
    if (quality === 8) {
      expect(row.skillCode === A.rareSkill(heroCode, family) && !row.minValue && !row.maxValue, `entry ${row.code} rare`);
      continue;
    }
    const buff = buffs[family] ??= { skillCode: row.skillCode, percent: row.percent, ranges: {} };
    const range = [row.minValue, row.maxValue];
    expect(buff.skillCode === row.skillCode && buff.percent === row.percent, `entry ${row.code} family`);
    expect(JSON.stringify(buff.ranges[quality] ??= range) === JSON.stringify(range), `entry ${row.code} range`);
  }
  const rareCount = rows(M("ArtifactEntryLO")).filter((r) => poolHero.has(r.entryPool) && r.entryType === 2 && r.quality === 8).length;
  expect(rareCount === poolHero.size * Object.keys(A.RARE_SKILL).length, "rainbow entries per pool");
  const skills = Object.fromEntries([...skillCodes].sort((a, b) => a - b).map((code) => {
    if (!SkillBase.get(code)) throw new Error(`artifact skill ${code} missing from SkillBaseLO`);
    // type (MANUAL/PRIMARY/PASSIVE) is the game's skill tag, e.g. Bị Động / Chủ Động.
    return [code, { ...skillRef(code), type: SkillBase.get(code).type }];
  }));
  return { heroes, buffs, skills, variantsChecked: artifactRows.length, rareCount };
}

module.exports = { artifactCatalog };
