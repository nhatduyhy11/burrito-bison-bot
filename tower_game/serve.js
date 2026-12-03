#!/usr/bin/env node
"use strict";
// Static server for the standalone TowerGame (.tmp/tower_game/dist).
//
//   node tower_game/serve.js            serve dist only (what a frozen build ships)
//   node tower_game/serve.js --record   also fetch missing assets/<bundle>/... files
//                                       (mirror -> cache -> game host), save them into
//                                       dist and list them in dist/record.json; the page
//                                       also reports the asset uuids it loaded, kept in
//                                       dist/loaded.json for freeze.js
//
// Options: --port 8125, --dist <dir>.
const fs = require("fs");
const http = require("http");
const path = require("path");
const assets = require("./lib/assets");

const ROOT = path.join(__dirname, "..");
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json",
  ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".ttf": "font/ttf", ".mp3": "audio/mpeg",
  ".atlas": "text/plain; charset=utf-8", ".bin": "application/octet-stream", ".plist": "text/xml",
};

function parseArgs(argv) {
  const args = { port: 8125, dist: path.join(ROOT, ".tmp", "tower_game", "dist"), record: false };
  for (let i = 0; i < argv.length; i += 1) {
    const k = argv[i];
    if (k === "--port") args.port = Number(argv[++i]);
    else if (k === "--dist") args.dist = path.resolve(argv[++i]);
    else if (k === "--record") args.record = true;
    else throw new Error(`unknown option ${k}`);
  }
  return args;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const build = JSON.parse(fs.readFileSync(path.join(args.dist, "build.json"), "utf8"));
  const mirrorDir = path.join(ROOT, ".tmp", "battle_sim", "mirror", build.client);
  const recordFile = path.join(args.dist, "record.json");
  const recorded = new Set(fs.existsSync(recordFile) ? JSON.parse(fs.readFileSync(recordFile, "utf8")) : []);
  const saveRecord = () => fs.writeFileSync(recordFile, JSON.stringify([...recorded].sort(), null, 1));

  const loadedFile = path.join(args.dist, "loaded.json");
  const loaded = new Set(fs.existsSync(loadedFile) ? JSON.parse(fs.readFileSync(loadedFile, "utf8")) : []);

  const server = http.createServer(async (req, res) => {
    if (req.url === "/__record") {
      if (req.method === "POST" && args.record) {
        let body = "";
        req.on("data", (c) => { body += c; });
        req.on("end", () => {
          const before = loaded.size;
          for (const u of JSON.parse(body || "[]")) loaded.add(String(u));
          if (loaded.size !== before) fs.writeFileSync(loadedFile, JSON.stringify([...loaded].sort(), null, 1));
          res.writeHead(204).end();
        });
      } else res.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ record: args.record }));
      return;
    }
    let rel;
    try {
      rel = assets.safeRel(decodeURIComponent(new URL(req.url, "http://x").pathname));
    } catch (e) {
      res.writeHead(400).end();
      return;
    }
    if (rel === "" || rel === ".") rel = "index.html";
    const file = path.join(args.dist, rel);
    const send = (body) => {
      res.writeHead(200, { "Content-Type": TYPES[path.extname(rel).toLowerCase()] || "application/octet-stream", "Cache-Control": "no-store" });
      res.end(body);
    };
    if (fs.existsSync(file) && fs.statSync(file).isFile()) {
      if (args.record && rel.startsWith("assets/") && !recorded.has(rel)) { recorded.add(rel); saveRecord(); }
      send(fs.readFileSync(file));
      return;
    }
    if (args.record && rel.startsWith("assets/")) {
      try {
        const { body, from } = await assets.fetchAssetFrom(mirrorDir, rel);
        fs.mkdirSync(path.dirname(file), { recursive: true });
        fs.writeFileSync(file, body);
        recorded.add(rel);
        saveRecord();
        console.log(`[record] ${from.padEnd(6)} ${rel}`);
        send(body);
        return;
      } catch (e) {
        console.log(`[record] MISS   ${rel} (${e.message})`);
      }
    } else if (rel.startsWith("assets/")) {
      console.log(`[serve] 404 ${rel}`);
    }
    res.writeHead(404).end();
  });
  server.listen(args.port, "127.0.0.1", () => {
    console.log(`TowerGame on http://127.0.0.1:${args.port}/ (${args.record ? "record" : "offline"}, dist ${path.relative(ROOT, args.dist)})`);
  });
}

main();
