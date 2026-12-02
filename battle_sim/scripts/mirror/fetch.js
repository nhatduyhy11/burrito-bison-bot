"use strict";
// `mirror.js fetch`: download every planned file into the mirror, resumable (files.json index),
// natives probed per candidate extension; writes missing.json and deploy.json.
const fs = require("fs");
const path = require("path");
const http = require("../../lib/http");
const { GAME, BUNDLES, mirrorRoot, plan } = require("./plan");

const CONCURRENCY = 8;

async function pool(items, n, fn) {
  let i = 0;
  await Promise.all(Array.from({ length: n }, async () => {
    while (i < items.length) { const it = items[i++]; await fn(it); }
  }));
}

function isNotFound(e) { return /HTTP (403|404)/.test(e.message); }

async function fetchAll() {
  const { d, jobs } = await plan();
  const root = mirrorRoot(d.clientVer);
  fs.mkdirSync(root, { recursive: true });
  const indexFile = path.join(root, "files.json");
  const index = fs.existsSync(indexFile) ? JSON.parse(fs.readFileSync(indexFile, "utf8")) : {};
  const missing = [], failed = [];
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
        if (job.candidates.some((c) => index[c] != null)) return;
        for (const c of job.candidates) {
          try { await save(c, await http.get(GAME + c)); return; } catch (e) { if (!isNotFound(e)) throw e; }
        }
        missing.push({ group: job.group, uuid: job.uuid, type: job.type, asset: job.asset });
        return;
      }
      if (index[job.path] != null && fs.existsSync(path.join(root, job.path))) return;
      try { await save(job.path, job.body != null ? Buffer.from(job.body) : await http.get(GAME + job.path)); }
      catch (e) { if (isNotFound(e)) missing.push({ group: job.group, path: job.path }); else throw e; }
    } catch (e) {
      failed.push({ job: job.path || job.uuid, error: e.message });
    } finally {
      tick();
    }
  });

  fs.writeFileSync(indexFile, JSON.stringify(index));
  fs.writeFileSync(path.join(root, "missing.json"), JSON.stringify(missing, null, 1));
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

module.exports = { fetchAll };
