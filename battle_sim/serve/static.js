"use strict";
// Static file routing: URL -> file under the mirror / battle_sim/web / config cache / browser-safe
// lib, MIME types, and on-demand fetch of an older config's .bin files.
const path = require("path");

const LIB = path.join(__dirname, "..", "lib");
const BROWSER_LIB = new Set(["proto_rebuild.js"]);

const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
  ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav", ".m4a": "audio/mp4",
  ".mp4": "video/mp4", ".ttf": "font/ttf", ".atlas": "text/plain; charset=utf-8",
  ".txt": "text/plain; charset=utf-8", ".bin": "application/octet-stream",
};

function within(base, rel) {
  const abs = path.resolve(base, rel);
  return abs.startsWith(path.resolve(base) + path.sep) ? abs : null; // no path traversal
}

// dirs = { root: mirror folder (reassigned on live boot), web, config }.
function resolve(urlPath, { root, web, config }) {
  const rel = decodeURIComponent(urlPath.split("?")[0]).replace(/^\/+/, "") || "index.html";
  let abs;
  // The boot page sits at the root so the engine's relative bundle URLs (assets/...) resolve.
  if (rel === "sim.html") abs = path.join(web, "boot.html");
  else if (rel === "__sim/deploy.json") abs = path.join(root, "deploy.json");
  else if (rel.startsWith("__sim/")) abs = within(web, rel.slice(6));
  else if (rel.startsWith("__sim_config/")) abs = within(config, rel.slice(13));
  else if (rel.startsWith("__sim_lib/")) abs = BROWSER_LIB.has(rel.slice(10)) ? path.join(LIB, rel.slice(10)) : null;
  else abs = within(root, rel);
  if (!abs) return null;
  return { rel: rel.split(path.sep).join("/"), abs, local: rel.startsWith("__sim") || rel === "sim.html" };
}

// A capture made on an older config (e.g. before a game update) needs that config's .bin files.
// The config CDN keeps old versions, so fetch them on first request, like replay.js does
// (versions.resolveAssets). Public static files, no login; same in offline mode.
async function fetchConfig(rel, versions) {
  const m = /^__sim_config\/([a-z]+_\d+)\/(config|preload_config|lang_([a-z]+))\.bin$/.exec(rel);
  if (!m) return;
  try {
    if (m[3]) await versions.ensureLanguage(m[1], m[3]);
    else await versions.ensureConfig(m[1]);
    console.log("config fetched", rel);
  } catch (e) {
    console.log("config fetch failed", rel, e.message);
  }
}

module.exports = { TYPES, resolve, fetchConfig };
