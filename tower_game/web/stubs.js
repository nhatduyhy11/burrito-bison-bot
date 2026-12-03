// Stand-ins for the lobby hubs the TowerGame modules import (tower_game/lib/manifest.js
// STUBBED). Each entry has the module signature of the game's bundle: (require, module,
// exports). They keep only what the kept modules call; everything server-side goes to
// window.__tower (view.js), which answers locally.
(function () {
  "use strict";
  const T = () => window.__tower;
  const lang = () => (T() && T().lang) || { code: {}, prefab: {}, cus: {}, force: {} };

  function emitter(target) {
    const map = new Map();
    target.addListener = function (type, fn, ctx) {
      if (!map.has(type)) map.set(type, []);
      map.get(type).push({ fn, ctx });
    };
    target.removeListener = function (type, fn, ctx) {
      const list = map.get(type);
      if (list) map.set(type, list.filter((l) => l.fn !== fn || l.ctx !== ctx));
    };
    target.dispatchEvent = function (type, ...args) {
      for (const l of (map.get(type) || []).slice()) l.fn.call(l.ctx, type, args);
    };
    return target;
  }

  const stubs = {
    // Path "bundle/res/path.ext" -> bundle.load("res/path", type), as the game's loader does.
    ResourceManager(require, module, exports) {
      let nextId = 1;
      const live = new Set();
      const EXT_PREFIX = ["ext_ui/", "shuzhi/", "heroBust/", "model/", "model_frame/", "userProto", "battleLog", "data/"];
      function parse(p) {
        if (!p) return { bundleName: "", resPath: "", ext: "" };
        const parts = p.split("/");
        const bundleName = parts.shift();
        let resPath = parts.join("/");
        const m = /\.[^./]+$/.exec(resPath);
        const ext = m ? m[0] : "";
        if (m) resPath = resPath.slice(0, -ext.length);
        return { bundleName, resPath, ext };
      }
      function withBundle(name, cb) {
        const b = cc.assetManager.getBundle(name);
        if (b) cb(null, b);
        else cc.assetManager.loadBundle(name, cb);
      }
      function task(cb) {
        const id = nextId++;
        live.add(id);
        return { id, done: (err, asset) => { if (!live.delete(id)) return; if (err) console.warn("[tower] load", err.message); if (cb) cb(err, asset); } };
      }
      class ResourceManager {
        static get sInstance() { return this._ins || (this._ins = new ResourceManager()); }
        load(p, type, cb) {
          const t = task(cb);
          if (typeof p !== "string") { t.done(new Error("load: non-string path"), null); return t.id; }
          const { bundleName, resPath } = parse(p);
          withBundle(bundleName, (err, b) => (err ? t.done(err, null) : b.load(resPath, type, t.done)));
          return t.id;
        }
        loadSpriteFrame(p, cb) { return this.load(p, cc.SpriteFrame, cb); }
        loadSpine(p, cb) { return this.load(p, sp.SkeletonData, cb); }
        loadList(paths, type, cb) {
          const t = task(cb);
          const parsed = (paths || []).map(parse);
          const name = parsed.length && parsed[0].bundleName;
          if (!name) { t.done(new Error("loadList: empty"), null); return t.id; }
          withBundle(name, (err, b) => (err ? t.done(err, null) : b.load(parsed.map((x) => x.resPath), type, t.done)));
          return t.id;
        }
        loadRemote(url, opts, cb) {
          const t = task(cb);
          cc.assetManager.loadRemote(url, opts, (err, a) => t.done(err, a instanceof cc.Texture2D ? new cc.SpriteFrame(a) : a));
          return t.id;
        }
        stopLoad(id) { live.delete(id); }
        isLoading(id) { return live.has(id); }
        cacheAsset(a) { if (a && a.addRef) a.addRef(); }
        uncacheAsset(a) { if (a && a.decRef && a.refCount > 0) a.decRef(false); }
        addDynamicAsset(a) { this.cacheAsset(a); }
        releaseDynamicAsset() {}
        isExtRes(p) { return !!p && EXT_PREFIX.some((x) => p.startsWith(x)); }
        parseResPath(p) { return parse(p); }
        getAsset(p, type) {
          const { bundleName, resPath } = parse(p);
          const b = cc.assetManager.getBundle(bundleName);
          const info = b && b.getInfoWithPath(resPath, type);
          return info && cc.assetManager.assets.get(info.uuid);
        }
        hasAssetInBundle(p, type) {
          const { bundleName, resPath } = parse(p);
          const b = cc.assetManager.getBundle(bundleName);
          return !!(b && b.getInfoWithPath(resPath, type));
        }
      }
      ResourceManager.ExtDepResKey = "_extDepRes";
      ResourceManager.UuidKey = "_uuid";
      ResourceManager.SpriteFrameSuffix = ".spriteframe";
      ResourceManager.resourcesPrefix = "db://assets/resources/";
      ResourceManager.bundlesPrefix = "db://assets/bundles/module/";
      emitter(ResourceManager.prototype);
      exports.resource = { ResourceManager };
    },

    SettingModule(require, module, exports) {
      const { LanguageType } = require("LanguageType");
      exports.SettingModule = { Ins: emitter({ language: LanguageType.Vietnam, isOpenMusic: false, isOpenSound: false }) };
    },

    ZoneUtils(require, module, exports) {
      const ZoneConst = require("ZoneConst");
      exports.ZoneUtils = {
        Ins: {
          zone: ZoneConst.ZoneType.SEA,
          getLanguageConfig: (l) => ZoneConst.Language_Config[l],
          getLanguageVoiceConfig: (l) => ZoneConst.Language_Voice_Config[l],
          getZoneConfigByLang: () => ({ config: "" }),
          setLabelShifter() {},
        },
      };
    },

    GuideDebug(require, module, exports) { exports.GuideDebug = { Ins: { isDebug: false, hookBtnTap() {} } }; },

    AudioMgr(require, module, exports) {
      exports.AudioMgr = { Ins: { playSound() {}, playMusic() {}, stopMusic() {}, vibrateShort() {} } };
    },

    GeneralConfig(require, module, exports) {
      exports.GeneralConfig = {
        getHeroStarInfo: () => ({ star: 0, starNum: 0, icon: "" }),
        convertRewardList: (list) => (list || []).map((r) => ({ type: r[0], code: r[1], num: r[2] })),
      };
    },

    UIMgr(require, module, exports) {
      exports.UIMgr = { Ins: emitter({ open: (cls, layer, data) => T().openView(cls, layer, data), close() {} }) };
    },

    // Server ops answered by view.js (no network).
    ActivityModule(require, module, exports) {
      const ins = emitter({
        doCommonOperation: (op, a, cb) => T().operate(op, cb),
        getData: (code) => T().getData(code),
        getConfig: (code) => T().getConfig(code),
        getKeyConfig: (code) => T().getKeyConfig(code),
        getActivityEndDt: () => T().activity.endDt || 0,
        getActivityModuleId: () => 0,
        openViewByCode() {},
        isOpen: () => true,
      });
      exports.ActivityModule = { Ins: ins };
    },

    ActivitySimpleResultView(require, module, exports) { exports.ActivitySimpleResultView = function ActivitySimpleResultView() {}; },
    CommonInstructionsView(require, module, exports) { exports.CommonInstructionsView = function CommonInstructionsView() {}; },

    LangParser(require, module, exports) {
      exports.LangParser = {
        getCode: (k) => lang().code[k] ?? k,
        getPrefab: (k) => lang().prefab[k] ?? k,
      };
    },
    CusLangResLO(require, module, exports) {
      exports.CusLangResLO = { get: (k) => (lang().cus[k] ? { replacePath: lang().cus[k] } : undefined) };
    },
    ConstLO(require, module, exports) { exports.ConstLO = { get: () => undefined }; },
    IllustratedGuideLO(require, module, exports) { exports.IllustratedGuideLO = { store: { getValues: () => [] }, get: () => undefined }; },
    EntityDataLoader(require, module, exports) { exports.EntityDataLoader = { Ins: { getDataLoader: (e) => T().itemLoader(e) } }; },
    CommonColorIconLO(require, module, exports) { exports.CommonColorIconLO = { store: {}, get: () => undefined }; },
    AgentConfig(require, module, exports) { exports.AgentConfig = { Ins: { isSmallPkg: false, remoteResHost: "" } }; },
  };

  window.__towerStubs = stubs;
})();
