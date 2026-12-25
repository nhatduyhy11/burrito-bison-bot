import json
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import TestCase

from hauntedroom.flows.automap_support.vision.hero_levelup import (
    HERO_ASCEND_TEMPLATE_NAME,
    HERO_LEVELUP_TEMPLATE_PATHS,
)
from hauntedroom.hero_priority import (
    HeroPriorityConfig,
    load_default_hero_priority,
    load_hero_priority,
    parse_config,
    reset_hero_priority,
    save_hero_priority,
)


class HeroPriorityConfigTest(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "user" / "hero_priority.json"

    def test_default_lists_every_asset_exactly_once(self):
        config = load_default_hero_priority()
        self.assertCountEqual(
            [*config.priority, *config.ignored, *config.disabled],
            [
                path.name
                for path in HERO_LEVELUP_TEMPLATE_PATHS
                if path.name != HERO_ASCEND_TEMPLATE_NAME
            ],
        )

    def test_orders_priority_then_unlisted_then_ignored_without_disabled(self):
        config = HeroPriorityConfig(("b", "a"), ignored=("x",), disabled=("d",))
        paths = [Path(name) for name in ("x", "d", "new", "a", "b")]
        self.assertEqual(
            [path.name for path in config.ordered(paths)], ["b", "a", "new", "x"]
        )

    def test_rejects_bad_configs(self):
        for data in (
            [],
            {"priority": "a.png"},
            {"priority": ["a", "a"]},
            {"priority": ["a"], "ignored": ["a"]},
            {"fallback_colors": ["red"]},
            {"typo": []},
        ):
            with self.subTest(data=data), self.assertRaises((TypeError, ValueError)):
                parse_config(data)

    def test_user_file_wins_is_reread_and_can_be_reset(self):
        self.assertEqual(load_hero_priority(self.path), load_default_hero_priority())
        first = HeroPriorityConfig(("a.png",))
        save_hero_priority(first, self.path)
        self.assertEqual(load_hero_priority(self.path), first)
        second = HeroPriorityConfig(("a.png", "b.png"))
        save_hero_priority(second, self.path)
        self.assertEqual(load_hero_priority(self.path), second)
        reset_hero_priority(self.path)
        self.assertEqual(load_hero_priority(self.path), load_default_hero_priority())

    def test_broken_user_file_falls_back_to_default(self):
        self.path.parent.mkdir(parents=True)
        for text in ("{", json.dumps([1]), json.dumps({"priority": ["a", "a"]})):
            self.path.write_text(text, encoding="utf-8")
            with self.subTest(text=text), redirect_stdout(StringIO()) as output:
                self.assertEqual(
                    load_hero_priority(self.path), load_default_hero_priority()
                )
                self.assertIn("using default", output.getvalue())
