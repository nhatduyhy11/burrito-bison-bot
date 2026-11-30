import assert from 'node:assert/strict';
import { test } from 'node:test';
import catalogs from '../lib/catalogs.js';

test('regional antique catalogs have one entry per game code', () => {
  for (const region of ['vn', 'gat']) {
    const items = Object.values(catalogs.readCatalog('antique', region).antiques);
    assert.equal(new Set(items.map((item) => item.code)).size, items.length, region);
    const urn = items.filter((item) => item.code === 7049);
    assert.equal(urn.length, 1);
    assert.equal(urn[0].name_vn, 'Bình Yêu Linh Ác Mộng');
    assert.equal(urn[0].starSkills.length, 5);
  }
});
