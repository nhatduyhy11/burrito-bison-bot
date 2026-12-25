"""One game session: a browser plus at most one running flow, without hotkeys.

``BotService`` lives on a single asyncio loop. Callers on other threads go through
``SessionWorker``. A failing flow never closes the browser.
"""
from __future__ import annotations

import asyncio
import traceback
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from pathlib import Path

from playwright.async_api import Error as PlaywrightError

from hauntedroom.core.runtime import FlowControl, save_screenshot
from hauntedroom.paths import USER_DATA_DIR
from hauntedroom.runner.commands import FlowCommand
from hauntedroom.runner.default_commands import FLOW_DEFINITIONS, SCREEN_FLOW_COMMANDS
from hauntedroom.runner.navigation import navigation_error_summary
from hauntedroom.screen_detect import ScreenName, detect_current_screen
from hauntedroom.service.browser import open_game
from hauntedroom.service.models import (
    BrowserState,
    FlowState,
    LaunchOptions,
    SessionState,
)

StateListener = Callable[[SessionState], None]
SafePoint = Callable[[object, FlowControl], Awaitable[None]]

STOP_TIMEOUT_SECONDS = 15.0
CLOSE_TIMEOUT_SECONDS = 20.0
SCREENSHOT_DIR = USER_DATA_DIR / "screenshots"
DEFAULT_ACTIONS_PATH = Path("tools/json_macro/macro.env.json")


def describe_browser_error(error: BaseException) -> str:
    text = str(error)
    if "Opening in existing browser session" in text or "ProcessSingleton" in text:
        return "Profile is open in another browser window. Close it and try again."
    if "is not found at" in text or "Executable doesn't exist" in text:
        return "The selected browser is not installed."
    if isinstance(error, PlaywrightError) and "Page.goto" in text:
        # Game URLs can carry login tokens; report the network code only.
        return f"Could not open the game: {navigation_error_summary(error)}."
    first_line = text.splitlines()[0] if text else ""
    return first_line or type(error).__name__


class BotService:
    def __init__(
        self,
        options: LaunchOptions,
        on_state: StateListener | None = None,
        *,
        commands: Mapping[str, FlowCommand] = FLOW_DEFINITIONS,
        screen_commands: Mapping[ScreenName, FlowCommand] = SCREEN_FLOW_COMMANDS,
        open_browser=open_game,
        actions_path: Path = DEFAULT_ACTIONS_PATH,
    ) -> None:
        self.options = options
        self.state = SessionState()
        # Work to run between two rounds of a looping flow (see FlowControl).
        self.safe_point: SafePoint | None = None
        self._on_state = on_state
        self._commands = commands
        self._screen_commands = {
            screen: next(key for key, value in commands.items() if value is command)
            for screen, command in screen_commands.items()
            if command in commands.values()
        }
        self._open_browser = open_browser
        self._actions_path = actions_path
        self._page = None
        self._browser_task: asyncio.Task[str | None] | None = None
        self._close_requested: asyncio.Event | None = None
        self._flow_task: asyncio.Task[bool] | None = None
        self._control: asyncio.Event | FlowControl | None = None

    @property
    def page(self):
        return self._page

    def _set(self, **changes: object) -> None:
        state = replace(self.state, **changes)  # type: ignore[arg-type]
        if state != self.state:
            self.state = state
            if self._on_state is not None:
                self._on_state(state)

    # Browser -----------------------------------------------------------------

    async def start_browser(self) -> bool:
        """Open the browser; returns whether the game page is up."""
        if not self.state.can_open_browser:
            return self.state.browser is BrowserState.READY
        self._set(browser=BrowserState.STARTING, last_error=None)
        self._close_requested = asyncio.Event()
        ready = asyncio.get_running_loop().create_future()
        self._browser_task = asyncio.create_task(self._own_browser(ready))

        # A callback, not ``finally``: a task cancelled early never runs its body.
        def ended(task: asyncio.Task[str | None]) -> None:
            error = None if task.cancelled() else task.result()
            self._page = None
            self._set(
                browser=BrowserState.FAILED if error else BrowserState.CLOSED,
                last_error=error or self.state.last_error,
            )
            if not ready.done():
                ready.set_result(False)

        self._browser_task.add_done_callback(ended)
        return await ready

    async def _own_browser(self, ready: asyncio.Future[bool]) -> str | None:
        """Hold the browser open until it closes; returns an error message or None."""
        assert self._close_requested is not None
        closed = self._close_requested
        try:
            async with self._open_browser(self.options) as (context, page):
                context.on("close", lambda *_: closed.set())
                page.on("close", lambda *_: closed.set())
                page.on("crash", lambda *_: closed.set())
                self._page = page
                self._set(browser=BrowserState.READY)
                ready.set_result(True)
                await closed.wait()
                if self.state.browser is BrowserState.READY:
                    print("Browser window was closed.", flush=True)
                self._set(browser=BrowserState.CLOSING)
                await self.stop_flow()
        except Exception as error:
            error_text = describe_browser_error(error)
            print(f"Browser error: {error_text}", flush=True)
            return error_text
        return None

    async def close_browser(self) -> None:
        """Stop the flow, close the browser and wait for both."""
        task = self._browser_task
        if task is None or task.done():
            return
        if self.state.browser is BrowserState.STARTING:
            # Nothing to stop gracefully yet: abort the launch.
            task.cancel()
        else:
            self._set(browser=BrowserState.CLOSING)
            assert self._close_requested is not None
            self._close_requested.set()
        _, pending = await asyncio.wait({task}, timeout=CLOSE_TIMEOUT_SECONDS)
        if pending:
            task.cancel()
            await asyncio.wait({task}, timeout=CLOSE_TIMEOUT_SECONDS)

    # Flow --------------------------------------------------------------------

    def start_flow(self, command_key: str) -> bool:
        """Start a flow; refused unless the browser is ready and nothing runs."""
        if not self.state.can_start_flow:
            print("Busy: stop the current flow first.", flush=True)
            return False
        command = self._commands[command_key]
        self._set(flow=FlowState.STARTING, command=command_key, last_error=None)
        try:
            resolved = command.resolve([], False, self._actions_path)
        except Exception as error:
            print(f"Could not start {command.name}: {error}", flush=True)
            self._set(flow=FlowState.IDLE, command=None, last_error=str(error))
            return False
        control = command.control_factory()
        if isinstance(control, FlowControl) and self.safe_point is not None:
            safe_point, page = self.safe_point, self._page

            async def run_safe_point() -> None:
                await safe_point(page, control)

            control.on_safe_point = run_safe_point
        self._control = control
        print(f"Starting {command.name}...", flush=True)
        self._set(
            flow=FlowState.RUNNING,
            can_pause=isinstance(control, FlowControl),
            can_pause_at_boss=command.uses_automap_controls,
        )
        self._flow_task = asyncio.create_task(
            self._own_flow(command, resolved, control)
        )
        return True

    async def _own_flow(self, command, resolved, control) -> bool:
        error_text = None
        watcher = asyncio.create_task(self._watch_pause(control))
        try:
            await resolved.run(self._page, control, False)
        except Exception as error:
            if self.state.browser is BrowserState.READY and not control.is_set():
                error_text = str(error).splitlines()[0] if str(error) else repr(error)
                print(f"{command.name} failed: {error_text}", flush=True)
                if not isinstance(error, (TimeoutError, PlaywrightError)):
                    print(traceback.format_exc(), flush=True)
        finally:
            watcher.cancel()
            self._control = None
            self._set(
                flow=FlowState.IDLE,
                command=None,
                can_pause=False,
                can_pause_at_boss=False,
                last_error=error_text or self.state.last_error,
            )
        print(f"{command.name}: {'failed' if error_text else 'finished'}.", flush=True)
        return error_text is None

    async def _watch_pause(self, control) -> None:
        """Flows can pause themselves (at a boss), so mirror the control's state."""
        while isinstance(control, FlowControl) and not control.is_set():
            self._set(flow=FlowState.PAUSED if control.is_paused else FlowState.RUNNING)
            await asyncio.sleep(0.2)

    async def detect_and_start(self) -> bool:
        """Start the flow that fits the screen currently shown."""
        if not self.state.can_start_flow:
            return False
        screen = await detect_current_screen(self._page)
        command_key = self._screen_commands.get(screen)
        if command_key is None:
            message = f"No flow for this screen ({screen.value})."
            print(message, flush=True)
            self._set(last_error=message)
            return False
        return self.start_flow(command_key)

    def pause(self) -> bool:
        control = self._control
        if isinstance(control, FlowControl) and control.pause():
            print("Paused.", flush=True)
            self._set(flow=FlowState.PAUSED)
            return True
        return False

    def resume(self) -> bool:
        control = self._control
        if isinstance(control, FlowControl) and control.resume():
            print("Resumed.", flush=True)
            self._set(flow=FlowState.RUNNING)
            return True
        return False

    def pause_at_boss(self, *, final_only: bool) -> bool:
        control = self._control
        if not isinstance(control, FlowControl) or not self.state.can_pause_at_boss:
            return False
        armed = control.pause_at_next_boss(final_only=final_only)
        if armed:
            print(
                f"Will pause at the {'final' if final_only else 'next'} boss.",
                flush=True,
            )
        return armed

    async def stop_flow(self) -> None:
        """Ask the flow to stop and wait; cancel it if it does not react."""
        task, control = self._flow_task, self._control
        if task is None or task.done() or control is None:
            return
        control.set()
        self._set(flow=FlowState.STOPPING)
        _, pending = await asyncio.wait({task}, timeout=STOP_TIMEOUT_SECONDS)
        if pending:
            print("The flow did not stop in time; cancelling it.", flush=True)
            task.cancel()
            await asyncio.wait({task}, timeout=STOP_TIMEOUT_SECONDS)

    async def run_inline(self, command_key: str, control: FlowControl) -> bool:
        """Run a short command inside the flow which owns ``control``."""
        resolved = self._commands[command_key].resolve([], False, self._actions_path)
        return bool(await resolved.run(self._page, control, False))

    async def wait_flow(self) -> bool:
        """Wait for the current flow; returns whether it ended without an error."""
        if self._flow_task is None:
            return True
        await asyncio.wait({self._flow_task})
        return not self._flow_task.cancelled() and self._flow_task.result()

    async def capture(self) -> Path | None:
        if self._page is None:
            return None
        path = await save_screenshot(self._page, "live", SCREENSHOT_DIR, "Live")
        if path is not None:
            self._set(last_screenshot=path)
        return path
