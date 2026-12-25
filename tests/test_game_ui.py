"""The page script that locates game buttons, and its Python wrapper."""
import json
import shutil
import subprocess
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import AsyncMock, MagicMock, patch

from hauntedroom import game_ui
from hauntedroom.game_ui import NOT_READY, NodeRef, NodeState, click_node, read_ui
from playwright.async_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@skipUnless(NODE, "node is required to run the page script")
class GameUIScriptTest(TestCase):
    def scenario(self, name):
        assert NODE is not None
        result = subprocess.run(
            [NODE, str(ROOT / "tests/js/game_ui_harness.cjs"), name],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        return json.loads(result.stdout)

    def test_reports_not_ready_before_the_game_loads(self):
        self.assertFalse(self.scenario("not_loaded")["ready"])

    def test_maps_nodes_to_page_pixels(self):
        nodes = self.scenario("lobby")["nodes"]
        mail = nodes["HangUpView/btn_tr4"]
        # 600/2 + 117 from the left; y grows upwards in the game, downwards on the page.
        self.assertEqual((mail["x"], mail["y"], mail["visible"]), (417, 120, True))

    def test_follows_component_property_and_uses_node_center(self):
        chest = self.scenario("lobby")["nodes"]["HangUpView/hangup_reward_comp>btn_hangup"]
        # Anchor is the bottom-left corner of a 100x40 node at (100, 100).
        self.assertEqual((chest["x"], chest["y"]), (192, 660))

    def test_hidden_missing_and_offscreen_nodes_are_not_visible(self):
        nodes = self.scenario("lobby")["nodes"]
        self.assertEqual(nodes["HangUpView/buried"], {"found": True, "visible": False})
        self.assertFalse(nodes["HangUpView/outside"]["visible"])
        self.assertFalse(nodes["HangUpView/no_such_node"]["found"])
        self.assertFalse(nodes["MailMainPanel/btn_getAll"]["found"])

    def test_lists_menus_in_order_and_reads_grey_state(self):
        result = self.scenario("mail_open")
        self.assertEqual(result["popups"], ["MailMainPanel", "CommonRewardView"])
        self.assertIsNone(result["activity"])
        self.assertTrue(result["nodes"]["MailMainPanel/btn_getAll"]["grey"])
        self.assertEqual(
            result["views"]["MailMainPanel"], {"open": True, "settled": False}
        )

    def test_battle_is_an_activity_not_a_menu(self):
        result = self.scenario("battle")
        self.assertEqual((result["popups"], result["activity"]), ([], "BattleView"))


class ReadUITest(IsolatedAsyncioTestCase):
    async def test_adds_the_iframe_offset(self):
        ref = NodeRef("HangUpView", "btn_tr4")
        frame = MagicMock()
        frame.evaluate = AsyncMock(
            return_value={
                "ready": True,
                "popups": [],
                "activity": None,
                "bottom": {"x": 200, "y": 690},
                "views": {"HangUpView": {"open": True, "settled": False}},
                "nodes": {
                    "HangUpView/btn_tr4": {
                        "found": True, "visible": True, "grey": False, "x": 10.4, "y": 20,
                    }
                },
            }
        )
        element = MagicMock()
        element.bounding_box = AsyncMock(return_value={"x": 100, "y": 5})
        frame.frame_element = AsyncMock(return_value=element)
        with patch.object(game_ui, "find_game_frame", AsyncMock(return_value=frame)):
            snapshot = await read_ui(MagicMock(), nodes=(ref,))
        self.assertEqual(snapshot.node(ref), NodeState(True, True, False, 110, 25))
        self.assertEqual(snapshot.bottom, (300, 695))
        self.assertEqual(snapshot.open_views, {"HangUpView"})
        self.assertEqual(snapshot.settled_views, frozenset())

    async def test_navigation_error_reads_as_not_ready(self):
        frame = MagicMock()
        frame.evaluate = AsyncMock(side_effect=PlaywrightError("context destroyed"))
        with patch.object(game_ui, "find_game_frame", AsyncMock(return_value=frame)):
            self.assertIs(await read_ui(MagicMock()), NOT_READY)

    async def test_refuses_to_click_disabled_node(self):
        with self.assertRaises(ValueError):
            await click_node(MagicMock(), NodeState(True, True, True, 1, 1))
