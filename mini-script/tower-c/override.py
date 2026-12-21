"""TowerGame score override (branch C, bbb-6k5.2), on the shared minigame override (bbb-1zz).

While this window is open, every TowerGame round that ends below --target is reported as
--target: TowerGame.addFailedCount (the one place the client sends {id:2, score}) is wrapped
so that, right before the game's own code encodes and sends the score, successCount is set to
--target. If the round was shorter than target * --sec-per-floor, the send is held back until it
is not (the game freezes meanwhile, then the result popup shows as usual). Rounds that reach
--target on their own are left untouched. No packet is built by this script. Core and adapter:
mini-script/override/ (override-core.js, games.js); this script adds --play cv.

  --play manual   you play by hand (default); close the browser window to stop
  --play cv       the OpenCV bot (tower-cv/tower_cv.py) plays --games rounds; its options apply

uv run python mini-script/tower-c/override.py --profile .tmp/p535 --target 200 --sec-per-floor 2
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol, cast

from playwright.sync_api import BrowserContext, Page

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tower-cv'))
sys.path.insert(0, str(HERE.parent / 'override'))
import minigame_override as mo
import tower_cv


class Args(tower_cv.Args, Protocol):
    game: str
    target: int
    sec_per_point: float | None
    play: str


ROOT = tower_cv.ROOT


def main() -> None:
    p = tower_cv.build_parser()
    p.description = __doc__
    mo.add_override_args(p, game=False)
    _ = p.add_argument('--play', choices=['manual', 'cv'], default='manual')
    args = cast(Args, cast(object, p.parse_args()))
    args.game = 'tower'
    hook = (ROOT / 'mini-script/capture/battle-hook.js').read_text(encoding='utf-8')

    def play_cv(page: Page, out: Path, ctx: BrowserContext) -> None:
        r = tower_cv.Runner(page, out, args)
        scores = [r.play_one(i + 1) for i in range(args.games)]
        print(f'DONE cv rounds (bot-seen floors) {scores}', flush=True)
        ctx.close()

    if args.play == 'cv':
        mo.run(args, hook, viewport=tower_cv.VIEW, play=play_cv)
    else:
        mo.run(args, hook)


if __name__ == '__main__':
    main()
