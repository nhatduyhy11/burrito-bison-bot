"use strict";
// What the standalone TowerGame takes from the game.

// Activity 1311332 = TowerGame linked to LabourDayDrawAct (linkActCode 1021).
const ACT_CODE = 1311332;

// Components referenced by the prefab + the game logic. Their dependency
// closure is copied into game.js, except the STUBBED hubs below.
const MODULE_ROOTS = [
  // game logic
  "TowerGameModule", "TowerGameConst", "ActViewTowerEvn", "BlockComp", "HookComp", "LineComp", "BackgroundComp",
  // components used in ActViewTowerGame_1021.prefab
  "GameLabel", "GameSprite", "GameSpine", "GameButton", "CustomBatchLeaf", "CustomBatchRender",
  "CommonProgressBar", "UnequalProgressBar", "CommonButtonComponent", "LiuHaiAdapter", "BlackEffect",
  "BtnHelpInfoComponent",
  // small shared code the view and stubs use directly
  "ClientEnum", "ResPathUtils", "GrayEffect", "ZoneConst", "BtnEventType", "LanguageType",
];

// Lobby hubs that would pull in most of the bundle; web/stubs.js replaces them.
const STUBBED = [
  "ResourceManager", "SettingModule", "ZoneUtils", "GuideDebug", "AudioMgr",
  "UIMgr", "ActivityModule", "ActivitySimpleResultView", "CommonInstructionsView",
  "LangParser", "CusLangResLO", "IllustratedGuideLO", "CommonColorIconLO",
  // only for EBattleResult_Battle_Enum in TowerGameModule._showEndDialog
  "BattleProto",
];

// Components on prefab nodes this port keeps hidden (reward items and lists, player
// model, title). Only their class ids are registered, as empty components, so the
// prefabs load without their code.
const PLACEHOLDERS = [
  "ActView390RewardItem", "BaseItem", "HeroStarComponent",
  "RoleSpineHandler", "TitleComponent", "LabelColorGradualEffect", "ScrollerListComponent", "BattleResultRewardItem",
];

// Sources scanned for i18n keys besides the kept modules (the view port mirrors them).
const EXTRA_I18N_SOURCES = ["ActViewTowerGame", "ActivityBaseView", "TimerManager", "ActivitySimpleResultView"];

const PREFAB = {
  view: { bundle: "activity", path: "prefabs/view/TowerGame/ActViewTowerGame_1021" },
};
PREFAB.result = { bundle: "battle", path: "prefabs/view/battle_view_result_activity" };
PREFAB.all = [PREFAB.view, PREFAB.result];

// Bundles the page registers with cc.assetManager.
const BUNDLES = ["internal", "resources", "login", "activity", "battle"];

module.exports = { ACT_CODE, MODULE_ROOTS, STUBBED, PLACEHOLDERS, EXTRA_I18N_SOURCES, PREFAB, BUNDLES };
