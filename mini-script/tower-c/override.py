"""TowerGame score override (branch C, bbb-6k5.2). THROWAWAY PROFILES ONLY (e.g. .tmp/p535).

While this window is open, every TowerGame round that ends below --target is reported as
--target: TowerGame.addFailedCount (the one place the client sends {id:2, score}) is wrapped
so that, right before the game's own code encodes and sends the score, successCount is set to
--target. If the round was shorter than target * --sec-per-floor, the send is held back until
it is not (the game freezes meanwhile, then the result popup shows as usual). Rounds that
reach --target on their own are left untouched. No packet is built by this script.

  --play manual   you play by hand (default); close the browser window to stop
  --play cv       the OpenCV bot (tower-cv/tower_cv.py) plays --games rounds; its options apply

uv run python mini-script/tower-c/override.py --profile .tmp/p535 --target 200 --sec-per-floor 1
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol, TypedDict, cast

from playwright.sync_api import Error as PwError
from playwright.sync_api import Frame, sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tower-cv'))
import tower_cv


class BindingSource(TypedDict):
    frame: Frame


class EventData(TypedDict):
    msg: str
    obj: object


class Event(TypedDict):
    kind: str
    t: int
    data: EventData


class Args(tower_cv.Args, Protocol):
    target: int
    sec_per_floor: float
    play: str


ROOT, VN_TZ = tower_cv.ROOT, tower_cv.VN_TZ
FORBIDDEN = {'pdd', 'pmain'}  # real accounts: never

OVERRIDE_JS = r"""
(() => {
  if (window.__ovr) return;
  const T = __require('TowerGameModule').TowerGame, C = __require('TowerGameConst').TowerGameConst;
  const cfg = window.__ovrCfg;
  const report = (msg, obj) => { try { window.__recordBattle(JSON.stringify({ kind: 'ovr', t: Date.now(), data: { msg, obj } })).catch(() => {}); } catch {} };
  // Status banner, always on while the override is installed, so it is clear what state the
  // round is in (the board is frozen on purpose while a send is held back).
  const banner = document.createElement('div');
  banner.style.cssText = 'position:fixed;top:8px;left:50%;transform:translateX(-50%);z-index:99999;'
    + 'background:rgba(0,0,0,.8);color:#ffd84d;font:bold 15px sans-serif;padding:6px 12px;'
    + 'border-radius:6px;pointer-events:none;white-space:nowrap';
  document.body.appendChild(banner);
  const minS = Math.round(cfg.target * cfg.spf);
  let was = false, startAt = 0, sendAt = 0;
  setInterval(() => {
    const s = !!(T.Ins && T.Ins.getVariable(C.gameStartNow));
    if (s && !was) { startAt = performance.now(); report('start', {}); }   // round start
    was = s;
    const now = performance.now();
    banner.textContent = sendAt
      ? `Override: holding round, sending score ${cfg.target} in ${Math.ceil(Math.max(0, sendAt - now) / 1000)}s - do not reload or close`
      : s ? `Override ON (target ${cfg.target}, min ${minS}s) - round ${Math.floor((now - startAt) / 1000)}s`
          : `Override ON (target ${cfg.target}, min ${minS}s) - waiting for a round`;
  }, 200);
  const orig = T.prototype.addFailedCount;
  T.prototype.addFailedCount = function () {
    const real = this.getVariable(C.successCount);
    if (this.__ovrPending) return;                       // send already scheduled
    if (!this.getVariable(C.gameStartNow) || real >= cfg.target) {
      report('pass', { real });
      return orig.apply(this, arguments);
    }
    const elapsed = performance.now() - (startAt || performance.now());
    const wait = Math.max(0, cfg.target * cfg.spf * 1000 - elapsed);
    report('override', { real, target: cfg.target, elapsedMs: Math.round(elapsed), waitMs: Math.round(wait) });
    const send = () => {
      sendAt = 0;
      this.__ovrPending = false;
      this.setVariable(C.gameStartNow, true);              // orig flips it off itself
      this.setVariable(C.successCount, cfg.target);
      orig.apply(this, arguments);
    };
    if (wait <= 0) return send();
    this.__ovrPending = true;
    this.setVariable(C.gameStartNow, false);               // freeze the board while waiting
    sendAt = performance.now() + wait;
    setTimeout(send, wait);
  };
  window.__ovr = true;
  report('installed', cfg);
})();
"""


def main() -> None:
    p = tower_cv.build_parser()
    p.description = __doc__
    _ = p.add_argument('--target', type=int, required=True, help='score reported for rounds that end below it')
    _ = p.add_argument('--sec-per-floor', type=float, default=1.0,
                   help='minimum round length = target * this; the send waits until then')
    _ = p.add_argument('--play', choices=['manual', 'cv'], default='manual')
    args = cast(Args, cast(object, p.parse_args()))
    if args.profile.name in FORBIDDEN:
        p.error(f'{args.profile.name} is a real account; override runs on throwaway profiles only')

    out = ROOT / '.tmp/minigame' / f'tower-ovr-{args.profile.name}-{datetime.now(VN_TZ):%Y%m%d-%H%M%S}'
    out.mkdir(parents=True)
    hook = (ROOT / 'mini-script/capture/battle-hook.js').read_text()
    t0 = time.time()

    def log(*parts: object) -> None:
        print(f'[{time.time() - t0:7.1f}]', *parts, flush=True)

    def private_open(path: str, flags: int) -> int:
        return os.open(path, flags, 0o600)

    with open(out / 'events.jsonl', 'x', buffering=1, encoding='utf-8',
              opener=private_open) as output, sync_playwright() as pw:
        def record(source: BindingSource, payload: str) -> None:
            if not source['frame'].url.startswith(args.url):
                return
            event = cast(Event, json.loads(payload))
            _ = output.write(json.dumps(event, ensure_ascii=False) + '\n')
            msg = event['data'].get('msg') or ''
            if event['kind'] == 'ovr':
                log('OVR', msg, json.dumps(event['data'].get('obj'), ensure_ascii=False))
            elif event['kind'] == 'sock' and 'CommonOperation' in msg:
                log('SOCK', msg[:40].strip(), json.dumps(event['data'].get('obj'), ensure_ascii=False)[:300])

        ctx = pw.chromium.launch_persistent_context(
            str(args.profile.resolve()), channel='chrome', headless=False,
            ignore_default_args=['--enable-automation'],
            viewport=tower_cv.VIEW if args.play == 'cv' else None,
            no_viewport=args.play != 'cv')
        _ = cast(Callable[[str, Callable[[BindingSource, str], None]], object], ctx.expose_binding)('__recordBattle', record)
        _ = ctx.add_init_script(f'window.__ovrCfg = {json.dumps({"target": args.target, "spf": args.sec_per_floor})};')
        _ = ctx.add_init_script('setInterval(() => { try { ' + hook + ' } catch {} }, 150)')
        _ = ctx.add_init_script('setInterval(() => { try { ' + OVERRIDE_JS + ' } catch {} }, 500)')
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _ = page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()
        log(f'READY {out} - target {args.target}, min round {args.target * args.sec_per_floor:.0f}s, play {args.play}')

        try:
            if args.play == 'cv':
                r = tower_cv.Runner(page, out, args)
                scores = [r.play_one(i + 1) for i in range(args.games)]
                log(f'DONE cv rounds (bot-seen floors) {scores}')
                ctx.close()
            else:
                # Keep a fresh screenshot (with the status banner) for checking from outside.
                while not page.is_closed():
                    _ = page.screenshot(path=str(out / 'latest.png'))
                    page.wait_for_timeout(3000)
        except PwError:
            pass
        log('CLOSED')


if __name__ == '__main__':
    main()
