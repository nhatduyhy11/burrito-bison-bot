"""Shared minigame score override (bbb-1zz): in-page core + adapters, and the CLI wiring."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / 'tests/js/override_core_harness.cjs'
NODE = shutil.which('node')


def load_override():
    path = ROOT / 'mini-script/override/minigame_override.py'
    spec = importlib.util.spec_from_file_location('minigame_override_under_test', path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def encode(score, salt):
    """Same as the games' encodeScore: reversed digits, each char code + salt."""
    return [ord(ch) + salt for ch in reversed(str(score))]


@skipUnless(NODE, 'node is required to run the in-page override core')
class OverrideCoreTest(TestCase):
    def scenario(self, name):
        assert NODE is not None
        out = subprocess.run([NODE, str(HARNESS), name], capture_output=True, text=True,
                             timeout=30, check=True)
        return json.loads(out.stdout)

    def test_bird_default_overwrites_score_and_sends_at_once(self):
        r = self.scenario('bird_default_sends_target_at_once')
        self.assertEqual(r['sent'], [{'game': 'bird', 'score': encode(50, -29)}])
        self.assertEqual(r['label'], '50')
        self.assertEqual(r['override']['minMs'], 0)
        self.assertEqual(r['override']['waitMs'], 0)

    def test_bird_explicit_sec_per_point_holds_and_blocks_close(self):
        r = self.scenario('bird_explicit_spp_is_held_then_sent_as_target')
        self.assertEqual(r['heldSent'], 0)
        self.assertFalse(r['closedWhileHeld'], 'close must be blocked while the send is held')
        self.assertEqual(r['sent'], [{'game': 'bird', 'score': encode(50, -29)}])
        self.assertTrue(r['closedAfter'])
        self.assertEqual(r['label'], '50')
        self.assertEqual(r['override']['minMs'], 50000)

    def test_bird_round_at_or_over_target_is_untouched(self):
        r = self.scenario('bird_round_at_target_passes_through')
        self.assertEqual(r['sent'], [{'game': 'bird', 'score': encode(7, -29)}])
        self.assertEqual(r['msgs'][-1], 'pass')

    def test_bird_result_without_a_round_start_is_untouched(self):
        r = self.scenario('bird_result_without_a_seen_round_passes_through')
        self.assertEqual(r['sent'], [{'game': 'bird', 'score': encode(2, -29)}])

    def test_tower_freezes_board_and_sends_target_after_default_minimum(self):
        r = self.scenario('tower_short_round_freezes_then_sends_target')
        self.assertFalse(r['frozen'])
        self.assertEqual(r['heldSent'], 0)
        self.assertEqual(r['sent'], [{'game': 'tower', 'score': encode(30, -20), 'startNow': False}])
        self.assertEqual(r['override']['minMs'], 60000)

    def test_tower_long_enough_round_sends_at_once(self):
        r = self.scenario('tower_explicit_spp_and_long_round_sends_at_once')
        self.assertEqual(r['sent'], [{'game': 'tower', 'score': encode(10, -20), 'startNow': False}])

    def test_core_waits_for_game_code_and_installs_once(self):
        r = self.scenario('installs_once_after_game_loads')
        self.assertFalse(r['before'])
        self.assertTrue(r['after'])
        self.assertEqual(r['installed'], 1)
        self.assertEqual(r['sent'], [{'game': 'bird', 'score': encode(60, -29)}])


class OverrideCliTest(TestCase):
    def test_init_scripts_carry_config_and_reject_unknown_game(self):
        mo = load_override()
        scripts = mo.init_scripts('bird', 50, None)
        self.assertEqual(scripts[0], 'window.__ovrCfg = {"game": "bird", "target": 50, "spp": null};')
        self.assertIn('__ovrGames', scripts[1])
        self.assertTrue(scripts[2].startswith('setInterval('))
        with self.assertRaises(ValueError):
            mo.init_scripts('chess', 1, None)

    def test_cli_launches_profile_with_override_scripts(self):
        mo = load_override()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            hook = root / 'mini-script/capture/battle-hook.js'
            hook.parent.mkdir(parents=True)
            hook.write_text('// test hook')
            context, page = MagicMock(), MagicMock()
            context.pages = [page]
            page.is_closed.return_value = True
            manager = MagicMock()
            launch = manager.__enter__.return_value.chromium.launch_persistent_context
            launch.return_value = context
            argv = ['minigame_override.py', '--game', 'bird', '--profile', str(root / 'throwaway'),
                    '--target', '40', '--sec-per-point', '3']
            with patch.object(mo, 'ROOT', root), \
                    patch.object(mo, 'sync_playwright', return_value=manager), \
                    patch.object(sys, 'argv', argv):
                mo.main()
            self.assertEqual(launch.call_args.args[0], str((root / 'throwaway').resolve()))
            self.assertTrue(launch.call_args.kwargs['no_viewport'])
            scripts = [c.args[0] for c in context.add_init_script.call_args_list]
            self.assertIn('// test hook', scripts[0])
            self.assertIn('"game": "bird", "target": 40, "spp": 3.0', scripts[1])
            self.assertEqual(len(list((root / '.tmp/minigame').glob('ovr-bird-throwaway-*'))), 1)
