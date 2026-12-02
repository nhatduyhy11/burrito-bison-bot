"""TowerGame branch B: read runtime state, plan releases, use real mouse clicks.

Navigates the current event; start/result buttons are located in the Cocos scene.
No screenshots, vision dependencies, game patches, or hand-built score packets.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

# Evaluated afresh: no globals installed and no game methods with side effects called.
SNAPSHOT = r"""() => {
  if (!window.cc || !window.__require || !cc.director.getScene()) return null;
  const nodes = [];
  const walk = n => { if (!n.activeInHierarchy || !n.opacity) return;
    nodes.push(n); n.children.forEach(walk); };
  walk(cc.director.getScene());
  const screen = n => {
    if (!n || !n.activeInHierarchy) return null;
    const w = n.convertToWorldSpaceAR(cc.v2(0, 0));
    const canvas = document.querySelector('canvas'), rect = canvas.getBoundingClientRect();
    const size = cc.view.getCanvasSize(), vp = cc.view.getViewportRect();
    return {x: rect.left + (w.x * cc.view.getScaleX() + vp.x) * rect.width / size.width,
            y: rect.bottom - (w.y * cc.view.getScaleY() + vp.y) * rect.height / size.height};
  };
  const under = (root, name) => nodes.find(n => n.name === name && (n === root || n.isChildOf(root)));
  const result = nodes.find(n => n.name === 'battle_view_result_activity');
  const view = nodes.find(n => /^ActViewTowerGame(?:_|$)/.test(n.name));
  const close = result && screen(under(result, 'node_close'));
  if (!view) {
    const popup = nodes.find(n => /^(hangupOfflineRewardView|gameplayPreView_\d+)$/.test(n.name));
    const event = nodes.find(n => n.name === 'actView1021');
    const label = nodes.find(n => n.name === 'lb_topAct_name' &&
      (n.getComponent(cc.Label) || {}).string === 'Kết Nối Ước Mơ');
    const nav = popup ? screen(under(popup, 'btn_close')) :
      event ? screen(under(event, 'node_build2')) : label ? screen(label.parent) : null;
    return {now: performance.now(), close, nav};
  }
  const t = __require('TowerGameModule').TowerGame.Ins;
  const c = __require('TowerGameConst').TowerGameConst;
  const v = key => t.getVariable(c[key]); // never supply getVariable's mutating default
  const b = t.getInstance('block_' + v('blockCount'));
  const bc = b && b.getComponent(__require('BlockComp').BlockComp);
  let sum = 0; t.blockDropXStore.forEach(x => { sum += x; });
  return {now: performance.now(), close,
    start: screen(under(view, 'btn_start')),
    tap: screen(under(view, 'evn')), code: t.code,
    started: !!v('gameStartNow'), failed: v('failedCount'), n: v('successCount'),
    id: v('blockCount'), swing: !!bc && bc.blockStatus === c.SWING,
    normal: t.getHookStatus() === c.hookNormal, status: bc && bc.blockStatus,
    angle: v('initialAngle'), rope: v('ropeHeight'), hx: v('hookInstanceX'), hy: v('hookInstanceY'),
    w: v('blockWidth'), h: v('blockHeight'), height: v('EvnHeight'),
    bx: b && b.x, by: b && b.y, lx: t.lineNode && t.lineNode.x, ly: t.lineNode && t.lineNode.y,
    sum, bias: t.blockOffsetX, fps: t.fpsCount,
    frameMs: cc.director.getDeltaTime() * 1000,
    moving: ['moveDownMovement','blockMoveMovement','lineMoveMovement'].some(k => t.checkTimeMovement(c[k]))};
}"""


def swing(s: dict, at: float) -> float:
    return -s['hx'] - s['rope'] * math.sin(s['angle'] * math.sin(at / 400))


def drift(s: dict, until: float) -> float:
    """Discrete per-frame cos sum, rather than assuming the sway uses dt."""
    if s['n'] < 5:
        return 0.0
    dt = s['frameMs']
    frames = max(0, round((until - s['now']) / dt))
    if not frames:
        return 0.0
    step = dt / 200
    return (.004 * s['bias'] * math.sin(frames * step / 2) / math.sin(step / 2)
            * math.cos(s['now'] / 200 + (frames + 1) * step / 2))


def prediction(s: dict, at: float) -> tuple[float, float, float]:
    x = swing(s, at)
    theta = s['angle'] * math.sin(at / 400)
    y = s['hy'] - s['rope'] * math.cos(theta) + 10
    # BEFORE_DROP consumes one frame; collision is checked before updating y.
    ay = .0003 * s['height'] / s['fps']
    fall = math.sqrt(2 * max(0, y - s['h'] - s['ly']) / ay) + 2 * s['frameMs']
    line = s['lx'] + drift(s, at + fall)
    # Correct the actual release-position sum; don't sum already drifting blocks.
    target = max(line - .30 * s['w'], min(line + .30 * s['w'], -s['sum']))
    reach = s['rope'] * abs(math.sin(s['angle'])) * .98
    target = max(-s['hx'] - reach, min(-s['hx'] + reach, target))
    return x - target, line, fall


def plan(s: dict, lead: float = 0) -> dict:
    """Earliest root of the bias-corrected target, within one swing period."""
    for key in ('angle', 'rope', 'hx', 'hy', 'w', 'h', 'height', 'lx', 'ly',
                'sum', 'bias', 'fps', 'frameMs', 'now', 'n'):
        if not isinstance(s.get(key), (int, float)) or not math.isfinite(s[key]):
            raise ValueError(f'Invalid runtime field: {key}')
    if not 15 <= s['fps'] <= 250 or not 4 <= s['frameMs'] <= 70 or s['w'] <= 0:
        raise ValueError('Unstable FPS or invalid geometry; refusing to tap')
    start = s['now'] + max(20, lead + 12)
    a, fa = start, prediction(s, start)[0]
    for i in range(1, 652):
        b = start + i * 4
        fb = prediction(s, b)[0]
        if fa * fb <= 0:
            lo, hi = a, b
            for _ in range(18):
                mid = (lo + hi) / 2
                if prediction(s, lo)[0] * prediction(s, mid)[0] <= 0:
                    hi = mid
                else:
                    lo = mid
            at = (lo + hi) / 2
            x = swing(s, at)
            _, line, fall = prediction(s, at)
            if abs(x - line) < .40 * s['w'] and abs(x) + s['w'] / 2 < 350:
                return dict(at=at, x=x, line=line, fall=fall,
                            slope=(swing(s, at + 1) - swing(s, at - 1)) / 2)
        a, fa = b, fb
    raise RuntimeError('No safe release in the next swing period')


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profile', required=True, type=Path)
    p.add_argument('--url', default='https://hauntedroomvnh5.joynetgame.com/')
    p.add_argument('--games', type=int, default=1)
    p.add_argument('--latency', type=float, default=0, help='click lead in ms; adapted from release error')
    p.add_argument('--timeout', type=float, default=180, help='seconds to wait for the tower screen')
    p.add_argument('--cdp-port', type=int, default=0, help='optional local debug port')
    args = p.parse_args()
    if args.games < 1 or args.timeout <= 0 or not math.isfinite(args.latency):
        p.error('games/timeout must be positive and latency finite')
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d-%H%M%S')
    out = ROOT / '.tmp/minigame' / f'tower-runtime-{args.profile.name}-{stamp}'
    out.mkdir(parents=True)
    print(f'OUT {out}\nNavigating to the tower event from the runtime UI tree.', flush=True)
    with sync_playwright() as pw, (out / 'state.jsonl').open('w', buffering=1) as log:
        ctx = pw.chromium.launch_persistent_context(
            str(args.profile.resolve()), channel='chrome', headless=False,
            viewport={'width': 640, 'height': 703},
            args=[f'--remote-debugging-port={args.cdp_port}'] if args.cdp_port else [],
            ignore_default_args=['--enable-automation'])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()

        def read() -> tuple[dict, float]:
            before = time.perf_counter() * 1000
            state = page.evaluate(SNAPSHOT) or {}
            after = time.perf_counter() * 1000
            return state, (before + after) / 2 - state.get('now', 0)

        def record(kind: str, **data) -> None:
            log.write(json.dumps(dict(kind=kind, **data)) + '\n')

        def click(pos: dict) -> None:
            page.mouse.click(pos['x'], pos['y'])

        lead = args.latency
        try:
            for game in range(1, args.games + 1):
                deadline = time.monotonic() + args.timeout
                while True:
                    s, _ = read()
                    if s.get('close'):
                        click(s['close'])
                        page.wait_for_timeout(1000)
                    elif s.get('nav'):
                        click(s['nav'])
                        page.wait_for_timeout(1500)
                    elif s.get('start') and not s.get('started'):
                        if s.get('code') != 1311332:
                            raise RuntimeError(f'Unexpected activity {s.get("code")}')
                        click(s['start'])
                        break
                    if time.monotonic() > deadline:
                        record('navigation_timeout', state=s)
                        raise TimeoutError('Open the tower event and leave btn_start visible')
                    page.wait_for_timeout(200)
                print(f'GAME {game} started', flush=True)
                pending = None
                ready_id = None
                deadline = time.monotonic() + 15
                while True:
                    s, offset = read()
                    if s.get('close'):
                        record('result', state=s)
                        print(f'GAME {game} result: {s.get("n")} floors', flush=True)
                        break
                    if pending and s.get('n', 0) > pending['n']:
                        released = s['sum'] - pending['sum']
                        error = released - pending['plan']['x']
                        slope = pending['plan']['slope']
                        if abs(slope) > .05:
                            lead = max(-60, min(100, lead + .4 * max(-50, min(50, error / slope))))
                        record('land', n=s['n'], released=released, error=error, lead=lead, state=s)
                        print(f'  floor {s["n"]}: x={released:+.2f} sum={s["sum"]:+.2f} lead={lead:.1f}ms', flush=True)
                        pending = None
                        deadline = time.monotonic() + 15
                    if s.get('started') and s.get('swing') and s.get('normal') and not s.get('moving') and pending is None:
                        chosen = plan(s, lead)
                        if ready_id != s['id']:
                            record('ready', state=s, plan=chosen)
                            ready_id = s['id']
                        wait_ms = chosen['at'] + offset - lead - time.perf_counter() * 1000
                        # Refresh near the crossing; no observation/fitting swing is needed.
                        if wait_ms > 90:
                            page.wait_for_timeout(min(100, wait_ms - 70))
                            continue
                        if wait_ms < -5:
                            continue
                        if wait_ms > 0:
                            time.sleep(wait_ms / 1000)
                        click(s['tap'])
                        pending = dict(n=s['n'], sum=s['sum'], plan=chosen)
                        record('tap', state=s, plan=chosen, lead=lead)
                        deadline = time.monotonic() + 15
                    if time.monotonic() > deadline:
                        record('stalled', state=s, pending=pending)
                        raise TimeoutError('No landing/result in 15s; stopped without modifying game state')
                    page.wait_for_timeout(10)
        finally:
            ctx.close()


if __name__ == '__main__':
    main()
