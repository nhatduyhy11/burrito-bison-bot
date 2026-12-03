import asyncio
import sys
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, call, patch

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures"
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from hauntedroom.core.template_matching import find_template as find_real_template
from hauntedroom.core.template_matching import load_template as load_real_template
from hauntedroom.flows.automap import MAP_BLOCKER_TEMPLATE_PATHS, run_automap_flow
from hauntedroom.flows.automap_support.map.blocker import (
    MAP_BLOCKER_THRESHOLD,
    find_map_blocker,
)
from hauntedroom.flows.automap_support.map.reward import (
    WIN_REWARD_FOLLOWUP_CLICK,
    WIN_REWARD_FOLLOWUP_CLICK_COUNT,
)
from hauntedroom.flows.automap_support.vision.hero_levelup import (
    HERO_LEVELUP_PRICE_REGION,
)

FIXED_NEWBIE_CLICK = (157, 54)


class MapBlockerTest(IsolatedAsyncioTestCase):
    def setUp(self):
        self.page = Mock()
        self.page.evaluate = AsyncMock()
        self.page.wait_for_timeout = AsyncMock()
        self.page.mouse = Mock()
        self.page.mouse.click = AsyncMock()
        self.page.mouse.move = AsyncMock()
        self.page.mouse.down = AsyncMock()
        self.page.mouse.up = AsyncMock()

    @staticmethod
    def make_protect_available(image):
        x1, y1, _, _ = HERO_LEVELUP_PRICE_REGION
        image[y1 : y1 + 2, x1 : x1 + 4] = (255, 255, 255)
        return image

    def test_newbie_screen_matches_map_blocker_in_supported_languages(self):
        blocker_templates = tuple(
            (path, load_real_template(path)) for path in MAP_BLOCKER_TEMPLATE_PATHS
        )

        for fixture_name in (
            "newbie_block_screen.png",
            "newbie_block_screen_en.png",
        ):
            with self.subTest(fixture=fixture_name):
                frame = cv2.imread(
                    str(FIXTURES_DIR / "hauntedroom-captures" / fixture_name),
                    cv2.IMREAD_GRAYSCALE,
                )
                assert frame is not None, "Could not load image fixture"

                match = find_map_blocker(
                    frame,
                    blocker_templates,
                    find_real_template,
                )

                assert match is not None
                x, y, score, path = match
                self.assertEqual(path.name, "overlay_newbie.png")
                # The screen closes on "tap empty area", so the click is the
                # fixed dark-wall point, not the matched book position.
                self.assertEqual((x, y), FIXED_NEWBIE_CLICK)
                self.assertGreaterEqual(score, MAP_BLOCKER_THRESHOLD)

    @patch(
        "hauntedroom.flows.automap_support.templates.load_template",
        return_value=np.zeros((2, 2), dtype=np.uint8),
    )
    @patch("hauntedroom.flows.automap_support.flow.find_template")
    @patch(
        "hauntedroom.flows.automap_support.flow.find_template_matches",
        return_value=[],
    )
    @patch(
        "hauntedroom.flows.automap_support.flow.capture_page_bgr",
        new_callable=AsyncMock,
    )
    async def test_map_end_clears_newbie_blocker_after_two_followup_clicks(
        self,
        capture_page_bgr,
        _find_template_matches,
        find_template,
        _load_template,
    ):
        blocker_cleared = False

        def match_by_name(_frame, _template, name, **_kwargs):
            if name == "map_end.png":
                return 300, 400, 0.91
            if name == "overlay_newbie.png" and not blocker_cleared:
                return 345, 75, 0.99
            if name == "start_home.png" and blocker_cleared:
                return 50, 600, 0.95
            return 0, 0, 0.0

        def record_click(x, y):
            nonlocal blocker_cleared
            # The newbie match reports (345, 75) but the click must use the
            # fixed empty-area point instead of the matched book position.
            if (x, y) == FIXED_NEWBIE_CLICK:
                blocker_cleared = True

        find_template.side_effect = match_by_name
        self.page.mouse.click.side_effect = record_click
        capture_page_bgr.return_value = self.make_protect_available(
            np.zeros((720, 640, 3), dtype=np.uint8)
        )

        completed = await run_automap_flow(self.page, asyncio.Event())

        self.assertTrue(completed)
        self.assertEqual(
            self.page.mouse.click.await_args_list,
            [
                call(300, 400),
                *[
                    call(*WIN_REWARD_FOLLOWUP_CLICK)
                    for _ in range(WIN_REWARD_FOLLOWUP_CLICK_COUNT)
                ],
                call(*FIXED_NEWBIE_CLICK),
                *[
                    call(*WIN_REWARD_FOLLOWUP_CLICK)
                    for _ in range(WIN_REWARD_FOLLOWUP_CLICK_COUNT)
                ],
            ],
        )

    @patch(
        "hauntedroom.flows.automap_support.templates.load_template",
        return_value=np.zeros((2, 2), dtype=np.uint8),
    )
    @patch("hauntedroom.flows.automap_support.flow.find_template")
    @patch(
        "hauntedroom.flows.automap_support.flow.find_template_matches",
        return_value=[(305, 466, 0.90)],
    )
    @patch(
        "hauntedroom.flows.automap_support.flow.capture_page_bgr",
        new_callable=AsyncMock,
    )
    async def test_blocker_rearms_unconfirmed_reward_detection(
        self,
        capture_page_bgr,
        find_template_matches,
        find_template,
        _load_template,
    ):
        blocker_cleared = False
        reward_click_count = 0

        def match_by_name(_frame, _template, name, **_kwargs):
            if name == "map_end.png":
                return 300, 400, 0.91
            if name == "lubu_close.png" and not blocker_cleared:
                return 465, 219, 0.93
            if (
                name == "start_home.png"
                and blocker_cleared
                and reward_click_count >= 4
            ):
                return 50, 600, 0.95
            return 0, 0, 0.0

        def record_click(x, y):
            nonlocal blocker_cleared, reward_click_count
            if (x, y) == (465, 219):
                blocker_cleared = True
            elif (x, y) == WIN_REWARD_FOLLOWUP_CLICK:
                reward_click_count += 1

        find_template.side_effect = match_by_name
        self.page.mouse.click.side_effect = record_click
        capture_page_bgr.return_value = self.make_protect_available(
            np.zeros((720, 640, 3), dtype=np.uint8)
        )

        completed = await run_automap_flow(self.page, asyncio.Event())

        self.assertTrue(completed)
        self.assertEqual(reward_click_count, 4)
        self.assertEqual(find_template_matches.call_count, 2)
        self.assertEqual(
            self.page.mouse.click.await_args_list,
            [
                call(300, 400),
                call(*WIN_REWARD_FOLLOWUP_CLICK),
                call(*WIN_REWARD_FOLLOWUP_CLICK),
                call(465, 219),
                call(*WIN_REWARD_FOLLOWUP_CLICK),
                call(*WIN_REWARD_FOLLOWUP_CLICK),
            ],
        )
