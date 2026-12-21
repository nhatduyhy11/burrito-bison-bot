// Setup page for local playtest profiles (served at /__sim/setup.html). Entry module.
//
// Builds the JSON that web/battle/profile.js reads (`sandbox --play --profile <file>`) from the
// catalogs in hero-dict.json + support-dict.json, map-dict.json, boss-dict.json, creeps-dict.json,
// blood-dict.json and antique-dict.json (scripts/gen_profile_dict.js). ES modules + Preact/htm from vendor/
// (import map in setup.html, no build step): skin-rules.js (skin input rules), profile/
// (state <-> profile), ui/ (html`` + small components), sections/ (form sections), side.js (right
// column), capture.js (capture prefill), and this file (app state and boot).
//
// Opened through `sandbox --setup`, the page gets window.simPlay({battle, seed, profile}): sandbox
// saves the profile under .tmp/battle_sim/profiles/ and opens the battle with it.
import { render } from "preact";
import { useEffect, useMemo, useState } from "preact/hooks";
import { html } from "./ui/index.js";
import { bloodTeams, capturedArtifact, prefill } from "./capture.js";
import { emptyState, fromProfile, normalize, stashValue, takeStashed, toProfile } from "./profile/index.js";
import { forRegion } from "./region.js";
import { FormSections } from "./sections/index.js";
import { Side } from "./side.js";

const STORE_KEY = "battleSimSetup";

// ---------- app ----------

function App({ dict, maps, bossDict, navalDict, creepsDict, campaignDict, bloodDict, antiqueDict, relicLines, beautyBagTypes, artifactDict, battles, initial, initialStatus, region, captureByRegion, changeRegion }) {
  const [state, setState] = useState(initial);
  const capturesForSetup = { ...captureByRegion, [region]: state.battle };
  const [switchingRegion, setSwitchingRegion] = useState(false);
  const [regionError, setRegionError] = useState("");
  const switchRegion = async (nextRegion) => {
    if (switchingRegion || nextRegion === region) return;
    setSwitchingRegion(true);
    setRegionError("");
    try {
      await changeRegion(nextRegion, { ...state, region, captureByRegion: capturesForSetup, profile: toProfile(state, dict) });
    } catch (err) {
      setRegionError(`Không đổi được vùng: ${err.message}`);
      setSwitchingRegion(false);
    }
  };
  // Every change goes through here: fn edits a copy (or returns a replacement), then skin rules normalize it.
  const update = (fn) =>
    setState((prev) => {
      const draft = structuredClone(prev);
      const next = fn(draft) || draft;
      normalize(next, dict);
      return next;
    });
  // Đêm Đỏ: Teams splits into Master / Guest; filled from the capture's lineup by owner.
  const fillBloodTeams = async () => {
    const teams = await bloodTeams(dict, region, state.battle);
    if (teams) update((s) => { s.heroes = [...teams.master, ...s.heroes.slice(teams.master.length)]; s.guestHeroes = teams.guest; });
  };
  // Untick parks the group's values in the session stash (profile/state.js); a re-tick with the
  // same battle + region restores them instead of re-prefilling from the capture — which, like the
  // Đêm Đỏ team refill, would wipe the edits the stash exists to keep.
  const toggleWithPrefill = async (group, on) => {
    const key = `${region}:${state.battle}:${group}`;
    if (!on) {
      stashValue(key, state[group]);
      if (group === "summonerSkins") stashValue(`${key}:worn`, state.summonerWorn);
      update((s) => void (s[group] = null));
      return;
    }
    const saved = takeStashed(key);
    if (saved) {
      update((s) => {
        s[group] = saved;
        if (group === "summonerSkins") s.summonerWorn = takeStashed(`${key}:worn`) || null;
      });
      return;
    }
    const value = await prefill(dict, maps, region, state.battle, group, navalDict);
    update((s) => void (s[group] = value));
    if (group === "map" && value?.mode === "blood") await fillBloodTeams();
  };
  const profile = useMemo(() => toProfile(state, dict), [state]);

  useEffect(() => {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify({ region, battle: state.battle, captureByRegion: capturesForSetup, seed: state.seed, profile }));
    } catch {
      // storage off
    }
  }, [profile, state.battle, state.seed]);

  const capturedHeroArtifact = (heroCode) => capturedArtifact(region, state.battle, heroCode);
  const capturedSummonerGear = () => prefill(dict, maps, region, state.battle, "summonerGear");
  const baseBattle = battles.find((b) => b.uuid === state.battle) || null;
  const ctx = { state, region, switchRegion, switchingRegion, dict, maps, bossDict, navalDict, creepsDict, campaignDict, bloodDict, baseBattle, fillBloodTeams, antiqueDict, relicLines, beautyBagTypes, artifactDict, update, toggleWithPrefill, capturedHeroArtifact, capturedSummonerGear };
  return html`
    <main id="form">
      ${regionError && html`<p class="err" role="alert">${regionError}</p>`}
      <${Side} ctx=${ctx} battles=${battles} profile=${profile} initialStatus=${initialStatus} />
      <${FormSections} ctx=${ctx} />
    </main>
  `;
}

// ---------- boot ----------

async function getJson(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  return response.json();
}

async function savedSetup() {
  try {
    const stored = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
    if (stored) return stored;
  } catch {
    // storage off
  }
  try {
    return await getJson("/__sim/last-setup.json"); // written by sandbox --setup
  } catch {
    return null;
  }
}

function bindAccordionToggle(root) {
  const button = document.getElementById("toggle-accordions");
  const accordions = () => [...root.querySelectorAll("details.accordion")];
  const updateLabel = () => {
    button.textContent = accordions().some((panel) => panel.open) ? "Thu gọn tất cả" : "Mở tất cả";
  };
  button.addEventListener("click", () => {
    const panels = accordions();
    const open = panels.every((panel) => !panel.open);
    panels.forEach((panel) => { if (!(open && panel.dataset.skipExpandAll)) panel.open = open; });
    updateLabel();
  });
  root.addEventListener("toggle", updateLabel, true);
  updateLabel();
  button.disabled = false;
}

async function showRegion(root, region, saved, switching = false) {
  const suffix = `?region=${region}`;
  const [heroDict, supportDict, maps, bossDict, navalDict, creepsDict, campaignDict, bloodDict, antiqueDict, relicDict, artifactDict, beautyBagDict, battles] = await Promise.all([
    ...["hero", "support", "map", "boss", "naval-boss", "creeps", "campaign", "blood", "antique", "relic", "artifact", "beautybag"].map((name) => getJson(`/__sim/dict/${name}-dict.json${suffix}`)),
    getJson(`/__sim/battles.json${suffix}`),
  ]);
  // One lookup table for both sides: hero-dict (heroes) + support-dict (the non-hero groups).
  const dict = { ...heroDict, ...supportDict };
  const captureByRegion = { ...saved?.captureByRegion };
  if (saved?.battle) captureByRegion[saved.region || "vn"] = saved.battle;
  const preferredCapture = captureByRegion[region];
  const battle = battles.some((b) => b.uuid === preferredCapture) ? preferredCapture : battles[0]?.uuid || "";
  let state = { ...emptyState(dict, antiqueDict), battle };
  let initialStatus = null;
  let profile = saved?.profile;
  if (profile) {
    try {
      const catalogs = { maps, bossDict, navalDict, bloodDict, antiqueDict, relicLines: relicDict.lines, beautyBagTypes: beautyBagDict.types };
      const adjusted = forRegion(profile, dict, catalogs);
      profile = adjusted.profile;
      if (adjusted.removed.length) {
        initialStatus = { text: `Vùng ${region.toUpperCase()} không có: ${adjusted.removed.join(", ")}.`, kind: "warn" };
      }
      state = fromProfile(profile, { battle, seed: saved.seed || "" }, dict, catalogs);
    } catch (err) {
      if (switching) throw err;
      initialStatus = { text: `Bỏ qua profile đã lưu: ${err.message}`, kind: "err" };
      profile = null;
    }
  }
  if (!profile?.heroes) {
    const teams = await bloodTeams(dict, region, battle);
    if (teams) {
      // A Đêm Đỏ capture opens in Đêm Đỏ mode with both sides filled.
      state.map = await prefill(dict, maps, region, battle, "map");
      state.heroes = [...teams.master, ...state.heroes.slice(teams.master.length)];
      state.guestHeroes = teams.guest;
    } else state.heroes = await prefill(dict, maps, region, battle, "heroes");
  }
  normalize(state, dict);
  const changeRegion = (next, current) => showRegion(root, next, current, true);
  // First mount adopts nothing from #app, so preact leaves the html placeholder ("đang tải…")
  // alive next to the rendered tree — drop it just before mounting (region switch diffs instead).
  if (!switching) root.textContent = "";
  try {
    render(html`<${App} key=${region} region=${region} captureByRegion=${captureByRegion} changeRegion=${changeRegion} dict=${dict} maps=${maps} bossDict=${bossDict} navalDict=${navalDict} creepsDict=${creepsDict} campaignDict=${campaignDict} bloodDict=${bloodDict} antiqueDict=${antiqueDict} relicLines=${relicDict.lines} beautyBagTypes=${beautyBagDict.types} artifactDict=${artifactDict} battles=${battles} initial=${state} initialStatus=${initialStatus} />`, root);
  } catch (err) {
    // A render error leaves the old App already unmounted, so its regionError can't show: report here.
    console.error(err);
    root.textContent = "";
    render(html`<p class="err">${`Lỗi hiển thị vùng ${region.toUpperCase()}: ${err.message}`}</p>`, root);
    throw err;
  }
  if (!switching) bindAccordionToggle(root);
  else root.dispatchEvent(new Event("toggle"));
}

const root = document.getElementById("app");
savedSetup().then((saved) => showRegion(root, ["gat", "ygg2"].includes(saved?.region) ? saved.region : "vn", saved)).catch((err) => {
  root.textContent = ""; // same placeholder quirk on the error path
  render(html`<p class="err">${`Lỗi tải trang: ${err.message}`}</p>`, root);
});
