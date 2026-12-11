// Hero skin table (owned / star / slot per skin) and the Dị Năng skill-node picker.
import { html, label, optionText, colorTag, NumberInput, Checkbox, Select, PopHover, StarSkillsLabel, plain } from "../../ui/index.js";
import { HERO_SLOTS, heroForced, heroSlotForced, heroSlotKind } from "../../skin-rules.js";
import { JOKER_SUMMON } from "../../../rules/hero-lineup.js";
import { headerRow, requiresNote, without } from "../shared.js";

const HEADERS = ["Skin", "Màu", "Sở hữu", "Sao", "Slot"];

// Hover summary for the Dị Năng skill nodes in chapter order. Each node shows the text the game
// itself displays (showInfo = AvatarUpGradeLO.ShowSkillCode, an upgrade summary like
// "Công Thường【skill được nâng】…" — the game labels all of them "Bị động"), then "→" the granted
// battle skill's full effect (skillInfo), then what it replaces and the break-through gate.
// ✅ marks open nodes.
function avatarPop(nodes, level) {
  const node = (n, i) => {
    const prev = nodes.findIndex((m) => m.skill === n.replaces);
    const replaces = prev >= 0 ? `nâng cấp mốc ${prev + 1}` : n.replacesInfo && html`thay ${label(n.replacesInfo)}`;
    const desc = plain((n.showInfo ?? n.skillInfo)?.desc_vn);
    return html`
      <div class="pop-line" key=${n.skill}>
        <span class="hint">${i < level ? "✅ " : ""}Mốc ${i + 1}</span> ${label(n.showInfo ?? n.skillInfo)}
        <div class="pop-desc">${desc}</div>
        ${n.showInfo && html`<div class="pop-desc">→ ${label(n.skillInfo)}: ${plain(n.skillInfo?.desc_vn)}</div>`}
        ${(replaces || n.minBreakThrough) && html`
          <div class="hint">${replaces}${replaces && n.minBreakThrough ? " · " : ""}${n.minBreakThrough ? `cần đột phá ≥ ${n.minBreakThrough}` : ""}</div>`}
      </div>
    `;
  };
  return html`
    <div class="avatar-pop">
      <div class="pop-title">Dị Năng · ${nodes.length} mốc skill</div>
      ${nodes.map(node)}
    </div>
  `;
}

// Dị Năng level N = skill nodes 1..N open (opening a node opens every lower one); "Tùy chỉnh" starts
// it at 5. Attribute nodes are not modelled.
export function AvatarPicker({ hero, nodes, edit }) {
  const setLevel = (v) => edit((h) => (h.avatar = v));
  return html`
    <div class="row">
      <${PopHover} content=${avatarPop(nodes, hero.avatar ?? Math.min(5, nodes.length))}><label class="pop-trigger">Dị Năng (node skill)</label><//>
      <${NumberInput} value=${hero.avatar ?? Math.min(5, nodes.length)} min=${0} max=${nodes.length} onChange=${setLevel} />
      <span class="note">${` /${nodes.length}`}</span>
    </div>
  `;
}

export function HeroSkinTable({ hero, skins, edit }) {
  const forced = heroForced(hero, skins);
  const slotForced = heroSlotForced(hero, skins);
  const count = (kind) => hero.slots.filter((key) => heroSlotKind(skins[key]) === kind).length;
  const wornOptions = [["", "model gốc"], ...Object.entries(skins).map(([key, skin]) => [key, optionText(skin)])];
  const setWorn = (v) => edit((h) => (h.worn = v || null));
  const slotNote = `Slot: ${count("normal")}/${HERO_SLOTS.normal} thường, ${count("colorful")}/${HERO_SLOTS.colorful} 7 màu`;
  const rows = Object.entries(skins).map(([key, skin]) => {
    const kind = heroSlotKind(skin);
    const slotted = hero.slots.includes(key);
    return html`
      <${HeroSkinRow}
        key=${key}
        skinKey=${key}
        skin=${skin}
        skins=${skins}
        state=${hero.skins[key]}
        forcedStar=${forced[key]}
        slotted=${slotted}
        slotLocked=${slotForced.has(key)}
        slotFull=${!slotted && count(kind) >= HERO_SLOTS[kind]}
        edit=${edit}
      />
    `;
  });
  return html`
    <div>
      <div class="row">
        <label class="skin-picker">Đang mặc <${Select} options=${wornOptions} value=${hero.worn || ""} onChange=${setWorn} /></label>
        <span class="note">${slotNote}</span>
      </div>
      <div class="table-scroll">
        <table>
          <tbody>
            ${headerRow(HEADERS)}
            ${rows}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function HeroSkinRow({ skinKey: key, skin, skins, state, forcedStar, slotted, slotLocked, slotFull, edit }) {
  const isForced = forcedStar !== undefined;
  const setOwned = (on) =>
    edit((h) => {
      h.skins[key].owned = on;
      if (!on) h.slots = without(h.slots, key);
    });
  const setStar = (v) => edit((h) => (h.skins[key].star = v));
  const setSlotted = (on) =>
    edit((h) => {
      if (on) h.skins[key].owned = true;
      h.slots = on ? [...h.slots, key] : without(h.slots, key);
    });
  const ownedTitle = isForced ? "Bắt buộc (đang mặc hoặc skin 7 màu yêu cầu)" : null;
  const slotTitle = slotLocked ? "Bắt buộc: skin 7 màu trong slot cần skin này" : null;
  return html`
    <tr>
      <td class="name">
        <${StarSkillsLabel} item=${skin} star=${state.owned ? state.star : undefined} />${requiresNote(skin, skins)}
        ${key === JOKER_SUMMON.skin && html`<div class="note">${JOKER_SUMMON.skillName} · Triệu hồi Joker</div>`}
      </td>
      <td>${colorTag(skin.color)}</td>
      <td><${Checkbox} checked=${state.owned} disabled=${isForced} title=${ownedTitle} onChange=${setOwned} /></td>
      <td>
        <${NumberInput}
          value=${state.star}
          min=${forcedStar || 1}
          max=${skin.maxStar}
          disabled=${!state.owned}
          onChange=${setStar}
        /><span class="note">${` /${skin.maxStar}`}</span>
      </td>
      <td>
        <${Checkbox}
          checked=${slotted}
          disabled=${slotLocked || slotFull}
          title=${slotTitle}
          onChange=${setSlotted}
        />
      </td>
    </tr>
  `;
}
