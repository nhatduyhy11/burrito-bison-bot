// One hero slot card: hero picker + "Tùy chỉnh" (off keeps every captured field; on unlocks the
// skin table, Dị Năng, Thánh Khí, Dị Vật and Thần Khí). Used by the normal lineup (heroes.js) and the
// Đêm Đỏ teams (blood-teams.js).
import { html, label, Checkbox, Select } from "../../ui/index.js";
import { heroSkins, newHero, stashValue, takeStashed } from "../../profile/state.js";
import { nameOptions } from "../shared.js";
import { ArtifactBody } from "../artifact.js";
import { AvatarPicker, HeroSkinTable } from "./skins.js";
import { RelicPicker, BeautyBagPicker } from "./gear.js";

// group = state list the card edits ("heroes" or Đêm Đỏ "guestHeroes"); slot = shown label;
// chosen = names taken elsewhere in the lineup (disabled in the picker).
export function HeroCard({ ctx, hero, index, summoned = false, group = "heroes", slot = `#${index + 1}`, chosen }) {
  const { state, dict, artifactDict, update, capturedHeroArtifact, region } = ctx;
  const skins = heroSkins(dict, hero.name);
  const hasSkins = Object.keys(skins).length > 0;
  const nodes = dict.heroes[hero.name]?.avatarNodes || [];
  const heroCode = dict.heroes[hero.name]?.code;
  const pool = artifactDict.heroes[heroCode]?.pool;
  const options = [["", "— Chọn hero —"], ...nameOptions(dict, "heroes", chosen ?? state.heroes.map((h) => h.name), hero.name)];
  const edit = (fn) => update((s) => void fn(summoned ? s.summonedJoker : s[group][index]));
  const editSkin = (fn) => edit((h) => { h.skinOverride = true; fn(h); });
  const setName = (v) => update((s) => void (s[group][index] = newHero(v)));
  // "Tùy chỉnh" also owns the Thần Khí: tick fills it from the capture (Teams slots only — the
  // summoned Joker has none), untick returns to "theo capture". Untick parks the typed relic,
  // beauty bag, Thần Khí and Dị Năng in the session stash; re-tick restores them (an untouched
  // Thần Khí still refills from the capture). Keyed by hero name too — switching the slot's hero
  // must not restore the previous hero's parked values.
  const customKey = `custom:${region}:${summoned ? "joker" : `${group}:${index}`}:${hero.name}`;
  const setCustom = async (on) => {
    const artifact = on && !summoned && pool
      ? (await capturedHeroArtifact(heroCode)) ?? { quality: 4, stage: 1, slots: [] }
      : undefined;
    edit((h) => {
      if (on) {
        h.custom = true;
        h.skinOverride = true;
        const parked = takeStashed(customKey);
        if (parked) Object.assign(h, parked);
        if (pool && !summoned && h.artifact === undefined) h.artifact = artifact;
      } else {
        h.custom = false;
        h.skinOverride = false;
        stashValue(customKey, { relic: h.relic, beautyBag: h.beautyBag, artifact: h.artifact, avatar: h.avatar });
        h.relic = undefined;
        h.beautyBag = undefined;
        h.artifact = undefined;
      }
    });
  };
  const custom = html`<label><${Checkbox} checked=${hero.custom} onChange=${setCustom} />Tùy chỉnh</label>`;
  const avatar = hero.custom && nodes.length ? html`<${AvatarPicker} hero=${hero} nodes=${nodes} edit=${editSkin} />` : null;
  const table = hero.custom && hasSkins ? html`<${HeroSkinTable} hero=${hero} skins=${skins} edit=${editSkin} />` : null;
  const artifact = !summoned && hero.custom && pool
    ? html`<div class="subsection"><${ArtifactBody} artifact=${hero.artifact} heroCode=${heroCode} heroDict=${dict.heroes[hero.name]} pool=${pool} artifactDict=${artifactDict} edit=${edit} /></div>`
    : null;
  return html`
    <div class="card">
      <div class="row">
        <strong>${slot}</strong>
        ${summoned
          ? html`<span>${label(dict.heroes[hero.name])}</span><span class="note">Hỗ trợ · Ra sân cùng Pháo Loli</span>`
          : html`<${Select} aria-label=${`Hero ${group === "heroes" ? "" : "Guest "}slot ${index + 1}`} options=${options} value=${hero.name} onChange=${setName} />`}
        ${custom}
      </div>
      ${hero.name && hero.custom && html`<${RelicPicker} selection=${hero.relic} lines=${ctx.relicLines} edit=${edit} />`}
      ${hero.name && hero.custom && html`<${BeautyBagPicker} selection=${hero.beautyBag} types=${ctx.beautyBagTypes} edit=${edit} />`}
      ${hero.name && !hero.custom && html`<div class="note">Theo capture: chỉ số, skill, skin, Dị Năng, Thánh Khí, Dị Vật và Thần Khí.</div>`}
      ${avatar}
      ${table}
      ${artifact}
    </div>
  `;
}
