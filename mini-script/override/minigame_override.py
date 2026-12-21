"""Activity minigame score override (bbb-1zz): one shared core, one adapter per game.

While this window is open, every round of --game that ends below --target is reported as
--target: the game's own send method (the one place the client sends {id:2, score}) is wrapped
so that, right before the game encodes and sends the score, the score is set to --target. If the
round was shorter than the game's minimum believable length, the send is held back until it is
not (the board stays stopped meanwhile, then the result popup shows as usual). Rounds that reach
--target on their own are left untouched. No packet is built by this script. You play by hand;
close the browser window to stop.

Games (adapters in games.js):
  tower   TowerGame, activity 1311332; min round = target * --sec-per-point (default 2)
  bird    MiniGameBird, activity 1014333; no hold by default (sent as target at once),
          min round = target * --sec-per-point only if that is given

uv run python mini-script/override/minigame_override.py --game bird --profile .tmp/p535 --target 50
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol, TypedDict, cast

from playwright.sync_api import (
    BrowserContext,
    Frame,
    Page,
    ViewportSize,
    sync_playwright,
)
from playwright.sync_api import Error as PwError

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VN_TZ = timezone(timedelta(hours=7))
GAMES = ('tower', 'bird')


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
    game: str
    profile: Path
    url: str
    target: int
    sec_per_point: float | None


def add_override_args(p: argparse.ArgumentParser, game: bool = True) -> None:
    """Override options, shared with tower-c/override.py (which fixes --game tower)."""
    if game:
        _ = p.add_argument('--game', choices=GAMES, required=True)
    _ = p.add_argument('--target', type=int, required=True, help='score reported for rounds that end below it')
    _ = p.add_argument('--sec-per-point', '--sec-per-floor', dest='sec_per_point', type=float, default=None,
                       help='minimum round length = target * this; default: per game (see above)')


def init_scripts(game: str, target: int, spp: float | None) -> list[str]:
    """Page init scripts, in order: config, adapters, then the core on a retry timer."""
    if game not in GAMES:
        raise ValueError(f'unknown game {game!r}')
    cfg = json.dumps({'game': game, 'target': target, 'spp': spp})
    games = (HERE / 'games.js').read_text(encoding='utf-8')
    core = (HERE / 'override-core.js').read_text(encoding='utf-8')
    return [f'window.__ovrCfg = {cfg};', games,
            'setInterval(() => { try { ' + core + ' } catch {} }, 500)']


def run(args: Args, hook: str, viewport: ViewportSize | None = None,
        play: Callable[[Page, Path, BrowserContext], None] | None = None) -> None:
    """Open the profile with the capture hook and the override; `play` drives it, else manual."""
    out = ROOT / '.tmp/minigame' / f'ovr-{args.game}-{args.profile.name}-{datetime.now(VN_TZ):%Y%m%d-%H%M%S}'
    out.mkdir(parents=True)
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
            viewport=viewport, no_viewport=viewport is None)
        _ = cast(Callable[[str, Callable[[BindingSource, str], None]], object], ctx.expose_binding)('__recordBattle', record)
        _ = ctx.add_init_script('setInterval(() => { try { ' + hook + ' } catch {} }, 150)')
        for script in init_scripts(args.game, args.target, args.sec_per_point):
            _ = ctx.add_init_script(script)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _ = page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()
        spp = 'auto' if args.sec_per_point is None else f'{args.target * args.sec_per_point:.0f}s'
        log(f'READY {out} - game {args.game}, target {args.target}, min round {spp}')

        try:
            if play is not None:
                play(page, out, ctx)
            else:
                # Keep a fresh screenshot (with the status banner) for checking from outside.
                while not page.is_closed():
                    _ = page.screenshot(path=str(out / 'latest.png'))
                    page.wait_for_timeout(3000)
        except PwError:
            pass
        log('CLOSED')


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = p.add_argument('--profile', required=True, type=Path)
    _ = p.add_argument('--url', default='https://hauntedroomvnh5.joynetgame.com/')
    add_override_args(p)
    args = cast(Args, cast(object, p.parse_args()))
    hook = (ROOT / 'mini-script/capture/battle-hook.js').read_text(encoding='utf-8')
    run(args, hook)


if __name__ == '__main__':
    main()
