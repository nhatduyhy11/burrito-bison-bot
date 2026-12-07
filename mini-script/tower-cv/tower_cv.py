"""TowerGame ("Xây Nhà Mơ Ước") self-play, branch A: screenshots + OpenCV + real mouse clicks.

Reads no game state and sends nothing itself; the client submits the score as for a human.
Mechanics: mini-script/docs/2026-12-01-tower-minigame-self-play.md.

uv run python mini-script/tower-cv/tower_cv.py --profile .tmp/pdd --games 1

Control while running: write "x y" into <out>/click.txt to make one click (nav fallback).
"""
from __future__ import annotations

import argparse
import io
import math
import sys
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol, cast, overload

import cv2
import numpy as np
from numpy.typing import NDArray
from playwright.sync_api import Page, ViewportSize, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
TPL_DIR = Path(__file__).with_name('templates')
VN_TZ = timezone(timedelta(hours=7))
VIEW: ViewportSize = {'width': 640, 'height': 703}   # templates were cut at this viewport
OMEGA = 1 / 400                        # swing: angle = A*sin(t/400), t in ms
SWAY_GAIN = 0.004 * 200 * 60 / 1000     # model assumes 60 game frames/s; not user-configurable
PLAY_TAP = (320, 400)                  # open sky inside the game area
RESULT_TAP = (410, 594)                # "tap empty space to close"
SWING_YMAX = 300                       # roof y above this = block on the hook


Image = NDArray[np.uint8]
FloatArray = NDArray[np.float64]
Coefficients = tuple[float, float, float, float, float]
Hit = tuple[int, int, float]
Block = tuple[float, float, float]


class Args(Protocol):
    profile: Path
    url: str
    games: int
    latency: float
    fit_ms: float
    fall_ms: float
    settle_ms: float
    gain: float
    slack: float


def now_ms() -> float:
    return time.perf_counter() * 1000


class Vision:
    tpl: dict[str, Image]

    block_w: int

    def __init__(self) -> None:
        def load(n: str) -> Image:
            path = TPL_DIR / f'{n}.png'
            img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if img is None:
                raise ValueError(f'Cannot read template: {path}')
            return cast(Image, img)

        self.tpl = {n: load(n) for n in ('lobby_event', 'event_tower', 'btn_start', 'result_close', 'block_roof')}
        self.block_w = self.tpl['block_roof'].shape[1]

    def find(self, gray: Image, name: str, region: tuple[int, int, int, int] | None = None, th: float = 0.8) -> Hit | None:
        x0, y0 = 0, 0
        if region:
            x0, y0, x1, y1 = region
            gray = gray[y0:y1, x0:x1]
        t = self.tpl[name]
        res = cv2.matchTemplate(gray, t, cv2.TM_CCOEFF_NORMED)
        _, val, _, loc = cv2.minMaxLoc(res)
        if val < th:
            return None
        return (x0 + loc[0] + t.shape[1] // 2, y0 + loc[1] + t.shape[0] // 2, val)

    def blocks(self, gray: Image, th: float = 0.55, limit: int = 4) -> list[Block]:
        """Roof matches (center x, roof y), top to bottom."""
        t = self.tpl['block_roof']
        h, w = t.shape
        res = cv2.matchTemplate(gray, t, cv2.TM_CCOEFF_NORMED)
        out: list[Block] = []
        for _ in range(limit):
            _, val, _, loc = cv2.minMaxLoc(res)
            if val < th:
                break
            out.append((loc[0] + w / 2, loc[1] + h / 2, val))
            x, y = loc
            res[max(0, y - h):y + h, max(0, x - w // 2):x + w // 2] = -1
        return sorted(out, key=lambda b: b[1])


def fit_swing(samples: list[tuple[float, float]]) -> tuple[Coefficients, float]:
    """x(t) = c + sum_k a_k sin(k w t) + b_k cos(k w t), k in (1, 3). Returns (coef, rms)."""
    t = np.array([s[0] for s in samples])
    x = np.array([s[1] for s in samples])
    cols = [np.ones_like(t)]
    for k in (1, 3):
        cols += [np.sin(k * OMEGA * t), np.cos(k * OMEGA * t)]
    m = np.stack(cols, 1)
    coef, *_ = np.linalg.lstsq(m, x, rcond=None)
    rms = float(cast(np.float64, np.sqrt(np.mean((m @ coef - x) ** 2))))
    values = cast(list[float], coef.tolist())
    return (values[0], values[1], values[2], values[3], values[4]), rms


@overload
def model(coef: Coefficients, t: float) -> float: ...


@overload
def model(coef: Coefficients, t: FloatArray) -> FloatArray: ...


def model(coef: Coefficients, t: float | FloatArray) -> float | FloatArray:
    c, a1, b1, a3, b3 = coef
    return cast(float | FloatArray, c + a1 * np.sin(OMEGA * t) + b1 * np.cos(OMEGA * t) + a3 * np.sin(3 * OMEGA * t) + b3 * np.cos(3 * OMEGA * t))


class Runner:
    page: Page
    out: Path
    args: Args
    v: Vision
    lat: float
    shot_ms: float
    ring: deque[tuple[float, bytes]]

    def __init__(self, page: Page, out: Path, args: Args) -> None:
        self.page, self.out, self.args = page, out, args
        self.v = Vision()
        self.lat = args.latency        # ms to click ahead of the predicted crossing
        self.shot_ms = 0
        self.ring = deque(maxlen=90)   # last ~4s of frames, dumped on game over

    def shot(self) -> tuple[float, Image, Image]:
        t0 = now_ms()
        buf = self.page.screenshot(type='jpeg', quality=85)
        t1 = now_ms()
        self.shot_ms = 0.9 * self.shot_ms + 0.1 * (t1 - t0) if self.shot_ms else t1 - t0
        self.ring.append((t1, buf))
        img = cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError('Cannot decode page screenshot')
        return (t0 + t1) / 2, cast(Image, img), cast(Image, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))

    def save(self, name: str, img: Image) -> None:
        path = self.out / name
        if not cv2.imwrite(str(path), img):
            raise OSError(f'Cannot write image: {path}')

    def manual_click(self) -> bool:
        f = self.out / 'click.txt'
        if f.exists():
            x, y = map(float, f.read_text().split()[:2])
            f.unlink()
            print(f'MANUAL click {x:.0f},{y:.0f}', flush=True)
            self.page.mouse.click(x, y)
            return True
        return False

    def to_start(self, timeout: float = 180) -> Hit:
        """Walk lobby -> event -> tower view until the start button shows."""
        deadline = time.time() + timeout
        last_seen = time.time()
        while time.time() < deadline:
            if self.manual_click():
                time.sleep(1)
                continue
            _, img, g = self.shot()
            if self.v.find(g, 'result_close', (150, 430, 490, 510)):
                self.page.mouse.click(*RESULT_TAP)
            elif hit := self.v.find(g, 'btn_start', th=0.75):
                return hit
            elif hit := self.v.find(g, 'event_tower', th=0.7):
                self.page.mouse.click(hit[0], hit[1] - 10)
            elif hit := self.v.find(g, 'lobby_event', th=0.7):
                self.page.mouse.click(hit[0], hit[1])
            else:
                if time.time() - last_seen > 15:
                    self.save('stuck.jpg', img)
                    print('STUCK: unknown screen, see stuck.jpg (write x y to click.txt)', flush=True)
                    last_seen = time.time()
                time.sleep(1)
                continue
            last_seen = time.time()
            time.sleep(1.5)
        raise TimeoutError('start button not reached')

    def play_one(self, idx: int) -> int:
        hit = self.to_start()
        print(f'GAME {idx}: start', flush=True)
        self.page.mouse.click(hit[0], hit[1])
        time.sleep(1.5)
        floors, sum_off = 0, 0.0
        samples: list[tuple[float, float]] = []
        last_y: float | None = None
        tower_x: float | None = None
        tower_hist: list[tuple[float, float]] = []
        game_t0 = time.time()
        while True:
            ts, img, g = self.shot()
            if self.v.find(g, 'result_close', (150, 430, 490, 510)):
                time.sleep(0.8)
                _, img, _ = self.shot()
                self.save(f'result_{idx}.jpg', img)
                fail = self.out / f'fail_{idx}'
                fail.mkdir(exist_ok=True)
                for t, b in self.ring:
                    _ = (fail / f'{t - ts:+08.0f}.jpg').write_bytes(b)
                print(f'GAME {idx}: OVER floors(counted)={floors} in {time.time() - game_t0:.0f}s', flush=True)
                self.page.mouse.click(*RESULT_TAP)
                time.sleep(1.5)
                return floors
            bl = self.v.blocks(g)
            swing = [b for b in bl if b[1] < SWING_YMAX]
            tower = [b for b in bl if b[1] >= SWING_YMAX]
            if tower:
                tower_x = tower[0][0]
                tower_hist = [h for h in tower_hist if ts - h[0] < 2600] + [(ts, tower_x)]
            if not swing:
                samples, last_y = [], None
                continue
            sx, _sy, _ = swing[0]
            # y follows the swing arc (~15px), so only gate on the 500ms hook-lowering phase.
            if last_y is None:
                last_y = ts
            if ts - last_y < 600:
                continue
            samples = [s for s in samples if ts - s[0] < 2600] + [(ts, sx)]
            if samples[-1][0] - samples[0][0] < self.args.fit_ms or len(samples) < 8:
                continue
            coef, rms = fit_swing(samples)
            if rms > 8:
                continue
            c = coef[0]
            amp = math.hypot(coef[1], coef[2])
            # Tower sway (floor >= 5): x_top = p + K*B*sin(T/200), B = n*sum(x)/5. The swing fit
            # gives the phase of T/400 up to pi (sign of A), which is exact for T/200.
            psi = math.atan2(coef[2], coef[1])
            sway = None
            if floors >= 5 and len(tower_hist) >= 8 and tower_hist[-1][0] - tower_hist[0][0] > 1000:
                th = np.array([h[0] for h in tower_hist])
                tx = np.array([h[1] for h in tower_hist])
                m = np.stack([np.ones_like(th), np.sin(2 * (OMEGA * th + psi)), np.cos(2 * (OMEGA * th + psi))], 1)
                sway_coef, *_ = np.linalg.lstsq(m, tx, rcond=None)
                sway = cast(list[float], sway_coef.tolist())
            sum_obs = None
            if sway is not None:
                sum_obs = 5 * (sway[1] / SWAY_GAIN) / floors
                sum_off = sum_obs
            # Pull the tower back to absolute center: cancel accumulated landing offset.
            want = c - sum_off * self.args.gain
            if tower_x is not None:
                slack = self.args.slack * self.v.block_w
                if sway is not None:
                    tl = now_ms() + 1000 + self.args.fall_ms
                    line = sway[0] + sway[1] * math.sin(2 * (OMEGA * tl + psi)) + sway[2] * math.cos(2 * (OMEGA * tl + psi))
                else:
                    line = tower_x
                want = min(max(want, line - slack), line + slack)
            want = min(max(want, c - 0.9 * amp), c + 0.9 * amp)
            t_now = now_ms()
            grid = np.arange(t_now + self.lat + 60, t_now + 2700, 1.0, dtype=np.float64)
            xs = model(coef, grid) - want
            cross = np.where(cast(NDArray[np.bool_], np.sign(xs[:-1]) != np.sign(xs[1:])))[0]
            if not len(cross):
                continue
            t_hit = cast(float, grid.item(cross.item(0)))
            vel = float(model(coef, t_hit + 1) - model(coef, t_hit))
            # Press early, release on time: the game acts on TOUCH_END only, so only the
            # mouseup timing matters and it is a single CDP round trip.
            self.page.mouse.move(*PLAY_TAP)
            self.page.mouse.down()
            t_plan = t_hit - self.lat
            late = now_ms() - t_plan
            while now_ms() < t_plan:
                pass
            t_up0 = now_ms()
            self.page.mouse.up()
            up_ms = now_ms() - t_up0
            if late > 0 or up_ms > 30:
                print(f'  WARN floor {floors + 1}: late={late:.0f}ms up={up_ms:.0f}ms', flush=True)
            # Measure where it landed once the tower settles.
            time.sleep(self.args.settle_ms / 1000)
            landed = None
            for _ in range(6):
                _, img, g = self.shot()
                if self.v.find(g, 'result_close', (150, 430, 490, 510)):
                    break
                tw = [b for b in self.v.blocks(g) if b[1] >= SWING_YMAX]
                if tw:
                    landed = tw[0][0]
                    break
            samples, last_y, tower_hist = [], None, []
            if landed is None:
                continue
            floors += 1
            off = landed - c
            err = landed - want
            if abs(vel) > 0.05 and floors <= 4:
                e = err / vel                # >0: clicked late
                if abs(e) < 150:
                    self.lat += 0.5 * e
            # A block lands at its release x and only drifts afterwards (floor >= 5), so the
            # game's sum(x) is the sum of release positions. Measured `off` includes drift
            # and must not feed the sum, or the correction runs away.
            sum_off += (off if floors <= 4 else want - c)
            if floors % 100 == 0:
                self.save(f'floor_{floors}.jpg', img)
            sw = '' if sway is None else f' sway={sway[1]:+6.2f}/{sway[2]:+5.2f} obs={sum_obs:+6.2f}'
            print(f'  floor {floors:3d} want={want - c:+6.1f} landed={off:+6.1f} err={err:+5.1f} '
                  + f'v={vel:+.2f}px/ms lat={self.lat:5.1f} sum={sum_off:+7.1f}{sw} amp={amp:.0f} rms={rms:.1f} shot={self.shot_ms:.0f}ms',
                  flush=True)


def build_parser() -> argparse.ArgumentParser:
    """Bot args; also reused by tower-c/override.py for its --play cv mode."""
    p = argparse.ArgumentParser(description=__doc__)
    _ = p.add_argument('--profile', required=True, type=Path)
    _ = p.add_argument('--url', default='https://hauntedroomvnh5.joynetgame.com/')
    _ = p.add_argument('--games', type=int, default=1)
    _ = p.add_argument('--latency', type=float, default=40, help='initial click lead, ms')
    _ = p.add_argument('--fit-ms', type=float, default=1300)
    _ = p.add_argument('--fall-ms', type=float, default=600)
    _ = p.add_argument('--settle-ms', type=float, default=1300)
    _ = p.add_argument('--gain', type=float, default=0.9)
    _ = p.add_argument('--slack', type=float, default=0.3, help='max aim offset from tower top, x block width')
    return p


def main() -> None:
    # Vietnamese help/log text must not crash when stdout is a cp1252 pipe on Windows.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding='utf-8')
    args = cast(Args, cast(object, build_parser().parse_args()))
    out = ROOT / '.tmp/minigame' / f'tower-cv-{args.profile.name}-{datetime.now(VN_TZ):%Y%m%d-%H%M%S}'
    out.mkdir(parents=True)
    print(f'OUT {out}', flush=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(args.profile.resolve()), channel='chrome', headless=False,
            viewport=VIEW, ignore_default_args=['--enable-automation'])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _ = page.goto(args.url, wait_until='domcontentloaded')
        page.bring_to_front()
        r = Runner(page, out, args)
        scores = [r.play_one(i + 1) for i in range(args.games)]
        print(f'DONE scores={scores}', flush=True)
        ctx.close()


if __name__ == '__main__':
    main()
