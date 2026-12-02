// Hover popovers: floating card, shared hover state (useHoverPop), PopHover trigger and the
// star-skill summary used by skin / pet / trap / spell labels.
import { useState, useRef, useLayoutEffect, useEffect } from "preact/hooks";
import { html, label, plain, starsLabel } from "./core.js";

const POP_WIDTH = 320;
const POP_GAP = 8;

// Place a popover right of the anchor row (left of it when the right side has no room, so it never
// lands on top of its own trigger / dropdown list), clamped into the viewport (fixed coords, so
// overflow ancestors can't clip it).
const popAt = (target, setPop, content) => {
  const r = target.getBoundingClientRect();
  const room = window.innerWidth - POP_WIDTH - 12;
  const left = r.left - POP_GAP - POP_WIDTH - 2;
  const x = r.right + POP_GAP <= room || left < 8 ? Math.min(r.right + POP_GAP, room) : left;
  setPop({ x, y: Math.max(8, r.top), content });
};

// Floating card: the mouse can move into it to scroll a tall card and select its text (every hover
// popover — PopHover labels and SelectPop options — uses useHoverPop for that). tabIndex -1 lets a
// click inside take focus within the dropdown root, so SelectPop's focusout doesn't close the list.
// After layout it is lifted by its real height so a tall card (5 Dị Năng nodes) stays inside the
// viewport.
export function Popover({ x, y, onMouseEnter, onMouseLeave, onMouseDown, children }) {
  const ref = useRef(null);
  const [top, setTop] = useState(y);
  useLayoutEffect(() => {
    const height = ref.current?.offsetHeight ?? 0;
    setTop(Math.max(8, Math.min(y, window.innerHeight - height - 8)));
  }, [y, children]);
  // Triggers often sit inside a <label>: a click in the card would otherwise activate its control.
  const stopLabel = (e) => e.preventDefault();
  return html`
    <div class="popover" ref=${ref} tabIndex="-1" style=${{ left: `${x}px`, top: `${top}px` }}
      onClick=${stopLabel} onMouseDown=${onMouseDown} onMouseEnter=${onMouseEnter} onMouseLeave=${onMouseLeave}>
      ${children}
    </div>
  `;
}

// Grace period for crossing the gap between the trigger and its card.
const HIDE_DELAY = 250;

// Shared hover state for a trigger + its card. Leaving the trigger only schedules the hide, so the
// mouse can cross the gap; entering the card cancels it. A text-selection drag that leaves the
// card keeps it open until the mouse button is released. beforeHide runs right before a delayed
// hide unmounts the card.
export function useHoverPop(beforeHide) {
  const [pop, setPop] = useState(null);
  const timer = useRef(0);
  const hovered = useRef(false);
  const dragging = useRef(false);
  const cancel = () => clearTimeout(timer.current);
  useEffect(() => cancel, []);
  const close = () => { cancel(); hovered.current = false; setPop(null); };
  const scheduleHide = () => {
    cancel();
    timer.current = setTimeout(() => { beforeHide?.(); setPop(null); }, HIDE_DELAY);
  };
  const show = (target, content) => {
    hovered.current = true;
    cancel();
    popAt(target, setPop, content);
  };
  const enter = () => { hovered.current = true; cancel(); };
  const leave = () => {
    hovered.current = false;
    if (!dragging.current) scheduleHide();
  };
  const endDrag = () => {
    dragging.current = false;
    if (!hovered.current) scheduleHide();
  };
  const startDrag = () => {
    dragging.current = true;
    document.addEventListener("mouseup", endDrag, { once: true });
  };
  // own: the card tracks its own enter/leave (it isn't inside the hovered trigger element).
  const card = (own) => pop && html`
    <${Popover} x=${pop.x} y=${pop.y} onMouseEnter=${own ? enter : undefined} onMouseLeave=${own ? leave : undefined}
      onMouseDown=${startDrag}>
      ${pop.content}
    <//>
  `;
  return { pop, show, enter, leave, close, card };
}

// Hover popover on an arbitrary trigger element (skin labels, the Dị Năng (i) icon). The card is a
// DOM child of the wrapper, so moving onto it counts as still hovering the wrapper.
export function PopHover({ content, children }) {
  const hp = useHoverPop();
  const show = (e) => (hp.pop ? hp.enter() : hp.show(e.currentTarget, content));
  return html`
    <span class="pop-hover" onMouseEnter=${show} onMouseLeave=${hp.leave}>
      ${children}
      ${hp.card(false)}
    </span>
  `;
}

// Hover summary of an item's skill per star run (skins, đồ cổ, mount). The skill title sits on top
// when every run shares one skill name; otherwise each run is labelled. ✅ marks the run holding
// `star` (pass undefined when not owned). `empty` is shown for items without star skills.
export function starSkillsPop(item, star, empty = "Không có skill theo sao") {
  const runs = item.starSkills || [];
  if (!runs.length) return html`<div class="pop-title">${label(item)}</div><div class="note">${empty}</div>`;
  const shared = runs.every((s) => s.name === runs[0].name);
  const run = (s) => html`
    <div class="pop-line" key=${s.code}>
      <span class="hint">${s.stars.includes(star) ? "✅ " : ""}${starsLabel(s.stars)}</span>${shared ? null : label(s)}
      <div class="pop-desc">${plain(s.desc_vn)}</div>
    </div>
  `;
  return html`<div class="pop-title">${label(shared ? runs[0] : item)}</div>${runs.map(run)}`;
}

// Item name with a dotted underline that opens starSkillsPop on hover.
export function StarSkillsLabel({ item, star, empty }) {
  return html`<${PopHover} content=${starSkillsPop(item, star, empty)}><span class="pop-trigger">${label(item)}</span><//>`;
}
