import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { nativeCandidates } = require('../scripts/mirror/fetch');

test('mirror uses a packed asset native extension before fallback probes', (t) => {
  const root = mkdtempSync(join(tmpdir(), 'mirror-native-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  mkdirSync(join(root, 'import'));
  const job = { candidates: ['native/uuid.hash.png', 'native/uuid.hash.bin', 'native/uuid.hash.atlas'],
    hint: { path: 'import/pack.json', index: 0 } };
  writeFileSync(join(root, 'import/pack.json'), JSON.stringify([0, [], [], [], [], [[[[27, 'spine', '.atlas']]], [[[27, 'shader', '.effect']]]]]));
  assert.deepEqual(nativeCandidates(job, root), ['native/uuid.hash.atlas', 'native/uuid.hash.png', 'native/uuid.hash.bin']);
  assert.equal(nativeCandidates({ ...job, hint: { path: 'import/pack.json', index: 1 } }, root)[0], 'native/uuid.hash.effect');
  // A missing/incomplete pack must keep every fallback available.
  assert.deepEqual(nativeCandidates({ ...job, hint: { path: 'missing.json', index: 0 } }, root), job.candidates);
});

test('mirror resumes disk cache, fetches compressed variants and repairs stale index entries', async (t) => {
  const { readFileSync, existsSync, unlinkSync } = await import('node:fs');
  const root = mkdtempSync(join(tmpdir(), 'mirror-resume-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const planner = require('../scripts/mirror/plan');
  const http = require('../lib/http');
  const savedPlan = { ...planner }, savedGet = http.get;
  const fetchPath = require.resolve('../scripts/mirror/fetch');
  t.after(() => { Object.assign(planner, savedPlan); http.get = savedGet; delete require.cache[fetchPath]; });
  const png = 'assets/battle/native/aa/image.hash.png', astc = 'assets/battle/native/aa/image.hash.astc';
  const optional = 'assets/battle/native/aa/image.hash.pvr';
  mkdirSync(join(root, 'assets/battle/native/aa'), { recursive: true });
  writeFileSync(join(root, png), 'existing png'); // previously downloaded by serve.js, no files.json
  Object.assign(planner, { GAME: 'https://mirror.test/', BUNDLES: ['battle'], mirrorRoot: () => root,
    plan: async () => ({ d: { clientVer: '1', bundleVers: {}, settingsFile: 'settings.js' }, jobs: [
      { native: true, candidates: [png], variants: [astc, optional] },
    ] }) });
  const requests = [];
  http.get = async (url) => {
    requests.push(url);
    if (url.endsWith('.pvr')) throw new Error(`HTTP 404 ${url}`);
    return Buffer.from('compressed texture');
  };
  delete require.cache[fetchPath];
  const { fetchAll } = require('../scripts/mirror/fetch');
  await fetchAll();
  assert.deepEqual(requests, ['https://mirror.test/' + astc, 'https://mirror.test/' + optional]);
  assert(existsSync(join(root, astc)));
  assert.deepEqual(JSON.parse(readFileSync(join(root, 'missing.json'))), []);
  requests.length = 0;
  await fetchAll();
  assert.deepEqual(requests, []); // skips cached disk files and known unavailable formats
  unlinkSync(join(root, png));
  await fetchAll();
  assert.deepEqual(requests, ['https://mirror.test/' + png]); // files.json alone cannot prove a file exists
});

test('mirror handles standalone imports and named font natives', (t) => {
  const root = mkdtempSync(join(tmpdir(), 'mirror-own-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const job = { candidates: ['native/uuid.hash.png'], hint: { path: 'own.json', index: null } };
  writeFileSync(join(root, 'own.json'), JSON.stringify([1, 0, 0, [], [], [[0, 'atlas', '.tps'], -1]]));
  assert.equal(nativeCandidates(job, root)[0], 'native/uuid.hash.tps');
  writeFileSync(join(root, 'font.json'), JSON.stringify([1, 0, 0, [], [], [[0, 'STFONT_0', 'STFONT_0.ttf'], -1]]));
  assert.equal(nativeCandidates({ ...job, hint: { path: 'font.json', index: null } }, root)[0], 'native/uuid.hash/STFONT_0.ttf');
  assert.deepEqual(nativeCandidates({ candidates: ['native/uuid.hash/STFONT_0.ttf'], hint: { path: 'font.json', index: null } }, root), ['native/uuid.hash/STFONT_0.ttf']);
});

test('mirror includes animated avatar frames loaded by the battle UI', async (t) => {
  const http = require('../lib/http');
  const previous = http.getJson;
  t.after(() => { http.getJson = previous; });
  http.getJson = async () => ({
    'shuzhi/AvatarFrame/frame.astc': 'shuzhi/AvatarFrame/frame_hash.astc',
    'shuzhi/AvatarFrame/frame.skel': 'shuzhi/AvatarFrame/frame_hash.skel',
    'ext_ui/activity/banner.png': 'ext_ui/activity/banner_hash.png',
  });
  const { extResJobs } = require('../scripts/mirror/plan');
  const jobs = await extResJobs('test');
  assert(jobs.some((job) => job.path === 'ext-res/shuzhi/AvatarFrame/frame_hash.astc'));
  assert(jobs.some((job) => job.path === 'ext-res/shuzhi/AvatarFrame/frame_hash.skel'));
  assert(!jobs.some((job) => job.path.includes('ext_ui/activity')));
});
