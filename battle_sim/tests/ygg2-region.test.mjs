import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { test } from 'node:test';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { get } = require('../lib/http');
const { resolveRegion, requestRegion } = require('../lib/serve_region');
const { readCatalog } = require('../lib/catalogs');

test('YGG2 routes keep their own cache, captures and complete content catalogs', () => {
  const vn = resolveRegion(8090), ygg2 = resolveRegion(8092);
  assert.equal(ygg2.name, 'ygg2');
  assert.equal(requestRegion(vn, 'region=ygg2'), ygg2);
  assert.equal(requestRegion(ygg2, 'region=vn'), ygg2);
  assert.notEqual(ygg2.cache, vn.cache);
  assert.equal(readCatalog('map', 'ygg2').campaign.maxStage, 440);
  assert.equal(Object.keys(readCatalog('campaign', 'ygg2').stages).length, 440);
  const blood = readCatalog('blood', 'ygg2');
  assert.equal(Object.keys(blood.levels).length, 90);
  assert.equal(blood.levels[1090].boss.time, 190);
  assert.deepEqual(blood.levels[1090].miniBosses.map((b) => b.time), [40, 90, 140]);
  for (const [key, hero] of Object.entries(readCatalog('hero').heroes)) {
    assert.equal(readCatalog('hero', 'ygg2').heroes[key]?.code, hero.code, `Migrated hero key ${key}`);
  }
  assert.equal(Object.keys(readCatalog('hero', 'ygg2').heroes).length, 37);
  assert(readCatalog('naval-boss', 'ygg2').bosses);
  assert.equal(Object.keys(readCatalog('beautybag', 'ygg2').types).length, 10);
  for (const [key, bag] of Object.entries(readCatalog('beautybag').types)) {
    assert.equal(readCatalog('beautybag', 'ygg2').types[key]?.type, bag.type);
  }
});

test('asset loader supports HTTP hosts and relative redirects used by YGG2', async (t) => {
  const server = createServer((req, res) => {
    if (req.url === '/redirect') res.writeHead(302, { Location: '/asset' }).end();
    else res.writeHead(200).end(Buffer.from([0, 1, 254, 255]));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise((resolve) => server.close(resolve)));
  assert.deepEqual(await get(`http://127.0.0.1:${server.address().port}/redirect`), Buffer.from([0, 1, 254, 255]));
});

test('YGG2 Vietnamese catalogs cover new content and preserve every visible numeric token', () => {
  const { _note, ...translations } = require('../scripts/ygg2-vi.json');
  const chinese = /[\u4e00-\u9fff]/u;
  const numbers = (text) => text.replace(/<[^>]*>/g, '').match(/\d+(?:\.\d+)?/g) || [];
  for (const [source, vietnamese] of Object.entries(translations)) {
    assert.equal(chinese.test(vietnamese), false, source);
    assert.deepEqual(numbers(vietnamese), numbers(source), source);
  }
  for (const name of ['hero', 'support', 'map', 'boss', 'naval-boss', 'creeps', 'campaign', 'blood', 'antique', 'relic', 'artifact', 'beautybag']) {
    assert.equal(chinese.test(JSON.stringify(readCatalog(name, 'ygg2'))), false, `${name} still contains Chinese`);
  }
  const houyi = readCatalog('hero', 'ygg2').heroes.id_50000038;
  assert.equal(houyi.name_vn, 'Hậu Nghệ');
  assert.equal(houyi.skins.id_5003804.name_vn, 'Thiên Diễn Thần Cung');
  assert.match(houyi.skins.id_5003804.starSkills[4].desc_vn, /2400%/);
  const guanyin = readCatalog('hero', 'ygg2').heroes.archangel.skins.id_5002604;
  assert.match(guanyin.starSkills[4].desc_vn, /Pháp Khí/);
});
