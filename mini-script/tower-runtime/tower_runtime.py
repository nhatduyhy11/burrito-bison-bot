"""TowerGame branch B: read runtime state, plan releases, use real mouse clicks.

You navigate/start each round; the bot detects it and only controls block releases.
No screenshots, vision dependencies, game patches, or hand-built score packets.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Protocol, TypedDict, cast

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright


class Position(TypedDict):
    x: float
    y: float


class RuntimeState(TypedDict):
    now: float
    angle: float
    rope: float
    hx: float
    hy: float
    w: float
    h: float
    height: float
    lx: float
    ly: float
    sum: float
    bias: float
    fps: float
    frameMs: float
    n: int
    id: int
    code: int
    started: bool
    failed: int
    result: bool
    swing: bool
    normal: bool
    moving: bool
    tap: Position


class ReleasePrediction(TypedDict):
    at: float
    x: float
    line: float
    fall: float
    tolerance: float
    residual: float
    slope: float


class ReleasePlan(ReleasePrediction):
    immediate: bool
    safe: bool
    margin: float


class PendingRelease(TypedDict):
    n: int
    id: int
    sum: float
    clicked: float
    plan: ReleasePlan


class Args(Protocol):
    profile: Path
    url: str
    games: int
    latency: float
    timeout: float
    cdp_port: int


class Recorder(Protocol):
    def __call__(self, kind: str, **data: object) -> None: ...


ROOT = Path(__file__).resolve().parents[2]
# Real release error on p535 (507 floors): sd 4.8px, max 12px. The wall guard reserves
# this much extra |sum| because at large n every 1px of sum adds ~5px of tower sway.
RELEASE_ERROR_PX = 10.
# A click the game ignored leaves the block swinging; retry after this long.
CLICK_RETRY_MS = 300.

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
  const result = nodes.some(n => n.name === 'battle_view_result_activity');
  const view = nodes.find(n => /^ActViewTowerGame(?:_|$)/.test(n.name));
  if (!view) return {now: performance.now(), started: false, result};
  const t = __require('TowerGameModule').TowerGame.Ins;
  const c = __require('TowerGameConst').TowerGameConst;
  const v = key => t.getVariable(c[key]); // never supply getVariable's mutating default
  const b = t.getInstance('block_' + v('blockCount'));
  const bc = b && b.getComponent(__require('BlockComp').BlockComp);
  let sum = 0; t.blockDropXStore.forEach(x => { sum += x; });
  return {now: performance.now(), result,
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


def swing(s: RuntimeState, at: float) -> float:
    return -s['hx'] - s['rope'] * math.sin(s['angle'] * math.sin(at / 400))


def drift(s: RuntimeState, until: float) -> float:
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


def prediction(s: RuntimeState, at: float) -> tuple[float, float, float]:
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


def tolerance_for(s: RuntimeState) -> float:
    """Allowed |sum| after this release. Tower sway grows with n*sum, so shrink it with n."""
    return min(.08 * s['w'], max(8., 250. / (s['n'] + 1)))


def plan(s: RuntimeState, lead: float = 0) -> ReleasePlan:
    """Earliest safe target window, including the current instant if already safe.

    If no time in the next swing period is safe, return the best-margin time with
    safe=False: the round can only end by a release, and closing the browser instead
    would lose the score.
    """
    for key in ('angle', 'rope', 'hx', 'hy', 'w', 'h', 'height', 'lx', 'ly',
                'sum', 'bias', 'fps', 'frameMs', 'now', 'n'):
        if not isinstance(s.get(key), (int, float)) or not math.isfinite(s[key]):
            raise ValueError(f'Invalid runtime field: {key}')
    if not 15 <= s['fps'] <= 250 or not 4 <= s['frameMs'] <= 70 or s['w'] <= 0:
        raise ValueError('Unstable FPS or invalid geometry; skipping this snapshot')
    tolerance = tolerance_for(s)

    def candidate(at: float) -> tuple[float, ReleasePrediction]:
        error, line, fall = prediction(s, at)
        x = swing(s, at)
        # Worst possible displacement after this landing, for constant current FPS.
        # Bound the entire sway excursion, not just the block's release position,
        # and leave room for the real release error.
        next_bias = (s['n'] + 1) * (abs(s['sum'] + x) + RELEASE_ERROR_PX) / 5
        excursion = .004 * next_bias / abs(math.sin(s['frameMs'] / 400))
        margin = min(tolerance - abs(error), .40 * s['w'] - abs(x - line),
                     350 - abs(x) - s['w'] / 2 - excursion)
        return margin, {'at': at, 'x': x, 'line': line, 'fall': fall,
                        'tolerance': tolerance, 'residual': s['sum'] + x,
                        'slope': (swing(s, at + 1) - swing(s, at - 1)) / 2}

    # Permit immediate release when readiness occurs just past the exact target.
    # Positive lead means the effective release is later than the mouse command.
    start = s['now'] + max(0, lead)
    a = start
    margin, chosen = candidate(a)
    if margin >= 0:
        return {**chosen, 'immediate': True, 'safe': True, 'margin': margin}
    best_margin, best = margin, chosen
    for i in range(1, 652):
        b = start + i * 4
        margin_b, chosen_b = candidate(b)
        if margin_b >= 0:
            lo, hi = a, b
            for _ in range(18):
                mid = (lo + hi) / 2
                if candidate(mid)[0] >= 0:
                    hi = mid
                else:
                    lo = mid
            margin_hi, chosen_hi = candidate(hi)
            return {**chosen_hi, 'immediate': False, 'safe': True, 'margin': margin_hi}
        if margin_b > best_margin:
            best_margin, best = margin_b, chosen_b
        a = b
    return {**best, 'immediate': best['at'] == start, 'safe': False, 'margin': best_margin}


def wait_for_round(page: Page, read: Callable[[], tuple[RuntimeState, float]],
                   timeout: float, record: Recorder) -> RuntimeState | None:
    """Observe only: navigation, starting and closing results belong to the user."""
    deadline = time.monotonic() + timeout if timeout else None
    while not page.is_closed():
        s, _ = read()
        if s.get('started') and not s.get('failed') and not s.get('result'):
            if s.get('code') != 1311332:
                raise RuntimeError(f'Unexpected activity {s.get("code")}')
            record('detected_start', state=s)
            return s
        if deadline and time.monotonic() > deadline:
            raise TimeoutError('Waiting for you to start a TowerGame round')
        page.wait_for_timeout(100)
    return None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    _ = p.add_argument('--profile', required=True, type=Path)
    _ = p.add_argument('--url', default='https://hauntedroomvnh5.joynetgame.com/')
    _ = p.add_argument('--games', type=int, default=0, help='rounds to observe; 0 = keep waiting for manual starts')
    _ = p.add_argument('--latency', type=float, default=0, help='click lead in ms; adapted from release error')
    _ = p.add_argument('--timeout', type=float, default=0, help='seconds to wait for your start; 0 = unlimited')
    _ = p.add_argument('--cdp-port', type=int, default=0, help='optional local debug port')
    args = cast(Args, cast(object, p.parse_args()))
    if args.games < 0 or args.timeout < 0 or not math.isfinite(args.latency):
        p.error('games/timeout must be non-negative and latency finite')
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d-%H%M%S')
    out = ROOT / '.tmp/minigame' / f'tower-runtime-{args.profile.name}-{stamp}'
    out.mkdir(parents=True)
    print(f'OUT {out}\nYou navigate/start each round; the bot only controls block releases.', flush=True)
    with sync_playwright() as pw, (out / 'state.jsonl').open('w', buffering=1) as log:
        ctx = pw.chromium.launch_persistent_context(
            str(args.profile.resolve()), channel='chrome', headless=False,
            viewport={'width': 640, 'height': 703},
            args=[f'--remote-debugging-port={args.cdp_port}'] if args.cdp_port else [],
            ignore_default_args=['--enable-automation'])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _ = page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()

        def read() -> tuple[RuntimeState, float]:
            before = time.perf_counter() * 1000
            state = cast(RuntimeState, page.evaluate(SNAPSHOT) or {})
            after = time.perf_counter() * 1000
            return state, (before + after) / 2 - state.get('now', 0)

        def record(kind: str, **data: object) -> None:
            _ = log.write(json.dumps(dict(kind=kind, **data)) + '\n')

        def click(pos: Position) -> None:
            page.mouse.click(pos['x'], pos['y'])

        lead = args.latency
        try:
            game = 0
            while not page.is_closed() and (not args.games or game < args.games):
                if not wait_for_round(page, read, args.timeout, record):
                    break
                game += 1
                print(f'GAME {game}: detected your start', flush=True)
                pending: PendingRelease | None = None
                ready_id = None
                deadline = time.monotonic() + 15
                while True:
                    s, offset = read()
                    if s.get('result'):
                        record('result', state=s)
                        print(f'GAME {game} result: {s.get("n")} floors', flush=True)
                        break
                    if pending and s.get('n', 0) > pending['n']:
                        released = s['sum'] - pending['sum']
                        error = released - pending['plan']['x']
                        slope = pending['plan']['slope']
                        # Immediate plans use the snapshot time, not the click time, so
                        # their error includes read latency; learn lead from timed taps only.
                        if abs(slope) > .05 and not pending['plan']['immediate']:
                            lead = max(-60, min(100, lead + .4 * max(-50, min(50, error / slope))))
                        record('land', n=s['n'], released=released, error=error, lead=lead, state=s)
                        print(f'  floor {s["n"]}: x={released:+.2f} sum={s["sum"]:+.2f} lead={lead:.1f}ms', flush=True)
                        pending = None
                        deadline = time.monotonic() + 15
                    if (pending and s.get('swing') and s.get('id') == pending['id']
                            and time.perf_counter() * 1000 - pending['clicked'] > CLICK_RETRY_MS):
                        record('retry', state=s, pending=pending)
                        print(f'  floor {s.get("n", 0) + 1}: click ignored, retrying', flush=True)
                        pending = None
                    if s.get('started') and s.get('swing') and s.get('normal') and not s.get('moving') and pending is None:
                        try:
                            chosen = plan(s, lead)
                        except ValueError as e:
                            # One slow frame makes fpsCount/frameMs unusable; read again.
                            record('skip', reason=str(e), state=s)
                            page.wait_for_timeout(10)
                            continue
                        if ready_id != s['id']:
                            record('ready', state=s, plan=chosen)
                            ready_id = s['id']
                            if not chosen['safe']:
                                print(f'  floor {s["n"] + 1}: no safe release, best margin '
                                      f'{chosen["margin"]:.1f}px', flush=True)
                        wait_ms = chosen['at'] + offset - lead - time.perf_counter() * 1000
                        # Refresh near the crossing; no observation/fitting swing is needed.
                        if wait_ms > 90:
                            page.wait_for_timeout(min(100, wait_ms - 70))
                            continue
                        if wait_ms < -5 and not chosen['immediate']:
                            continue
                        if wait_ms > 0:
                            time.sleep(wait_ms / 1000)
                        click(s['tap'])
                        pending = {'n': s['n'], 'id': s['id'], 'sum': s['sum'],
                                   'clicked': time.perf_counter() * 1000, 'plan': chosen}
                        record('tap', state=s, plan=chosen, lead=lead)
                        deadline = time.monotonic() + 15
                    if time.monotonic() > deadline:
                        record('stalled', state=s, pending=pending)
                        raise TimeoutError('No landing/result in 15s; stopped without modifying game state')
                    page.wait_for_timeout(10)
        except PlaywrightError:
            if not page.is_closed():
                raise
        finally:
            try:
                ctx.close()
            except PlaywrightError:
                pass  # Chrome was already closed by the user.


if __name__ == '__main__':
    main()
