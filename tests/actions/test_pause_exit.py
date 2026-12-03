import sys
from asyncio import Event
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, call

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from hauntedroom.actions.pause_exit import (
    click_map_exit_back,
    click_pause_exit,
    find_map_exit_back_button,
    find_pause_exit_button,
)

FIXTURE_PATH = (
    PROJECT_ROOT
    / "tests"
    / "fixtures"
    / "hauntedroom-captures"
    / "cn_server"
    / "pause_map_exit.png"
)
FAIL_MAP_FIXTURE_PATH = FIXTURE_PATH.with_name("fail_map.png")
NEW_ACCOUNT_FAIL_MAP_FIXTURE_PATH = FIXTURE_PATH.with_name("new_account_fail_map.png")


class PauseExitVisionTest(TestCase):
    def test_cn_pause_popup_finds_red_exit_from_button_pair(self):
        image = cv2.imread(str(FIXTURE_PATH))
        assert image is not None, "Could not load image fixture"

        button = find_pause_exit_button(image)

        assert button is not None
        self.assertEqual(button.center, (251, 633))

    def test_red_button_without_yellow_neighbor_is_rejected(self):
        image = cv2.imread(str(FIXTURE_PATH))
        assert image is not None, "Could not load image fixture"
        image[600:665, 320:465] = 0

        self.assertIsNone(find_pause_exit_button(image))

    def test_unrelated_red_and_yellow_components_are_rejected(self):
        image = np.zeros((720, 640, 3), dtype=np.uint8)
        image[610:645, 190:300] = (140, 20, 210)
        image[625:660, 340:450] = (0, 200, 255)

        self.assertIsNone(find_pause_exit_button(image))


class MapExitBackVisionTest(TestCase):
    def test_cn_fail_map_finds_centered_popup_button(self):
        image = cv2.imread(str(FAIL_MAP_FIXTURE_PATH))
        assert image is not None, "Could not load image fixture"

        button = find_map_exit_back_button(image)

        assert button is not None
        self.assertEqual(button.center, (319, 637))

    def test_new_account_fail_map_finds_centered_popup_button(self):
        image = cv2.imread(str(NEW_ACCOUNT_FAIL_MAP_FIXTURE_PATH))
        assert image is not None, "Could not load image fixture"

        button = find_map_exit_back_button(image)

        assert button is not None
        self.assertEqual(button.center, (319, 576))

    def test_underlying_yellow_button_is_rejected_when_popup_button_is_gone(self):
        image = cv2.imread(str(FAIL_MAP_FIXTURE_PATH))
        assert image is not None, "Could not load image fixture"
        image[615:655, 255:385] = 0

        self.assertIsNone(find_map_exit_back_button(image))

class PauseExitActionTest(IsolatedAsyncioTestCase):
    async def test_clicks_detected_red_button_center(self):
        page = Mock()
        page.screenshot = AsyncMock(return_value=FIXTURE_PATH.read_bytes())
        page.wait_for_timeout = AsyncMock()
        page.evaluate = AsyncMock()
        page.mouse.click = AsyncMock()

        completed = await click_pause_exit(
            page=page,
            retry_template=None,
            retry_template_name=None,
            retry_template_threshold=0.9,
            retry_template_scales=(1.0,),
            retry_template_region=None,
            timeout_ms=1_000,
            poll_ms=100,
            delay_ms=0,
            label="Exit confirm",
            stop_event=Event(),
        )

        self.assertTrue(completed)
        page.mouse.click.assert_awaited_once_with(251, 633)

    async def test_reclicks_pause_icon_until_pause_controls_are_visible(self):
        pause_icon = cv2.imread(
            str(PROJECT_ROOT / "tools" / "rooms" / "exit_click.png"),
            cv2.IMREAD_GRAYSCALE,
        )
        assert pause_icon is not None, "Could not load image fixture"
        pause_icon_color = cv2.imread(
            str(PROJECT_ROOT / "tools" / "rooms" / "exit_click.png")
        )
        assert pause_icon_color is not None, "Could not load image fixture"
        game_image = np.zeros((720, 640, 3), dtype=np.uint8)
        game_image[137:161, 134:156] = pause_icon_color
        _ok, game_screenshot = cv2.imencode(".png", game_image)
        page = Mock()
        page.screenshot = AsyncMock(
            side_effect=[game_screenshot.tobytes(), FIXTURE_PATH.read_bytes()]
        )
        page.wait_for_timeout = AsyncMock()
        page.evaluate = AsyncMock()
        page.mouse.click = AsyncMock()

        completed = await click_pause_exit(
            page=page,
            retry_template=pause_icon,
            retry_template_name="exit_click.png",
            retry_template_threshold=0.70,
            retry_template_scales=(1.0,),
            retry_template_region=(120, 125, 175, 175),
            timeout_ms=1_000,
            poll_ms=100,
            delay_ms=0,
            label="Exit confirm",
            stop_event=Event(),
        )

        self.assertTrue(completed)
        page.mouse.click.assert_has_awaits([call(145, 149), call(251, 633)])


class MapExitBackActionTest(IsolatedAsyncioTestCase):
    async def test_clicks_detected_popup_button_center(self):
        page = Mock()
        page.screenshot = AsyncMock(
            return_value=FAIL_MAP_FIXTURE_PATH.read_bytes()
        )
        page.wait_for_timeout = AsyncMock()
        page.evaluate = AsyncMock()
        page.mouse.click = AsyncMock()

        completed = await click_map_exit_back(
            page=page,
            skip_if_template_path=None,
            templates={},
            threshold=0.9,
            timeout_ms=1_000,
            poll_ms=100,
            delay_ms=0,
            label="Exit Back",
            stop_event=Event(),
        )

        self.assertTrue(completed)
        page.mouse.click.assert_awaited_once_with(319, 637)

    async def test_skips_click_when_home_is_already_ready(self):
        home_fixture_path = PROJECT_ROOT / "tests" / "fixtures" / "start_home_clean.png"
        home_template_path = Path("start_home.png")
        home_template = cv2.imread(
            str(PROJECT_ROOT / "tools" / "rooms" / "start_home.png"),
            cv2.IMREAD_GRAYSCALE,
        )
        assert home_template is not None, "Could not load image fixture"
        page = Mock()
        page.screenshot = AsyncMock(return_value=home_fixture_path.read_bytes())
        page.mouse.click = AsyncMock()

        completed = await click_map_exit_back(
            page=page,
            skip_if_template_path=home_template_path,
            templates={home_template_path: home_template},
            threshold=0.9,
            timeout_ms=1_000,
            poll_ms=100,
            delay_ms=0,
            label="Exit Back",
            stop_event=Event(),
        )

        self.assertTrue(completed)
        page.mouse.click.assert_not_awaited()
