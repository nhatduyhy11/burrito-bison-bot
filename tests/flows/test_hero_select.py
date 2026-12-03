import sys
from pathlib import Path
from unittest import TestCase

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from hauntedroom.flows.hero_select import find_battle_button

FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures"
header_template_loaded = cv2.imread(
    str(PROJECT_ROOT / "tools" / "rooms" / "hero_select_battle_banner_top.png"),
    cv2.IMREAD_GRAYSCALE,
)
assert header_template_loaded is not None, "Could not load image fixture"
HEADER_TEMPLATE = header_template_loaded
assert HEADER_TEMPLATE is not None, "Could not load image fixture"


class HeroSelectBattleVisionTest(TestCase):
    def test_train_hero_select_with_unloaded_background_finds_battle_button(self):
        image = cv2.imread(
            str(FIXTURES_DIR / "train_flow" / "hero_select_assets_loading.png")
        )
        assert image is not None, "Could not load image fixture"

        button = find_battle_button(image, HEADER_TEMPLATE)

        assert button is not None
        self.assertEqual(button.center, (319, 689))

    def test_train_lobby_buttons_are_rejected(self):
        for name in ("train_available", "train_reward", "train_reward_collect"):
            with self.subTest(name=name):
                image = cv2.imread(
                    str(FIXTURES_DIR / "train_flow" / f"{name}.png")
                )
                assert image is not None, "Could not load image fixture"
                self.assertIsNone(find_battle_button(image, HEADER_TEMPLATE))

    def test_vn_hero_select_screen_finds_yellow_button_without_reading_text(self):
        image = cv2.imread(
            str(
                FIXTURES_DIR
                / "hauntedroom-captures"
                / "hero_select_screen_vn.png"
            )
        )
        assert image is not None, "Could not load image fixture"

        button = find_battle_button(image, HEADER_TEMPLATE)

        assert button is not None
        self.assertEqual(button.center, (319, 689))

    def test_cn_hero_select_screen_finds_yellow_button_without_reading_text(self):
        image = cv2.imread(
            str(
                FIXTURES_DIR
                / "hauntedroom-captures"
                / "cn_server"
                / "hero_select_screen_bell.png"
            )
        )
        assert image is not None, "Could not load image fixture"

        button = find_battle_button(image, HEADER_TEMPLATE)

        assert button is not None
        self.assertEqual(button.center, (319, 689))

    def test_yellow_button_without_top_header_is_rejected(self):
        image = np.zeros((720, 640, 3), dtype=np.uint8)
        image[672:706, 265:374] = (0, 200, 255)

        self.assertIsNone(find_battle_button(image, HEADER_TEMPLATE))

    def test_top_header_without_yellow_button_is_rejected(self):
        image = cv2.imread(
            str(
                FIXTURES_DIR
                / "hauntedroom-captures"
                / "cn_server"
                / "hero_select_screen_bell.png"
            )
        )
        assert image is not None, "Could not load image fixture"
        image[650:719, 230:410] = 0

        self.assertIsNone(find_battle_button(image, HEADER_TEMPLATE))
