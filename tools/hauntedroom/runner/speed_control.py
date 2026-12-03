"""Shift+] / Shift+' / Shift+[ battle speed control (POC) with a battle watcher."""
from __future__ import annotations

import asyncio

from hauntedroom.control_events.battle_speed import (
    apply_battle_speed,
    find_game_frame,
    read_battle_speed,
    restore_battle_speed,
)
from hauntedroom.core.terminal import BLUE, ORANGE, YELLOW, colorize

SPEED_ON_COMMAND = "]"
SPEED_OFF_COMMAND = "["
SPEED_STEP_COMMAND = "'"
DEFAULT_SPEED_SCALE = 2.2
SPEED_STEP = 0.3
# FrameSyncCocos runs at most one 100ms tick per render frame (~x6 at 60fps).
MAX_SPEED_SCALE = 6.0
DEFAULT_WATCH_INTERVAL_S = 5.0


def _step(speed: float) -> float:
    return round(min(speed + SPEED_STEP, MAX_SPEED_SCALE), 2)


def _log(message: str, color: str = BLUE) -> None:
    print(colorize(f"[speed] {message}", color), flush=True)


class BattleSpeedController:
    def __init__(
        self,
        page,
        scale: float = DEFAULT_SPEED_SCALE,
        interval_s: float = DEFAULT_WATCH_INTERVAL_S,
    ) -> None:
        self._page = page
        self._default_scale = scale
        self._scale = scale
        self._interval_s = interval_s
        self._frame = None
        self._watcher: asyncio.Task | None = None

    @property
    def active(self) -> bool:
        return self._watcher is not None and not self._watcher.done()

    async def handle_command(self, command: str) -> bool:
        if command == SPEED_ON_COMMAND:
            await self.enable()
            return True
        if command == SPEED_OFF_COMMAND:
            await self.disable("hotkey")
            return True
        if command == SPEED_STEP_COMMAND:
            await self.step_up()
            return True
        return False

    async def enable(self, scale: float | None = None) -> None:
        if self.active:
            _log(f"already x{self._scale}; Shift+[ to disable.", YELLOW)
            return

        frame = await find_game_frame(self._page)
        if frame is None:
            _log("game frame not found; speed unchanged.", ORANGE)
            return
        await self._start(frame, self._default_scale if scale is None else scale)

    async def step_up(self) -> None:
        """Raise the current battle speed by SPEED_STEP, up to MAX_SPEED_SCALE."""
        if self.active:
            target = _step(self._scale)
            if target == self._scale:
                _log(f"already at max x{self._scale}.", YELLOW)
                return
            result = await apply_battle_speed(self._frame, target, reapply=True)
            if not result.get("applied"):
                await self.disable(result.get("reason", "speed unavailable"))
                return
            self._scale = target
            _log(f"raised to x{target}.")
            return

        frame = await find_game_frame(self._page)
        if frame is None:
            _log("game frame not found; speed unchanged.", ORANGE)
            return
        current = await read_battle_speed(frame)
        if not current.get("found"):
            _log(f"not applied: {current.get('reason')}.", ORANGE)
            return
        target = _step(current["speed"])
        if target == current["speed"]:
            _log(f"already at max x{target}.", YELLOW)
            return
        await self._start(frame, target)

    async def _start(self, frame, scale: float) -> None:
        result = await apply_battle_speed(frame, scale)
        if not result.get("applied"):
            _log(f"not applied: {result.get('reason')}.", ORANGE)
            return

        self._scale = scale
        self._frame = frame
        self._watcher = asyncio.create_task(self._watch())
        _log(f"enabled x{self._scale} (was x{result.get('before')}).")

    async def disable(self, reason: str) -> None:
        watcher = self._watcher
        self._watcher = None
        if watcher is not None and watcher is not asyncio.current_task():
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)
        if self._frame is None:
            if reason == "hotkey":
                _log("already off.", YELLOW)
            return

        frame = self._frame
        self._frame = None
        try:
            result = await restore_battle_speed(frame)
        except Exception as error:  # noqa: BLE001 - isolate failures at the recovery boundary
            _log(f"restore failed ({reason}): {error}", ORANGE)
            return
        if result.get("restored"):
            _log(f"disabled ({reason}); restored x{result.get('speed')}.", ORANGE)
        else:
            _log(f"disabled ({reason}).", ORANGE)

    async def _watch(self) -> None:
        try:
            while True:
                await asyncio.sleep(self._interval_s)
                result = await apply_battle_speed(self._frame, self._scale, reapply=True)
                if not result.get("applied"):
                    await self.disable(result.get("reason", "speed unavailable"))
                    return
                if result.get("before") != self._scale:
                    _log(f"game reset speed to x{result.get('before')}; re-applied.", YELLOW)
        except asyncio.CancelledError:
            raise
        except Exception as error:  # noqa: BLE001 - isolate failures at the recovery boundary
            _log(f"watcher error: {error}", ORANGE)
            await self.disable("watcher error")
