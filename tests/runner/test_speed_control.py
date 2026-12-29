import asyncio
import sys
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from hauntedroom.core.browser_hook import HOTKEY_SCRIPT
from hauntedroom.runner import speed_control
from hauntedroom.runner.speed_control import BattleSpeedController

MODULE = "hauntedroom.runner.speed_control"


class BattleSpeedControllerTest(IsolatedAsyncioTestCase):
    def setUp(self):
        self.frame = object()
        self.patches = {
            "find": patch(f"{MODULE}.find_game_frame", AsyncMock(return_value=self.frame)),
            "apply": patch(
                f"{MODULE}.apply_battle_speed",
                AsyncMock(return_value={"applied": True, "before": 1, "timeScale": 1.6}),
            ),
            "read": patch(
                f"{MODULE}.read_battle_speed",
                AsyncMock(return_value={"found": True, "speed": 1}),
            ),
            "restore": patch(
                f"{MODULE}.restore_battle_speed",
                AsyncMock(return_value={"restored": True, "speed": 1}),
            ),
        }
        self.mocks = {name: p.start() for name, p in self.patches.items()}
        self.addCleanup(patch.stopall)

    def controller(self, interval_s=0.01, remember_maps=None):
        return BattleSpeedController(
            object(), interval_s=interval_s, remember_maps=remember_maps
        )

    def test_hotkey_script_maps_brackets(self):
        self.assertIn('event.code === "BracketRight"', HOTKEY_SCRIPT)
        self.assertIn('event.code === "BracketLeft"', HOTKEY_SCRIPT)
        self.assertIn('event.code === "Quote"', HOTKEY_SCRIPT)

    async def test_enable_outside_battle_does_nothing(self):
        self.mocks["apply"].return_value = {"applied": False, "reason": "no battle"}
        controller = self.controller()
        self.assertTrue(await controller.handle_command("]"))
        self.mocks["apply"].assert_awaited_once_with(
            self.frame, speed_control.DEFAULT_SPEED_SCALE
        )
        self.assertFalse(controller.active)

    async def test_enable_then_hotkey_disable_restores(self):
        controller = self.controller(interval_s=60)
        await controller.handle_command("]")
        self.mocks["apply"].assert_awaited_once_with(
            self.frame, speed_control.DEFAULT_SPEED_SCALE
        )
        self.assertTrue(controller.active)

        await controller.handle_command("[")
        self.mocks["restore"].assert_awaited_once_with(self.frame)
        self.assertFalse(controller.active)

    async def test_watcher_disables_when_battle_changes(self):
        self.mocks["apply"].side_effect = [
            {"applied": True, "before": 1},
            {"applied": False, "reason": "battle changed"},
        ]
        self.mocks["restore"].return_value = {"restored": False}
        controller = self.controller()
        await controller.enable()
        for _ in range(50):
            if not controller.active:
                break
            await asyncio.sleep(0.01)
        self.assertFalse(controller.active)
        self.mocks["restore"].assert_awaited_once_with(self.frame)
        self.mocks["apply"].assert_awaited_with(
            self.frame, speed_control.DEFAULT_SPEED_SCALE, reapply=True, remember_maps=False
        )

    async def test_not_applied_keeps_controller_off(self):
        self.mocks["apply"].return_value = {"applied": False, "reason": "battle speed unavailable"}
        controller = self.controller()
        await controller.enable()
        self.assertFalse(controller.active)
        await controller.disable("hotkey")
        self.mocks["restore"].assert_not_awaited()

    async def test_other_commands_are_not_handled(self):
        self.assertFalse(await self.controller().handle_command("1"))
        self.assertEqual(speed_control.SPEED_ON_COMMAND, "]")

    async def test_step_from_idle_adds_to_current_speed(self):
        self.mocks["read"].return_value = {"found": True, "speed": 1.6}
        controller = self.controller(interval_s=60)
        self.assertTrue(await controller.handle_command("'"))
        self.mocks["apply"].assert_awaited_once_with(self.frame, 1.9)
        self.assertTrue(controller.active)
        await controller.disable("test")

    async def test_step_while_active_raises_scale_and_watcher_uses_it(self):
        controller = self.controller(interval_s=60)
        await controller.handle_command("]")
        await controller.handle_command("'")
        self.mocks["apply"].assert_awaited_with(self.frame, 2.5, reapply=True, remember_maps=False)
        await controller.handle_command("'")
        self.mocks["apply"].assert_awaited_with(self.frame, 2.8, reapply=True, remember_maps=False)
        self.mocks["read"].assert_not_awaited()
        await controller.disable("test")

    async def test_step_caps_at_max(self):
        self.mocks["read"].return_value = {"found": True, "speed": speed_control.MAX_SPEED_SCALE}
        controller = self.controller()
        await controller.handle_command("'")
        self.mocks["apply"].assert_not_awaited()
        self.assertFalse(controller.active)

    async def test_step_outside_battle_does_nothing(self):
        self.mocks["read"].return_value = {"found": False, "reason": "no battle"}
        controller = self.controller()
        await controller.handle_command("'")
        self.mocks["apply"].assert_not_awaited()
        self.assertFalse(controller.active)

    async def test_map_transition_waits_and_resumes_latest_speed(self):
        controller = self.controller(interval_s=60, remember_maps=lambda: True)
        await controller.enable(2.8)
        self.addAsyncCleanup(controller.disable, "test")
        for reason in ("no battle", "waiting for own door upgrade", "waiting for battle"):
            self.mocks["apply"].return_value = {"applied": False, "reason": reason}
            self.assertTrue(await controller._reapply(2.8))
            self.assertTrue(controller.active)
            self.mocks["restore"].assert_not_awaited()
        await controller.step_up()
        self.mocks["apply"].assert_awaited_with(
            self.frame, 3.1, reapply=True, remember_maps=True
        )
        self.mocks["apply"].return_value = {"applied": True, "before": 1, "resumed": True}
        self.assertTrue(await controller._reapply(controller._scale))
        self.mocks["apply"].assert_awaited_with(
            self.frame, 3.1, reapply=True, remember_maps=True
        )
        self.assertFalse(controller._waiting)

    async def test_hotkey_while_waiting_forgets_speed_and_stops_watcher(self):
        controller = self.controller(interval_s=60, remember_maps=lambda: True)
        await controller.enable(3.7)
        self.mocks["apply"].return_value = {"applied": False, "reason": "no battle"}
        await controller._reapply(3.7)
        await controller.handle_command("[")
        self.assertFalse(controller.active)
        self.mocks["restore"].assert_awaited_once_with(self.frame)
        self.mocks["apply"].return_value = {"applied": True, "before": 1}
        await controller.enable()
        self.mocks["apply"].assert_awaited_with(self.frame, speed_control.DEFAULT_SPEED_SCALE)
        await controller.disable("test")

    async def test_transition_after_auto_map_ends_disables_memory(self):
        remembering = True
        controller = self.controller(interval_s=60, remember_maps=lambda: remembering)
        await controller.enable()
        self.mocks["apply"].return_value = {"applied": False, "reason": "no battle"}
        await controller._reapply(controller._scale)
        remembering = False
        self.assertFalse(await controller._reapply(controller._scale))
        self.assertFalse(controller.active)
        self.mocks["restore"].assert_awaited_once_with(self.frame)

    async def test_watcher_keeps_polling_during_map_transition(self):
        resumed = asyncio.Event()
        calls = 0

        async def apply(*_args, **_kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                return {"applied": False, "reason": "no battle"}
            if calls == 3:
                return {"applied": False, "reason": "waiting for own door upgrade"}
            if calls >= 4:
                resumed.set()
            return {"applied": True, "before": 1, "resumed": calls >= 4}

        self.mocks["apply"].side_effect = apply
        controller = self.controller(remember_maps=lambda: True)
        await controller.enable(2.8)
        self.addAsyncCleanup(controller.disable, "test")
        await asyncio.wait_for(resumed.wait(), 1)
        self.assertTrue(controller.active)
        self.mocks["apply"].assert_awaited_with(
            self.frame, 2.8, reapply=True, remember_maps=True
        )
