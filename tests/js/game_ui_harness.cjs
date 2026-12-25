// Runs tools/hauntedroom/game_ui.js against a tiny fake of the Cocos API and prints its result.
const fs = require("fs");
const path = require("path");

const script = fs.readFileSync(path.join(__dirname, "../../tools/hauntedroom/game_ui.js"), "utf8");

const makeNode = (name, options = {}) => {
  const node = {
    name,
    isValid: true,
    active: true,
    children: [],
    _components: [],
    world: [0, 0],
    size: [100, 40],
    anchor: [0.5, 0.5],
    parent: null,
    ...options,
    get activeInHierarchy() {
      return this.active && (!this.parent || this.parent.activeInHierarchy);
    },
    getContentSize() {
      return { width: this.size[0], height: this.size[1] };
    },
    getAnchorPoint() {
      return { x: this.anchor[0], y: this.anchor[1] };
    },
    convertToWorldSpaceAR(point) {
      return { x: this.world[0] + point.x, y: this.world[1] + point.y };
    },
  };
  for (const child of node.children) child.parent = node;
  return node;
};

const LAYERS = { HangupView: 0, FullScreen: 1, Battle: 2, Main: 3, View: 4, Story: 6, ExtGame: 7, Loading: 9 };

// Design size 810x1440 shown in a 405x720 canvas at page x=117, devicePixelRatio 2:
// the backing store is 810x1440, so one design unit is half a page pixel.
const setup = (entries) => {
  const views = Object.fromEntries(entries.map((entry) => [entry.view.name, entry.view]));
  global.cc = {
    v2: (x, y) => ({ x, y }),
    Camera: { findCamera: () => null },
    game: {
      canvas: { getBoundingClientRect: () => ({ left: 117, top: 0, width: 405, height: 720, right: 522, bottom: 720 }) },
    },
    view: {
      getViewportRect: () => ({ x: 0, y: 0 }),
      getDevicePixelRatio: () => 2,
      getScaleX: () => 1,
      getScaleY: () => 1,
    },
  };
  const manager = {
    getView: (name) => views[name] || null,
    _instanceStore: { length: entries.length, getValueByIndex: (index) => entries[index] },
  };
  global.window = {
    __require: (name) => ({ UIMgr: { UIMgr: { Ins: manager } }, UILayerType: { UILayerType: LAYERS } })[name],
  };
};

const lobby = () => {
  const mail = makeNode("btn_tr4", { world: [600, 1200] });
  const chest = makeNode("Btn_Hangup", { world: [100, 100], anchor: [0, 0] });
  const chestOwner = makeNode("hangup_reward_comp", { _components: [{}, { btn_hangup: { node: chest } }] });
  const hidden = makeNode("hidden_parent", { active: false, children: [makeNode("buried")] });
  const outside = makeNode("outside", { world: [5000, 0] });
  const root = makeNode("root", { children: [mail, chestOwner, chest, hidden, outside] });
  return { view: { name: "HangUpView", root, isPlayAnimation: false }, layerType: LAYERS.HangupView };
};
const panel = (name, layer, components = []) => ({
  view: {
    name,
    root: makeNode("root", { children: [makeNode("btn_getAll", { _components: components })] }),
    isPlayAnimation: true,
  },
  layerType: LAYERS[layer],
});

const scenarios = {
  not_loaded: () => {
    global.window = {};
  },
  lobby: () => setup([lobby()]),
  mail_open: () => setup([lobby(), panel("MailMainPanel", "FullScreen", [{ isGrey: true }]), panel("CommonRewardView", "View")]),
  battle: () => setup([lobby(), panel("BattleView", "Battle")]),
};

scenarios[process.argv[2]]();
const run = eval(script);
const nodes = [
  ["HangUpView", "btn_tr4"],
  ["HangUpView", "hangup_reward_comp>btn_hangup"],
  ["HangUpView", "buried"],
  ["HangUpView", "outside"],
  ["HangUpView", "no_such_node"],
  ["MailMainPanel", "btn_getAll"],
];
console.log(JSON.stringify(run([["HangUpView", "MailMainPanel"], nodes])));
