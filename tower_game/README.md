# TowerGame standalone (Xây Nhà Mơ Ước, offline)

The game's TowerGame minigame (activity 1311332, linkActCode 1021) running on its own:
the game's own Cocos 2.4 engine, the TowerGame modules taken from the main bundle,
the real `ActViewTowerGame_1021` and result prefabs, Vietnamese text. There is no
login, lobby or server. Game code and assets are written under `.tmp/` only and are
never committed. This folder holds the build/serve sources.

The activity-only parts of the screen are hidden: event countdown, points track with
milestone rewards, task button, and the daily first-run reward panel. Games played,
total floors and best floors are kept in `localStorage` (`tower-game-progress`).

## Steps

Needs the battle_sim mirror (`.tmp/battle_sim/mirror/<client>`), a cached config with
`lang_vi.bin` (`.tmp/battle_sim/config/<ver>`) and the split main bundle
(`scripts/bundle/fetch_bundle.py`).

```
node tower_game/build.js                # .tmp/tower_game/dist: game.js, lang/activity/build json, engine, web
node tower_game/serve.js --record       # play once: start, a few floors, game over, close the popup
node tower_game/freeze.js               # .tmp/tower_game/frozen: dist with packs cut to the loaded assets
node tower_game/serve.js --dist .tmp/tower_game/frozen   # offline, http://127.0.0.1:8125/
node tower_game/export.js --out D:/myData/tower-game-standalone   # self-contained static site
```

- `--record` fetches each missing `assets/<bundle>/...` file (mirror, then
  `.tmp/tower_game/cache`, then the game host), saves it into dist and lists it in
  `dist/record.json`. The page also reports the uuids it loaded (`dist/loaded.json`).
- `freeze.js` rebuilds every requested import pack with only the loaded entries and
  trims the bundle configs to match (about 9.6MB of packs down to 0.3MB). Fonts over
  1MB (the game's CJK label fonts, 24MB) are cut to the characters in `lang.json` plus
  ASCII with fonttools `pyftsubset` via `uvx` (about 170KB); without `uvx` they stay
  whole. The frozen build is about 4MB. dist is not changed, so recording can go on there.
- The frozen folder is static files. Any static server works; only `serve.js` answers
  the page's `__record` probe, so other servers show one harmless 404 for it.
- `export.js` copies the frozen build outside the repo, cuts each bundle config to the
  shipped assets (activity config 578KB to 2KB), turns off the record probe
  (`build.json` `standalone: true`) and writes a README with run/deploy notes. The
  result (about 3.4MB) runs on any static server with no repo, Node or network.
  Private use only: the code and assets are the publisher's.
- `?fps=30` sets the frame rate (default 60).

## Files

| File | Role |
| --- | --- |
| `lib/manifest.js` | Module roots, stubbed hubs, placeholder components, prefabs, bundles |
| `build.js` | Module closure → `game.js`; VN strings resolved in Node with the game's own LangParser; activity config from a capture; placeholder class ids and fields |
| `web/boot.js` | Loads the engine (`src/cocos2d-js-min.*.js`, the game's own 2.4.15 build) and modules, registers placeholders, builds the 720x1280 canvas, ticks `UpdateMgr` like the game's `Main` |
| `web/stubs.js` | Replacements for lobby hubs (ResourceManager, UIMgr, ActivityModule, ...) |
| `web/view.js` | Port of `ActViewTowerGame` and `ActivitySimpleResultView`; local answers to `DoCommonOperation` |
| `serve.js`, `freeze.js`, `export.js` | Record server, pack/font trimming, standalone export |

## Limits

- Placeholders: components on prefab nodes this port keeps hidden (reward items and
  lists, player model, title; see `PLACEHOLDERS` in `lib/manifest.js`) are registered
  by class id as empty components, so their code is not shipped. `game.js` keeps 57
  of the bundle's 4913 modules (about 200KB).
- No audio, no help popup (`!` button), no rewards.
- A new game deploy needs a new mirror, then build, record and freeze again. An asset
  the recording run never loaded is missing from the frozen build and shows as a 404.
- Text outside `lang.json` (a new string in a new deploy) would miss glyphs in the
  cut fonts until the next build + freeze.
