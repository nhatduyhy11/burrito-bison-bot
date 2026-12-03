// Offline stand-in for the game's ActViewTowerGame (activity view) and the server ops
// it sends. The prefab, its components and the tower logic are the game's own; this file
// only wires them as ActViewTowerGame does (init / initGame / onStart / playGame /
// updateTop) and answers DoCommonOperation locally ({id:1} start, {id:2} game over).
// The activity-only parts (event timer, points track, tasks, daily reward) are hidden.
// Games played / total / best floors stay in localStorage.
(function () {
  "use strict";
  const R = (name) => window.__require(name);
  const STORE_KEY = "tower-game-progress";

  function loadStore() {
    try { return JSON.parse(localStorage.getItem(STORE_KEY)) || {}; } catch (e) { return {}; }
  }
  function saveStore(data) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(data)); } catch (e) { /* private mode */ }
  }
  function findNode(root, name) {
    const queue = [root];
    while (queue.length) {
      const n = queue.shift();
      if (n.name === name) return n;
      queue.push(...n.children);
    }
    return null;
  }

  class TowerView {
    constructor({ lang, activity, build }) {
      this.lang = lang;
      this.activity = activity;
      this.build = build;
      this.code = activity.code;
      this.progress = Object.assign({ maxScore: 0, totalScore: 0, games: 0 }, loadStore());
    }

    // ---- hooks for web/stubs.js ---------------------------------------------------

    get data() {
      // value = per-game salt the server sends for encodeScore; irrelevant offline.
      return Object.assign({ value: 0 }, this.progress);
    }
    getData() { return this.data; }
    getConfig() { return this.activity.config[`t_atv${this.code}`] || {}; }
    getKeyConfig() { return this.activity.config[`t_atv${this.code}_key`] || {}; }
    itemLoader() { return undefined; }

    operate(op, cb) {
      const args = JSON.parse(op.jsonArgs || "{}");
      const TG = R("TowerGameModule").TowerGame.Ins;
      const p = this.progress;
      if (args.id === 2) {
        const score = TG.getVariable(R("TowerGameConst").TowerGameConst.successCount) || 0;
        p.games += 1;
        p.totalScore += score;
        p.maxScore = Math.max(p.maxScore, score);
      }
      saveStore(p);
      setTimeout(() => {
        if (cb) cb({ err: 0 });
        if (this.root && this.root.isValid) this.updateView();
      }, 0);
    }

    openView(cls, layer, data) {
      const name = cls && cls.name;
      if (name === "ActivitySimpleResultView") this._showResult(data);
      else console.log("[tower] view not included offline:", name);
    }

    // ---- ActViewTowerGame ----------------------------------------------------------

    async open(parent) {
      const bundle = cc.assetManager.getBundle(this.build.prefab.bundle);
      const prefab = await new Promise((ok, ko) => bundle.load(this.build.prefab.path, cc.Prefab, (e, p) => (e ? ko(e) : ok(p))));
      this.root = cc.instantiate(prefab);
      parent.addChild(this.root);
      this.init();
      this.addEvents();
      this.initGame();
      this.updateView();
    }

    get(name, cls) {
      const n = findNode(this.root, name);
      if (!n) { console.warn("[tower] node missing:", name); return null; }
      return cls ? n.getComponent(cls) : n;
    }

    init() {
      const GameLabel = R("GameLabel").GameLabel;
      const GameSprite = R("GameSprite").GameSprite;
      const GameButton = R("GameButton").GameButton;
      const GameSpine = R("GameSpine").GameSpine;
      const CommonButtonComponent = R("CommonButtonComponent").CommonButtonComponent;
      this._BtnHelpInfo = this.get("BtnHelpInfo", R("BtnHelpInfoComponent").BtnHelpInfoComponent);
      this._gp_info = this.get("gp_info");
      this._gp_target = this.get("gp_target");
      this._BG = this.get("BG", R("BackgroundComp").BackgroundComp);
      this._game = this.get("evn", R("ActViewTowerEvn").ActViewTowerEvn);
      this._btn_start = this.get("btn_start", CommonButtonComponent);
      this._timeTxt = this.get("timeTxt", GameLabel);
      this._Hook = this.get("Hook", R("HookComp").HookComp);
      this._Block = this.get("Block");
      this._Line = this.get("Line", R("LineComp").LineComp);
      this._Label = this.get("Label", GameLabel);
      this.LabelScoreH = this.get("LabelScoreH", GameLabel);
      this._commonProgressBar = this.get("commonProgressBar", R("UnequalProgressBar").UnequalProgressBar);
      this.scroll = this.get("scroll", cc.ScrollView);
      this.gp_reward = this.get("gp_reward");
      this._reward_history = this.get("reward_history");
      this._lb_rewardTarget = this.get("lb_rewardTarget", cc.Label);
      this._lb_nowProcess = this.get("lb_nowProcess", cc.Label);
      this._node_rewards = this.get("node_rewards");
      this._btn_close = this.get("btn_close", GameButton);
      this._btn_task = this.get("btn_task", CommonButtonComponent);
      this._img_task_red = this.get("img_task_red", GameSprite);
      this._lb_target = this.get("lb_target", GameLabel);
      this._reward_target = this.get("reward_target");
      this._list_reward = this.get("list_reward");
      this._btn_target = this.get("btn_target", GameButton);
      this._game_score = this.get("game_score", GameSprite);
      this._view_score = this.get("view_score", GameSprite);
      this._lb_score = this.get("lb_score", GameLabel);
      this._node_reward_di = this.get("node_reward_di", GameSprite);
      this._sp_bg = this.get("sp_bg", GameSpine);
      this._lb_title = this.get("lb_title", GameLabel);
    }

    addEvents() {
      const BtnEventType = R("BtnEventType").BtnEventType;
      const TG = R("TowerGameModule");
      this._btn_start.addListener(BtnEventType.OnTouchTap, this.onStart, this);
      this._btn_close.addListener(BtnEventType.OnTouchTap, this.onClose, this);
      TG.TowerGame.Ins.addListener(TG.ActView1071EventType.TOWER_GAME, this.updateTop, this);
    }

    updateView() {
      const TG = R("TowerGameModule").TowerGame.Ins;
      const C = R("TowerGameConst").TowerGameConst;
      const data = this.data;
      TG.code = this.code;
      if (this._BtnHelpInfo) this._BtnHelpInfo.moduleHelpId = 0;
      this.LabelScoreH.string = "" + TG.getVariable(C.successCount);
      if (!TG.getVariable(C.gameStartNow)) {
        this._gp_info.active = true;
        this._game_score.node.active = false;
        this._sp_bg.node.active = true;
      }
      this._hideActivityParts();
      if (this.lang.title) this._lb_title.string = this.lang.title;
    }

    // Lobby/activity parts the offline game drops: event countdown, cumulative-points
    // track with milestone rewards, task button, daily first-run reward panel.
    _hideActivityParts() {
      for (const n of [this._timeTxt.node, this._view_score.node, this._node_reward_di.node, this._node_rewards, this._btn_task.node, this._gp_target]) {
        n.active = false;
      }
    }

    initGame() {
      const TG = R("TowerGameModule").TowerGame.Ins;
      const C = R("TowerGameConst").TowerGameConst;
      const BlockComp = R("BlockComp").BlockComp;
      TG.gameEnd();
      TG.setVariable(C.blockCount, 0);
      TG.setVariable(C.successCount, 0);
      TG.setVariable(C.failedCount, 0);
      TG.setVariable(C.EvnHeight, this._BG.node.height);
      this._BG.offsetHeight = this.root.height;
      TG.setVariable(C.blockWidth, this._Block.width);
      TG.setVariable(C.blockHeight, this._Block.height);
      TG.setVariable(C.lineWidth, this._Line.node.width);
      TG.setVariable(C.lineInitialOffset, -(this.root.height / 2 - 1.5 * this._BG.img_dizuo.node.height));
      this._Line.instanceY = -(this.root.height / 2 - 220);
      TG.setVariable(C.ropeHeight, this._Hook.node.height);
      this._Hook.compData = { hookHeight: this._Hook.node.height, EvnHeight: this._BG.node.height };
      this._Block.getComponent(BlockComp).compData = {
        blockWidth: this._Block.width, blockHeight: this._Block.height,
        ropeHeight: this._Hook.node.height, EvnHeight: this._BG.node.height,
      };
    }

    onStart() {
      this._gp_info.active = false;
      this._sp_bg.node.active = false;
      this._game_score.node.active = true;
      this.initGame();
      this.playGame();
      R("ActivityModule").ActivityModule.Ins.doCommonOperation({ code: this.code, jsonArgs: JSON.stringify({ id: 1 }) });
    }

    playGame() {
      this._game.startGame();
      this._Label.string = i18n(["当前层数:"]);
      this.LabelScoreH.string = "0";
    }

    // The close button leaves a running game (counts as over) and returns to the start screen.
    onClose() {
      const TG = R("TowerGameModule").TowerGame.Ins;
      const C = R("TowerGameConst").TowerGameConst;
      if (TG.getVariable(C.gameStartNow)) TG.addFailedCount();
      else { this.initGame(); this._BG.initNode(); this.updateView(); }
    }

    updateTop(type, args) {
      const code = args && args[0];
      if (code && code === this.code) this.LabelScoreH.string = (args[1] || 0).toString();
    }

    // ---- result popup ----------------------------------------------------------------
    // ActivitySimpleResultView on the game's battle_view_result_activity prefab: win
    // spines ("cx" then looping "xh"), the tip line, close on a background tap once shown.
    // The player model, title and reward lists stay hidden (TowerGame sends no reward).

    async _showResult(vo) {
      try {
        if (!this._resultPrefab) {
          const { bundle, path } = this.build.resultPrefab;
          this._resultPrefab = await new Promise((ok, ko) => cc.assetManager.getBundle(bundle).load(path, cc.Prefab, (e, p) => (e ? ko(e) : ok(p))));
        }
      } catch (e) {
        console.error("[tower] result popup", e);
        this._onResultClosed();
        return;
      }
      const GameSpine = R("GameSpine").GameSpine;
      const GameButton = R("GameButton").GameButton;
      const BtnEventType = R("BtnEventType").BtnEventType;
      const node = cc.instantiate(this._resultPrefab);
      this.root.parent.addChild(node);
      const get = (name, cls) => { const n = findNode(node, name); return n && cls ? n.getComponent(cls) : n; };
      const spine = (name) => get(name, GameSpine);
      const winFront = spine("sp_win_front"), winBack = spine("sp_win_back"), winCircle = spine("sp_win_circle");
      const loseFront = spine("sp_lose_front"), loseBack = spine("sp_lose_back");
      const bg = get("bg"), imgBg = get("img_bg"), nodeClose = get("node_close"), nodeTips = get("node_tips");
      let playDone = false;

      imgBg.getComponent(cc.Layout).updateLayout();
      bg.opacity = 0; bg.height = 0;
      for (const sp of [loseBack, loseFront, winBack, winCircle, winFront]) sp.node.opacity = 0;
      imgBg.children.forEach((c, i) => { if (i >= 1) c.opacity = 0; });
      get("node_top").active = true;
      get("roleSpineHandler").active = false;
      get("node_reward").active = false;
      for (const sp of [winBack, winFront, winCircle]) sp.node.active = true;
      for (const sp of [loseBack, loseFront]) sp.node.active = false;

      const showPanel = () => {
        bg.opacity = 255;
        const h = imgBg.height;
        cc.tween(bg).set({ height: 0 }).to(0.15, { height: h + 60 }).to(0.05, { height: h }).start();
        nodeClose.getComponent(cc.Layout).paddingTop = 80;
        nodeClose.active = true;
        nodeTips.active = !!vo.tipStr;
        if (vo.tipStr) get("rt_tips", cc.RichText).string = vo.tipStr;
      };
      const play = (sp, withEvents) => {
        sp.node.opacity = 255;
        sp.setCompleteListener(() => { sp.play("xh", true, true); sp.setCompleteListener(null); });
        if (withEvents) sp.setEventListener((entry, ev) => { if (ev.data.name === "dikuanchuxian") showPanel(); });
        sp.play("cx", false, true);
      };
      R("TimeMgr").TimeMgr.Ins.callLater(0.7, () => {
        imgBg.children.forEach((c, i) => { if (i >= 1) c.opacity = 255; });
        play(winFront, true);
        play(winBack, false);
        play(winCircle, false);
        playDone = true;
      });
      const btn = get("black_bg_node", GameButton);
      btn.addListener(BtnEventType.OnTouchEnd, () => {
        if (!playDone || !node.isValid) return;
        node.destroy();
        if (vo.closeCB) vo.closeCB();
        this._onResultClosed();
      }, this);
    }

    _onResultClosed() {
      this.initGame();
      this._BG.initNode();
      this.updateView();
    }
  }

  window.TowerView = TowerView;
})();
