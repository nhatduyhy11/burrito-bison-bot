import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { test } from 'node:test';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { get } = require('../lib/http');
const { resolveRegion, requestRegion } = require('../lib/serve_region');
const { readCatalog } = require('../lib/catalogs');

test('YGG routes keep their own cache, captures and complete content catalogs', () => {
  const vn = resolveRegion(8090), ygg = resolveRegion(8092);
  assert.equal(ygg.name, 'ygg');
  assert.equal(requestRegion(vn, 'region=ygg'), ygg);
  assert.equal(requestRegion(ygg, 'region=vn'), ygg);
  assert.notEqual(ygg.cache, vn.cache);
  assert.equal(readCatalog('map', 'ygg').campaign.maxStage, 440);
  assert.equal(Object.keys(readCatalog('campaign', 'ygg').stages).length, 440);
  const blood = readCatalog('blood', 'ygg');
  assert.equal(Object.keys(blood.levels).length, 90);
  assert.equal(blood.levels[1090].boss.time, 190);
  assert.deepEqual(blood.levels[1090].miniBosses.map((b) => b.time), [40, 90, 140]);
  for (const [key, hero] of Object.entries(readCatalog('hero').heroes)) {
    assert.equal(readCatalog('hero', 'ygg').heroes[key]?.code, hero.code, `Migrated hero key ${key}`);
  }
  assert.equal(Object.keys(readCatalog('hero', 'ygg').heroes).length, 37);
  assert(readCatalog('naval-boss', 'ygg').bosses);
  assert.equal(Object.keys(readCatalog('beautybag', 'ygg').types).length, 10);
  for (const [key, bag] of Object.entries(readCatalog('beautybag').types)) {
    assert.equal(readCatalog('beautybag', 'ygg').types[key]?.type, bag.type);
  }
});

test('asset loader supports HTTP hosts and relative redirects used by YGG', async (t) => {
  const server = createServer((req, res) => {
    if (req.url === '/redirect') res.writeHead(302, { Location: '/asset' }).end();
    else res.writeHead(200).end(Buffer.from([0, 1, 254, 255]));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise((resolve) => server.close(resolve)));
  assert.deepEqual(await get(`http://127.0.0.1:${server.address().port}/redirect`), Buffer.from([0, 1, 254, 255]));
});
