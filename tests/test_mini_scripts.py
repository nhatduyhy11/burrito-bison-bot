import importlib.util
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'mini-script'


def load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MiniScriptTest(TestCase):
    def test_all_cli_entrypoints_import_from_another_directory(self):
        with tempfile.TemporaryDirectory() as cwd:
            for script in SCRIPTS.rglob('*.py'):
                with self.subTest(script=script):
                    result = subprocess.run(
                        [sys.executable, str(script), '--help'],
                        cwd=cwd, capture_output=True, text=True, timeout=15, check=False,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('--profile', result.stdout)

    def test_branch_c_accepts_all_profiles_before_browser_start(self):
        for script, options in [('override.py', ['--target', '1']), ('submit.py', ['--scores', '1'])]:
            module = load_script(f'{Path(script).stem}_profiles', SCRIPTS / 'tower-c' / script)
            for profile in ['pdd', 'pmain', 'throwaway']:
                with self.subTest(script=script, profile=profile), tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    hook = root / 'mini-script/capture/battle-hook.js'
                    hook.parent.mkdir(parents=True)
                    hook.write_text('// test hook')
                    manager = MagicMock()
                    launch = manager.__enter__.return_value.chromium.launch_persistent_context
                    # Stop at browser startup: no real account or browser is touched.
                    launch.side_effect = RuntimeError('browser startup intercepted')
                    argv = [script, '--profile', str(root / profile), *options]
                    # override.py opens the browser through the shared minigame_override module.
                    browser = getattr(module, 'mo', module)
                    with patch.object(module, 'ROOT', root), \
                            patch.object(browser, 'ROOT', root), \
                            patch.object(browser, 'sync_playwright', return_value=manager), \
                            patch.object(sys, 'argv', argv), \
                            self.assertRaisesRegex(RuntimeError, 'browser startup intercepted'):
                        module.main()
                    self.assertEqual(launch.call_args.args[0], str((root / profile).resolve()))

    def test_swing_fit_and_scalar_vector_predictions_agree(self):
        tower = load_script('tower_under_test', SCRIPTS / 'tower-cv/tower_cv.py')
        times = np.linspace(100000, 104000, 100)
        expected = np.array([
            320 + 85 * math.sin(t / 400) - 12 * math.cos(t / 400)
            + 4 * math.sin(3 * t / 400) + 2 * math.cos(3 * t / 400)
            for t in times
        ])
        coef, rms = tower.fit_swing(list(zip(times.tolist(), expected.tolist())))
        self.assertLess(rms, 1e-8)
        np.testing.assert_allclose(coef, (320, 85, -12, 4, 2), atol=1e-8)
        np.testing.assert_allclose(tower.model(coef, times), expected, atol=1e-8)
        self.assertAlmostEqual(tower.model(coef, float(times[30])), float(expected[30]))

    def test_override_keeps_manual_and_cv_launch_modes(self):
        override = load_script('override_under_test', SCRIPTS / 'tower-c/override.py')
        for mode in ['manual', 'cv']:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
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
                argv = ['override.py', '--profile', str(root / 'throwaway'),
                        '--target', '200', '--play', mode, '--games', '2']
                with patch.object(override, 'ROOT', root), \
                        patch.object(override.mo, 'ROOT', root), \
                        patch.object(override.mo, 'sync_playwright', return_value=manager), \
                        patch.object(override.tower_cv, 'Runner') as runner, \
                        patch.object(sys, 'argv', argv):
                    override.main()
                kwargs = launch.call_args.kwargs
                self.assertEqual(kwargs['no_viewport'], mode == 'manual')
                self.assertEqual(kwargs['viewport'], override.tower_cv.VIEW if mode == 'cv' else None)
                if mode == 'cv':
                    self.assertEqual(runner.return_value.play_one.call_count, 2)
                    context.close.assert_called_once()
                else:
                    runner.assert_not_called()
