// SelectPop: custom dropdown whose options can show a hover popover (native <option> can't).
import { useState, useRef, useLayoutEffect } from "preact/hooks";
import { html } from "./core.js";
import { useHoverPop } from "./popover.js";
import { clamp } from "../skin-rules.js";

// One row of the SelectPop listbox; popover content shows while hovered.
function PopOption({ opt, selected, active, onPick, onHover, onLeave }) {
  const [value, text, , disabled] = opt;
  // Keep focus on the trigger: a focusout (blur to body) must not close the list before the
  // option's click event lands. preventDefault on the click also cancels a wrapping <label>'s
  // activation behavior — it would forward this click to the trigger button and re-open the
  // just-closed list.
  const press = (e) => e.preventDefault();
  const pick = (e) => { e.preventDefault(); if (!disabled) onPick(value); };
  const hover = (e) => onHover(opt, e.currentTarget);
  const cls = `dd-opt${selected ? " selected" : ""}${active ? " active" : ""}${disabled ? " disabled" : ""}`;
  return html`
    <div class=${cls} role="option" aria-selected=${selected} aria-disabled=${!!disabled}
      onMouseDown=${press} onClick=${pick} onMouseEnter=${hover} onMouseLeave=${onLeave}>
      ${text}
    </div>
  `;
}

// Custom dropdown for options that need a hover popover (native <select> options can't). options:
// [value, text, popover?, disabled?, group?] — the popover element is optional per option; like
// Select, consecutive options with a group sit under one group header and disabled ones can't be picked. Commits like <select>:
// pick on click or Enter, closes on pick / outside click (focusout) / Escape; arrows move the
// keyboard cursor. Reused by the relic picker and the later hover tasks.
export function SelectPop({ options, value, onChange, ...attrs }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [up, setUp] = useState(false);
  const root = useRef(null);
  const list = useRef(null);
  // A click in the card focuses it; unmounting a focused card would fire focusout (→ close the whole
  // list), so hand focus back to the trigger button first.
  const keepFocus = () => {
    const card = root.current?.querySelector(".popover");
    if (card?.contains(document.activeElement)) root.current.querySelector("button")?.focus({ preventScroll: true });
  };
  const hp = useHoverPop(keepFocus);
  const reset = () => { setOpen(false); setActive(-1); hp.close(); setUp(false); };
  // Open upward when the list would run past the viewport bottom and there is more room above.
  useLayoutEffect(() => {
    if (!open || !list.current) return;
    const btn = root.current.getBoundingClientRect();
    const below = window.innerHeight - btn.bottom;
    setUp(list.current.offsetHeight + 8 > below && btn.top > below);
  }, [open]);
  // A fresh list starts at scrollTop 0, so a selected option deeper down opens out of sight (like
  // a native <select>, which scrolls to its selected option). Center the keyboard cursor — the
  // selected option on open — whenever it sits outside the visible rows.
  useLayoutEffect(() => {
    if (!open || !list.current) return;
    const box = list.current;
    const el = box.querySelector(".dd-opt.active") || box.querySelector(".dd-opt.selected");
    if (!el) return;
    const top = el.offsetTop;
    if (top >= box.scrollTop && top + el.offsetHeight <= box.scrollTop + box.clientHeight) return;
    box.scrollTop = Math.max(0, top - (box.clientHeight - el.offsetHeight) / 2);
  }, [open, active]);
  // Options without a card (e.g. "(trống)") just let the current one fade like a leave.
  const hover = (opt, target) => (opt[2] ? hp.show(target, opt[2]) : hp.leave());
  const pick = (key) => { reset(); if (key !== value) onChange(key); };
  const toggle = () => {
    if (open) reset();
    else { setOpen(true); setActive(Math.max(0, options.findIndex(([k]) => k === value))); }
  };
  // Next enabled option in direction dir; stays put at either end.
  const step = (a, dir) => {
    for (let i = a + dir; i >= 0 && i < options.length; i += dir) if (!options[i][3]) return i;
    return clamp(a, 0, options.length - 1);
  };
  const onKey = (e) => {
    if (e.key === "Escape") { reset(); return; }
    if (!open) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); }
      return;
    }
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => step(a, 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => step(a, -1)); }
    else if (e.key === "Enter") { e.preventDefault(); if (active >= 0 && !options[active][3]) pick(options[active][0]); }
  };
  // Clicking outside the dropdown (focus leaves it) closes; relatedTarget is null for body clicks.
  const blur = (e) => { if (!root.current?.contains(e.relatedTarget)) reset(); };
  const current = options.find(([k]) => k === value);
  return html`
    <span class="dd" ref=${root} onKeyDown=${onKey} onFocusOut=${blur}>
      <button type="button" ...${attrs} aria-haspopup="listbox" aria-expanded=${open} onClick=${toggle}>
        ${current ? current[1] : value}
        <span class="dd-caret" />
      </button>
      ${open && html`
        <div class=${up ? "dd-list up" : "dd-list"} ref=${list} role="listbox" onMouseLeave=${hp.leave}>
          ${options.map((opt, i) => html`
            ${opt[4] && opt[4] !== options[i - 1]?.[4] && html`<div class="dd-group" key=${`g-${opt[4]}`}>${opt[4]}</div>`}
            <${PopOption} key=${opt[0]} opt=${opt} selected=${opt[0] === value} active=${i === active}
              onPick=${pick} onHover=${hover} onLeave=${hp.leave} />`)}
        </div>
      `}
      ${open && hp.card(true)}
    </span>
  `;
}
