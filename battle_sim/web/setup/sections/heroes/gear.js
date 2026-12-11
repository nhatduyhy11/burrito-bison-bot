// Hero gear pickers: Thánh Khí (relic line, star, purification) and Dị Vật (beauty bag suit + gold).
import { html, label, optionText, COLOR_LABEL, Select, SelectPop, PopHover, plain, starsLabel } from "../../ui/index.js";
import { resolveRelic } from "../../../rules/relics.js";
import { resolveBeautyBag } from "../../../rules/beauty-bags.js";

// Hover summary for a relic line: the line skill's title, the gold/colorful purification skills
// ("2 mốc thanh tẩy"), a divider, then every star run of the line skill. With a resolved selection,
// ✅ marks the chosen purification tier and star run.
function relicPop(line, selected) {
  const mark = (on) => (on ? "✅ " : "");
  const star = (s) => html`
    <div class="pop-line" key=${s.code}>
      <span class="hint">${mark(s === selected?.starSkill)}${starsLabel(s.stars)}</span>
      <div class="pop-desc">${plain(s.desc_vn)}</div>
    </div>
  `;
  const pur = (p) => html`
    <div class="pop-line" key=${p.fixedSkill.code}>
      <span class="hint">${mark(p === selected?.tier)}Thanh tẩy ${COLOR_LABEL[p.color]}</span> ${label(p.fixedSkill)}
      <div class="pop-desc">${plain(p.fixedSkill.desc_vn)}</div>
    </div>
  `;
  const purs = line.purifications.filter((p) => p.fixedSkill);
  const title = line.starSkills[0];
  return html`
    <div class="relic-pop">
      ${title && html`<div class="pop-title">${label(title)}</div>`}
      ${purs.map(pur)}
      ${purs.length && line.starSkills.length ? html`<hr class="pop-divider" />` : null}
      ${line.starSkills.map(star)}
    </div>
  `;
}

export function RelicPicker({ selection, lines, edit }) {
  const selected = selection ? resolveRelic(selection, lines) : null;
  const options = [
    ["", "Không có Thánh Khí"],
    ["capture", "Theo capture"],
    ...Object.entries(lines).map(([key, line]) => [key, optionText(line), relicPop(line)]),
  ];
  const stars = selected ? Array.from({ length: selected.tier.maxStar + 1 }, (_, star) => [String(star), String(star)]) : [];
  const levels = [["0", "0 · Đỏ"], ["1", "1 · Vàng"], ["2", "2 · 7 màu"]];
  const choose = (name) => edit((h) => {
    if (name === "capture") h.relic = undefined;
    else h.relic = name ? { name, star: 10, purification: 2 } : null;
  });
  const setStar = (value) => edit((h) => (h.relic.star = Number(value)));
  const setPurification = (value) => edit((h) => (h.relic.purification = Number(value)));
  return html`
    <div class="row">
      ${selected
        ? html`<${PopHover} content=${relicPop(lines[selection.name], selected)}><label class="pop-trigger">Thánh Khí</label><//>`
        : html`<label>Thánh Khí</label>`}
      <${SelectPop} aria-label="Thánh Khí" options=${options}
        value=${selection === undefined ? "capture" : selection?.name ?? ""} onChange=${choose} />
      ${selected && html`
        <label>Sao <${Select} aria-label="Sao" options=${stars} value=${String(selected.star)} onChange=${setStar} /></label>
        <label>Thanh tẩy
          <${Select} aria-label="Thanh tẩy" options=${levels} value=${String(selected.purification)} onChange=${setPurification} />
        </label>
      `}
    </div>
  `;
}

// Hover summary for one Dị Vật type: the suit's star runs, a divider, then the gold item's. With a
// resolved selection, ✅ marks the suit run and the gold run in effect (gold counts up to the suit star).
function beautyBagPop(entry, selected) {
  const run = (s, on) => html`
    <div class="pop-line" key=${s.code}>
      <span class="hint">${on ? "✅ " : ""}${starsLabel(s.stars)}</span>
      <div class="pop-desc">${plain(s.desc_vn)}</div>
    </div>
  `;
  return html`
    <div class="relic-pop">
      <div class="pop-title">${label(entry)} · ${label(entry.suit.starSkills[0])}</div>
      <div class="hint">Bộ 4 món</div>
      ${entry.suit.starSkills.map((s) => run(s, s === selected?.suitSkill))}
      <hr class="pop-divider" />
      <div class="hint">Món vàng · cần bộ cùng hệ, mỗi mốc cần sao bộ ≥ mốc</div>
      ${entry.gold.starSkills.map((s) => run(s, s === selected?.goldSkill))}
    </div>
  `;
}

// Dị Vật: one suit type with its star, plus the gold item star (0 = not worn). Only the index-0
// skills change in battle; the suit/gold attrs stay as captured (server-merged).
export function BeautyBagPicker({ selection, types, edit }) {
  if (!types) return null;
  const selected = selection ? resolveBeautyBag(selection, types) : null;
  const options = [
    ["capture", "Theo capture"],
    ["", "Không đeo Dị Vật"],
    ...Object.entries(types).map(([key, entry]) => [key, optionText(entry), beautyBagPop(entry)]),
  ];
  const range = (from, to, zero) => Array.from({ length: to - from + 1 }, (_, i) => {
    const n = from + i;
    return [String(n), n === 0 && zero ? zero : String(n)];
  });
  const choose = (key) => edit((h) => {
    if (key === "capture") h.beautyBag = undefined;
    else if (!key) h.beautyBag = null;
    else {
      const { suit, gold } = types[key];
      h.beautyBag = { type: key, star: Math.min(h.beautyBag?.star ?? 15, suit.maxStar), gold: Math.min(h.beautyBag?.gold ?? 10, gold.maxStar) };
    }
  });
  const setStar = (value) => edit((h) => (h.beautyBag.star = Number(value)));
  const setGold = (value) => edit((h) => (h.beautyBag.gold = Number(value)));
  return html`
    <div class="row">
      ${selected
        ? html`<${PopHover} content=${beautyBagPop(selected.entry, selected)}><label class="pop-trigger">Dị Vật</label><//>`
        : html`<label>Dị Vật</label>`}
      <${SelectPop} aria-label="Dị Vật" options=${options}
        value=${selection === undefined ? "capture" : selection?.type ?? ""} onChange=${choose} />
      ${selected && html`
        <label>Sao bộ <${Select} aria-label="Sao bộ Dị Vật" options=${range(1, selected.entry.suit.maxStar)}
          value=${String(selected.star)} onChange=${setStar} /></label>
        <label>Món vàng <${Select} aria-label="Sao món vàng Dị Vật" options=${range(0, selected.entry.gold.maxStar, "Không")}
          value=${String(selected.gold)} onChange=${setGold} /></label>
        ${selected.gold > selected.star && html`<span class="note">${`vàng tính tới sao ${selected.star}`}</span>`}
      `}
    </div>
  `;
}
