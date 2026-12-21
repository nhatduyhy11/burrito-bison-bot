// Game environment the isolated boot needs before game code runs: the globals the game's
// index.html defines, its JSON.parse patch, and the config / language .bin parsers.
import { sim, step, R } from "./core.js";

// Same global patch the game installs in Main.doHook (lenient JSON.parse).
export function patchJsonParse() {
  if (JSON._parse == null) {
    JSON._parse = JSON.parse;
    JSON.parse = function (e, t) {
      return typeof e === "object" || Array.isArray(e) ? e : e == null ? [] : e === "" ? [] : JSON._parse((e.trim && e.trim()) || e, t);
    };
  }
}

// Globals the game's index.html defines and game code calls (AgentConfig, ThemeModule, ...).
// localConfig is the static object embedded in the mirrored index.html; remoteConfig comes
// from a server call (get_versionInfoApi) in the real page, so here it stays empty and the
// game falls back to its defaults; urlKV (the page's query) is empty too.
export async function defineIndexGlobals() {
  const html = await (await fetch("/index.html")).text();
  const m = /var localConfig = (\{.*\});?\s*$/m.exec(html);
  const localConfig = m ? JSON.parse(m[1]) : {};
  const remoteConfig = {};
  const urlKV = {};
  window.getLocalAgent = () => localConfig;
  window.getRemoteAgent = () => remoteConfig;
  window.getUrlKV = () => urlKV;
  sim.checks.localConfig = { AgentCode: localConfig.AgentCode, SubAgentCode: localConfig.SubAgentCode, ClientVer: localConfig.ClientVer };
}

function configReader(bytes) {
  const QuickLZ = R("QuickLZ").QuickLZ;
  const BinaryReader = R("BinaryReader").BinaryReader;
  const reader = new BinaryReader();
  const data = QuickLZ.decompress(bytes);
  reader.init(data);
  return { reader, size: data.length };
}

export function loadConfigBin(bytes, parserName) {
  const Parser = R(parserName)[parserName];
  const { reader, size } = configReader(bytes);
  new Parser().writeBinaryDataWhenRead(reader);
  return size;
}

export async function loadLanguage(configVer, locale) {
  if (locale === "cn") { document.documentElement.lang = "zh-Hans"; return; } // YGG2 labels are embedded; no LangParser.
  const file = `lang_${locale}.bin`;
  const url = `/__sim_config/${configVer}/${file}`;
  const response = await fetch(url);
  if (response.status === 404) {
    step("language pack missing", { configVersion: configVer, file });
    return;
  }
  if (!response.ok) throw new Error(`HTTP ${response.status} ${url}`);

  const { reader } = configReader(new Uint8Array(await response.arrayBuffer()));
  const { LangParser } = R("LangParser");
  if (!new LangParser().writeBinaryDataImmediately(reader)) throw new Error(`Cannot parse ${url}`);

  const { LanguageType } = R("LanguageType");
  const { SettingModule } = R("SettingModule");
  // The normal setter persists settings and calls the SDK. Only this page needs the locale.
  const language = locale === "tw" ? LanguageType.ChineseTraditional : LanguageType.Vietnam;
  Object.defineProperty(SettingModule.Ins, "language", { get: () => language });
  R("ZoneUtils").ZoneUtils.Ins.setLabelShifter(language);
  window.setGetCodeFun((key) =>
    R("CusLangResLO").CusLangResLO.get(key)?.replacePath ??
    R("ForceLangLO").ForceLangLO.get(key)?.value ??
    LangParser.getCode(key));
  document.documentElement.lang = locale === "tw" ? "zh-Hant" : locale;
  sim.checks.language = { locale, configVersion: configVer };
  step("language", sim.checks.language);
}

export function countLO(name) {
  try {
    const LO = R(name)[name];
    if (typeof LO.tryToInit === "function") LO.tryToInit();
    const store = LO.store; // game List of rows
    return store ? (typeof store.length === "number" ? store.length : Object.keys(store).length) : null;
  } catch (e) { return String(e.message || e); }
}
