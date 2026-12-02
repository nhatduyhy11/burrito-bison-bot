"""Passive mini-game capture: the user plays by hand; nothing is automated or sent.

Records, under .tmp/minigame/<profile>-<stamp>/:
  events.jsonl  decoded lobby messages (battle-hook), pointer input on the canvas,
                and the set of custom cc components active on screen whenever it changes
  frames/       JPEG frames (~4 fps, identical frames skipped) to see how the game plays

uv run python mini-script/capture/minigame.py --profile .tmp/pdd
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Protocol, TypedDict, cast

from playwright.sync_api import Error as PwError
from playwright.sync_api import Frame, sync_playwright


class BindingSource(TypedDict):
    frame: Frame


class EventData(TypedDict):
    msg: str
    obj: object


class Event(TypedDict):
    kind: str
    t: int
    data: EventData


class Args(Protocol):
    profile: Path
    url: str
    fps: float

ROOT = Path(__file__).resolve().parents[2]
VN_TZ = timezone(timedelta(hours=7))

# Pointer input + on-screen component classes. Observation only.
WATCH_JS = r"""
(() => {
  if (window.__miniWatch) return;
  window.__miniWatch = true;
  const send = (kind, msg, obj) => { try { window.__recordBattle(JSON.stringify({ kind, t: Date.now(), data: { msg, obj } })).catch(() => {}); } catch {} };
  let lastMove = 0, down = false;
  const pt = (e, type) => {
    const c = document.querySelector('canvas'); if (!c) return;
    const r = c.getBoundingClientRect();
    send('input', type, { x: +((e.clientX - r.left) / r.width).toFixed(4), y: +((e.clientY - r.top) / r.height).toFixed(4), w: r.width, h: r.height });
  };
  addEventListener('pointerdown', e => { down = true; pt(e, 'down'); }, true);
  addEventListener('pointerup', e => { down = false; pt(e, 'up'); }, true);
  addEventListener('pointermove', e => { if (down && Date.now() - lastMove > 50) { lastMove = Date.now(); pt(e, 'drag'); } }, true);
  let last = '';
  setInterval(() => {
    try {
      const scene = window.cc?.director?.getScene(); if (!scene) return;
      const names = new Set();
      const walk = (n, d) => {
        if (!n.activeInHierarchy || d > 40) return;
        for (const c of n._components || []) {
          const k = c.constructor?.name || window.cc.js.getClassName(c);
          if (k && !/^cc\.|^sp\.|^dragonBones|^Component$/.test(k)) names.add(k + ':' + n.name);
        }
        for (const ch of n.children) walk(ch, d + 1);
      };
      walk(scene, 0);
      const key = [...names].sort().join('|');
      if (key !== last) { last = key; send('ui', 'components', [...names].sort()); }
    } catch {}
  }, 1000);
})();
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument('--profile', required=True, type=Path)
    _ = parser.add_argument('--url', default='https://hauntedroomvnh5.joynetgame.com/')
    _ = parser.add_argument('--fps', type=float, default=4)
    args = cast(Args, cast(object, parser.parse_args()))
    stamp = datetime.now(VN_TZ).strftime('%Y%m%d-%H%M%S')
    out = ROOT / '.tmp/minigame' / f'{args.profile.name}-{stamp}'
    frames = out / 'frames'
    frames.mkdir(parents=True)
    hook = Path(__file__).with_name('battle-hook.js').read_text()

    def private_open(path: str, flags: int) -> int:
        return os.open(path, flags, 0o600)

    with open(out / 'events.jsonl', 'x', buffering=1, encoding='utf-8', opener=private_open) as output, \
            sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            str(args.profile.resolve()), channel='chrome', headless=False,
            no_viewport=True, ignore_default_args=['--enable-automation'],
        )
        t0 = time.time()

        def record(source: BindingSource, payload: str) -> None:
            if not source['frame'].url.startswith(args.url):
                return
            event = cast(Event, json.loads(payload))
            _ = event.setdefault('t', int(time.time() * 1000))
            _ = output.write(json.dumps(event, ensure_ascii=False) + '\n')
            msg = event['data']['msg']
            if event['kind'] == 'ui':
                custom = sorted({c.split(':')[0] for c in cast(list[str], event['data']['obj'])})
                print(f'[{time.time() - t0:7.1f}] UI {", ".join(custom)[:300]}', flush=True)
            elif event['kind'] == 'sock':
                print(f'[{time.time() - t0:7.1f}] SOCK {msg[:120]}', flush=True)

        _ = cast(Callable[[str, Callable[[BindingSource, str], None]], object], context.expose_binding)('__recordBattle', record)
        _ = context.add_init_script('setInterval(() => { try { ' + hook + ' } catch {} }, 150)')
        _ = context.add_init_script('setInterval(() => { try { ' + WATCH_JS + ' } catch {} }, 500)')
        page = context.pages[0] if context.pages else context.new_page()
        _ = page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()
        print(f'READY {out}', flush=True)

        prev, n = None, 0
        period = 1 / args.fps
        try:
            while True:
                tick = time.time()
                img = page.screenshot(type='jpeg', quality=60, animations='allow', caret='initial')
                digest = hashlib.md5(img).digest()
                if digest != prev:
                    prev = digest
                    n += 1
                    _ = (frames / f'{int(tick * 1000)}.jpg').write_bytes(img)
                page.wait_for_timeout(max(0, int((period - (time.time() - tick)) * 1000)))
        except PwError:
            pass
        print(f'CLOSED {n} frames -> {out}', flush=True)


if __name__ == '__main__':
    main()
