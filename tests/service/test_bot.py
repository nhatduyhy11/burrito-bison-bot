"""BotService lifecycle with a fake browser and fake flows."""
import asyncio
import io
from contextlib import asynccontextmanager, redirect_stdout
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from hauntedroom.core import browser_hook
from hauntedroom.core.runtime import FlowControl, flow_checkpoint, run_safe_point
from hauntedroom.runner.commands import FlowCommand, ResolvedFlow
from hauntedroom.screen_detect import ScreenName
from hauntedroom.service import bot as bot_module
from hauntedroom.service.bot import BotService, describe_browser_error
from hauntedroom.service.models import BrowserState, FlowState, LaunchOptions
from playwright.async_api import Error as PlaywrightError

OPTIONS = LaunchOptions("https://example.test/", Path("profile"))


class FakeEmitter:
    def __init__(self):
        self.handlers = {}

    def on(self, event, handler):
        self.handlers.setdefault(event, []).append(handler)

    def emit(self, event):
        for handler in self.handlers.get(event, []):
            handler(self)


class FakeBrowser:
    def __init__(self):
        self.context, self.page = FakeEmitter(), FakeEmitter()
        self.opened = self.closed = 0
        self.error = None
        self.gate = asyncio.Event()
        self.gate.set()

    @asynccontextmanager
    async def __call__(self, _options):
        await self.gate.wait()
        if self.error is not None:
            raise self.error
        self.opened += 1
        try:
            yield self.context, self.page
        finally:
            self.closed += 1


async def looping(_page, control, _debug):
    while await flow_checkpoint(control):
        await asyncio.sleep(0.01)
    return False


async def broken(*_):
    raise ValueError("boom\ndetails")


async def stubborn(*_):
    await asyncio.sleep(60)


async def with_safe_point(_page, control, _debug):
    await run_safe_point(control)


def command(run, *, factory=FlowControl, automap=False):
    return FlowCommand(
        "k", "test flow", "Test", lambda *_: ResolvedFlow([], run), factory, automap
    )


async def until(condition):
    for _ in range(300):
        if condition():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not reached")


class BotServiceTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)
        self.browser = FakeBrowser()
        self.states = []
        self.commands = {
            "loop": command(looping, automap=True),
            "plain": command(looping, factory=asyncio.Event),
            "broken": command(broken),
            "stubborn": command(stubborn),
            "safe": command(with_safe_point),
        }
        self.bot = BotService(
            OPTIONS,
            self.states.append,
            commands=self.commands,
            screen_commands={ScreenName.HOME: self.commands["loop"]},
            open_browser=self.browser,
        )

    async def test_never_installs_hotkeys(self):
        with patch.object(
            browser_hook, "start_hotkey_listener", AsyncMock()
        ) as hotkeys:
            await self.bot.start_browser()
            self.bot.start_flow("loop")
            await self.bot.close_browser()
        hotkeys.assert_not_called()
        self.assertFalse(hasattr(bot_module, "start_hotkey_listener"))

    async def test_open_run_pause_resume_stop_close(self):
        self.assertTrue(await self.bot.start_browser())
        self.assertTrue(self.bot.start_flow("loop"))
        self.assertTrue(self.bot.state.can_pause)
        self.assertTrue(self.bot.state.can_pause_at_boss)
        self.assertTrue(self.bot.pause())
        self.assertEqual(self.bot.state.flow, FlowState.PAUSED)
        self.assertTrue(self.bot.resume())
        await self.bot.stop_flow()
        self.assertEqual(self.bot.state.flow, FlowState.IDLE)
        self.assertIsNone(self.bot.state.command)
        self.assertEqual(self.bot.state.browser, BrowserState.READY)
        await self.bot.close_browser()
        self.assertEqual(self.bot.state.browser, BrowserState.CLOSED)
        self.assertEqual((self.browser.opened, self.browser.closed), (1, 1))
        self.assertEqual(
            [state.browser for state in self.states][:2],
            [BrowserState.STARTING, BrowserState.READY],
        )

    async def test_double_start_opens_one_browser_and_one_flow(self):
        self.browser.gate.clear()
        first = asyncio.create_task(self.bot.start_browser())
        await asyncio.sleep(0)
        self.assertFalse(await self.bot.start_browser())
        self.browser.gate.set()
        self.assertTrue(await first)
        self.assertEqual(self.browser.opened, 1)
        self.assertTrue(self.bot.start_flow("loop"))
        self.assertFalse(self.bot.start_flow("loop"))
        await self.bot.close_browser()

    async def test_flow_error_leaves_the_browser_usable(self):
        await self.bot.start_browser()
        self.bot.start_flow("broken")
        self.assertFalse(await self.bot.wait_flow())
        self.assertEqual(self.bot.state.last_error, "boom")
        self.assertTrue(self.bot.state.can_start_flow)
        self.assertTrue(self.bot.start_flow("loop"))
        self.assertIsNone(self.bot.state.last_error)
        await self.bot.close_browser()

    async def test_self_pause_at_boss_is_reported(self):
        await self.bot.start_browser()
        self.bot.start_flow("loop")
        self.assertTrue(self.bot.pause_at_boss(final_only=True))
        self.bot._control.pause_for_detected_boss(is_final_boss=True)
        await until(lambda: self.bot.state.flow is FlowState.PAUSED)
        await self.bot.close_browser()

    async def test_plain_event_flow_cannot_be_paused(self):
        await self.bot.start_browser()
        self.bot.start_flow("plain")
        self.assertFalse(self.bot.state.can_pause)
        self.assertFalse(self.bot.pause())
        await self.bot.close_browser()

    async def test_user_closing_the_window_stops_the_flow_and_allows_reopening(self):
        await self.bot.start_browser()
        self.bot.start_flow("loop")
        self.browser.context.emit("close")
        await until(lambda: self.bot.state.browser is BrowserState.CLOSED)
        self.assertEqual(self.bot.state.flow, FlowState.IDLE)
        self.assertIsNone(self.bot.state.last_error)
        self.assertTrue(await self.bot.start_browser())
        await self.bot.close_browser()

    async def test_close_while_paused(self):
        await self.bot.start_browser()
        self.bot.start_flow("loop")
        self.bot.pause()
        await self.bot.close_browser()
        self.assertEqual(self.bot.state.browser, BrowserState.CLOSED)
        self.assertEqual(self.bot.state.flow, FlowState.IDLE)

    async def test_close_while_starting(self):
        self.browser.gate.clear()
        starting = asyncio.create_task(self.bot.start_browser())
        await asyncio.sleep(0)
        await self.bot.close_browser()
        self.assertFalse(await starting)
        self.assertEqual(self.bot.state.browser, BrowserState.CLOSED)

    async def test_flow_that_ignores_stop_is_cancelled(self):
        await self.bot.start_browser()
        self.bot.start_flow("stubborn")
        await asyncio.sleep(0.01)
        with patch.object(bot_module, "STOP_TIMEOUT_SECONDS", 0.05):
            await self.bot.close_browser()
        self.assertEqual(self.bot.state.browser, BrowserState.CLOSED)
        self.assertEqual(self.bot.state.flow, FlowState.IDLE)

    async def test_failed_launch_can_be_retried(self):
        self.browser.error = PlaywrightError("Opening in existing browser session.")
        self.assertFalse(await self.bot.start_browser())
        self.assertEqual(self.bot.state.browser, BrowserState.FAILED)
        self.assertIn("another browser window", self.bot.state.last_error)
        self.browser.error = None
        self.assertTrue(await self.bot.start_browser())
        await self.bot.close_browser()

    async def test_detects_the_screen(self):
        await self.bot.start_browser()
        for screen, started in ((ScreenName.UNKNOWN, False), (ScreenName.HOME, True)):
            with patch.object(
                bot_module, "detect_current_screen", AsyncMock(return_value=screen)
            ):
                self.assertEqual(await self.bot.detect_and_start(), started)
        self.assertEqual(self.bot.state.command, "loop")
        await self.bot.close_browser()

    async def test_capture_keeps_the_flow_running(self):
        await self.bot.start_browser()
        self.bot.start_flow("loop")
        with patch.object(
            bot_module, "save_live_screenshot", AsyncMock(return_value=Path("a.png"))
        ):
            await self.bot.capture()
        self.assertEqual(self.bot.state.last_screenshot, Path("a.png"))
        self.assertEqual(self.bot.state.flow, FlowState.RUNNING)
        await self.bot.close_browser()

    async def test_safe_point_receives_page_and_control(self):
        self.bot.safe_point = AsyncMock()
        await self.bot.start_browser()
        self.bot.start_flow("safe")
        self.assertTrue(await self.bot.wait_flow())
        page, control = self.bot.safe_point.await_args.args
        self.assertIs(page, self.browser.page)
        self.assertIsInstance(control, FlowControl)
        await self.bot.close_browser()

    def test_navigation_error_hides_the_url(self):
        text = describe_browser_error(
            PlaywrightError("Page.goto: net::ERR_FAILED at https://x.test/?token=secret")
        )
        self.assertNotIn("secret", text)
        self.assertIn("ERR_FAILED", text)
