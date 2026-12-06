"use strict";
// `mirror.js fetch`: download every planned file into the mirror, resumable (files.json index),
// natives probed per candidate extension; writes missing.json and deploy.json.
const fs = require("fs");
const path = require("path");
const http = require("../../lib/http");
const { GAME, BUNDLES, mirrorRoot, plan } = require("./plan");

const CONCURRENCY = Number(process.env.BATTLE_SIM_MIRROR_CONCURRENCY || 8);
if (!Number.isInteger(CONCURRENCY) || CONCURRENCY < 1 || CONCURRENCY > 32) throw new Error("Mirror concurrency must be 1-32");

async function pool(items, n, fn) {
  let i = 0;
  await Promise.all(Array.from({ length: n }, async () => {
    while (i < items.length) { const it = items[i++]; await fn(it); }
  }));
}

function isNotFound(e) { return /HTTP (403|404)/.test(e.message); }

// Packed cc.Asset entries name their actual native extension (often .atlas).
// Use downloaded import metadata before probing fallback extensions.
const nativeExtensions = new Map();
function nativeCandidates(job, root) {
  if (!job.hint) return job.candidates;
  try {
    const file = path.join(root, job.hint.path);
    if (!nativeExtensions.has(file)) {
      const data = JSON.parse(fs.readFileSync(file, "utf8"));
      nativeExtensions.set(file, { own: data[5]?.[0]?.[2], packed: (data[5] || []).map((entry) => entry?.[0]?.[0]?.[2]) });
    }
    const info = nativeExtensions.get(file);
    const ext = job.hint.index == null ? info.own : info.packed[job.hint.index];
    if (typeof ext !== "string") return job.candidates;
    if (/\.ttf$/i.test(ext) && !/[\/\\?#]/.test(ext)) {
      const existing = job.candidates.find((candidate) => candidate.endsWith(`/${ext}`));
      if (existing) return [existing, ...job.candidates.filter((candidate) => candidate !== existing)];
      const base = job.candidates[0].replace(/\.[^./]+$/, "");
      return [`${base}/${ext}`, ...job.candidates];
    }
    if (!/^\.[a-z0-9]+$/i.test(ext)) return job.candidates;
    const preferred = job.candidates.filter((candidate) => candidate.endsWith(ext));
    if (!preferred.length) preferred.push(job.candidates[0].replace(/\.[^./]+$/, ext));
    return [...preferred, ...job.candidates.filter((candidate) => !preferred.includes(candidate))];
  } catch { return job.candidates; }
}

async function fetchAll() {
  const { d, jobs } = await plan();
  const root = mirrorRoot(d.clientVer);
  fs.mkdirSync(root, { recursive: true });
  const indexFile = path.join(root, "files.json");
  const index = fs.existsSync(indexFile) ? JSON.parse(fs.readFileSync(indexFile, "utf8")) : {};
  const absentFile = path.join(root, "unavailable.json");
  const absent = new Set(!process.argv.includes("--retry-missing") && fs.existsSync(absentFile) ? JSON.parse(fs.readFileSync(absentFile, "utf8")) : []);
  const missing = [], failed = [];
  const cached = (rel) => {
    const dest = path.join(root, rel);
    if (!fs.existsSync(dest) || !fs.statSync(dest).isFile()) return false;
    index[rel] = fs.statSync(dest).size;
    return true;
  };
  let done = 0, bytes = 0, last = Date.now();
  const t0 = Date.now();
  const tick = () => {
    done++;
    if (Date.now() - last > 5000) {
      last = Date.now();
      console.log(`  ${done}/${jobs.length} files, ${(bytes / 1e6).toFixed(1)} MB new, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
  };
  const save = async (rel, body) => {
    const dest = path.join(root, rel);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest + ".part", body);
    fs.renameSync(dest + ".part", dest);
    index[rel] = body.length;
    bytes += body.length;
  };

  await pool(jobs, CONCURRENCY, async (job) => {
    try {
      if (job.native) {
        const candidates = nativeCandidates(job, root);
        let found = candidates.some(cached);
        if (!found) for (const c of candidates) {
          if (absent.has(c)) continue;
          try { await save(c, await http.get(GAME + c)); found = true; break; }
          catch (e) { if (!isNotFound(e)) throw e; if (/HTTP 404/.test(e.message)) absent.add(c); }
        }
        if (!found) missing.push({ group: job.group, uuid: job.uuid, type: job.type, asset: job.asset });
        // The browser chooses a supported compressed variant even when PNG exists.
        // Cache these independently; 404 means that format was never published.
        for (const variant of job.variants || []) {
          if (cached(variant) || absent.has(variant)) continue;
          try { await save(variant, await http.get(GAME + variant)); } catch (e) { if (!isNotFound(e)) throw e; if (/HTTP 404/.test(e.message)) absent.add(variant); }
        }
        return;
      }
      if (job.body == null && cached(job.path)) return;
      try { await save(job.path, job.body != null ? Buffer.from(job.body) : await http.get(GAME + job.path)); }
      catch (e) { if (isNotFound(e)) missing.push({ group: job.group, path: job.path }); else throw e; }
    } catch (e) {
      failed.push({ job: job.path || job.uuid, error: e.message });
    } finally {
      tick();
    }
  });

  fs.writeFileSync(indexFile, JSON.stringify(index));
  fs.writeFileSync(absentFile, JSON.stringify([...absent]));
  fs.writeFileSync(path.join(root, "missing.json"), JSON.stringify(missing, null, 1));
  fs.writeFileSync(path.join(root, "failed.json"), JSON.stringify(failed, null, 1));
  fs.writeFileSync(path.join(root, "deploy.json"), JSON.stringify({
    clientVer: d.clientVer, settingsFile: d.settingsFile, bundleVers: d.bundleVers,
    bundles: BUNDLES, mirroredAt: new Date().toISOString(),
  }, null, 1));
  const total = Object.values(index).reduce((a, b) => a + b, 0);
  console.log(`done in ${((Date.now() - t0) / 1000).toFixed(0)}s: ${Object.keys(index).length} files, ${(total / 1e6).toFixed(1)} MB on disk (${(bytes / 1e6).toFixed(1)} MB new)`);
  console.log(`missing ${missing.length} (see missing.json), failed ${failed.length}`);
  failed.slice(0, 20).forEach((f) => console.log("  fail", f.job, f.error));
  console.log("mirror:", path.relative(process.cwd(), root));
  if (failed.length) process.exitCode = 1;
}

module.exports = { fetchAll, nativeCandidates };
