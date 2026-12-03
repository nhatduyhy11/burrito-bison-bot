import importlib.util
import math
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock

PATH = Path(__file__).resolve().parents[1] / 'mini-script/tower-runtime/tower_runtime.py'
spec = importlib.util.spec_from_file_location('tower_runtime', PATH)
assert spec is not None and spec.loader is not None
tower = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tower)


def state(**changes):
    s = {'now': 10000., 'angle': .4, 'rope': 430., 'hx': 0., 'hy': 600.,
             'w': 400., 'h': 100., 'height': 1000., 'lx': 0., 'ly': -200.,
             'sum': 0., 'bias': 0., 'fps': 60., 'frameMs': 1000 / 60, 'n': 0}
    s.update(changes)
    return s


class RuntimePlannerTest(TestCase):
    def test_first_safe_window_before_exact_center_without_observation_cycle(self):
        s = state(now=10500.)
        p = tower.plan(s)
        center = math.ceil(s['now'] / (400 * math.pi)) * 400 * math.pi
        self.assertGreater(p['at'], s['now'])
        self.assertLess(p['at'], center)
        self.assertLessEqual(abs(p['x']), .08 * s['w'] + 1e-5)
        self.assertLess(p['at'] - s['now'], 400 * math.pi)

    def test_readiness_just_past_center_releases_now_instead_of_another_swing(self):
        s = state(now=8 * 400 * math.pi + 45)
        p = tower.plan(s)
        self.assertTrue(p['immediate'])
        self.assertEqual(p['at'], s['now'])
        self.assertLess(abs(p['x'] + s['sum']), .08 * s['w'])

    def test_idle_and_result_are_observed_until_user_starts_without_clicks(self):
        page = MagicMock()
        page.is_closed.return_value = False
        states = [{}, {'started': False, 'start': {'x': 20, 'y': 30}},
                  {'started': False, 'result': True, 'nav': {'x': 50, 'y': 60}},
                  {'started': True, 'failed': 0, 'code': 1311332, 'n': 0}]
        read = MagicMock(side_effect=[(s, 0) for s in states])
        record = MagicMock()
        self.assertEqual(tower.wait_for_round(page, read, 1, record), states[-1])
        page.mouse.click.assert_not_called()
        self.assertEqual(page.wait_for_timeout.call_count, 3)
        record.assert_called_once_with('detected_start', state=states[-1])

    def test_discrete_drift_matches_frame_loop_at_varied_fps(self):
        for fps in (30, 60, 120):
            s = state(n=25, bias=-1500., fps=fps, frameMs=1000 / fps)
            for count in (1, 10, 50):
                expected = sum(.004 * s['bias'] * math.cos(
                    (s['now'] + (i + 1) * s['frameMs']) / 200) for i in range(count))
                self.assertAlmostEqual(tower.drift(s, s['now'] + count * s['frameMs']), expected)
        self.assertEqual(tower.drift(state(n=4, bias=999), 15000), 0)

    def test_bias_uses_release_sum_and_predicts_landing(self):
        for sign in (-1, 1):
            s = state(n=30, sum=sign * 35., bias=sign * 210., lx=sign * 20.)
            p = tower.plan(s)
            self.assertLessEqual(abs(p['x'] + s['sum']), .08 * s['w'] + 1e-5)
            self.assertLess(abs(p['x'] - p['line']), .4 * s['w'])
            self.assertGreater(p['fall'], 0)
            self.assertAlmostEqual(p['line'], s['lx'] + tower.drift(s, p['at'] + p['fall']))

    def test_repeated_landing_error_does_not_accumulate_in_sum(self):
        s = state(n=5, sum=8.)
        for n in range(5, 205):
            s.update(n=n, bias=n * s['sum'] / 5)
            p = tower.plan(s)
            # Inject a consistent real-click error. Fresh runtime sum corrects it next floor.
            release = p['x'] + 2
            s.update(now=p['at'] + p['fall'] + 1100, lx=release, sum=s['sum'] + release)
            self.assertLessEqual(abs(s['sum']), .08 * s['w'] + 2.01)

    def test_unreachable_state_returns_best_effort_instead_of_raising(self):
        # Raising used to close the browser mid-round, which loses the score.
        p = tower.plan(state(lx=500))
        self.assertFalse(p['safe'])
        self.assertLess(p['margin'], 0)
        self.assertLess(p['at'] - 10000., 2608)

    def test_invalid_snapshot_is_rejected_for_reread(self):
        for changes in ({'fps': 2}, {'angle': float('nan')}, {'frameMs': 0}):
            with self.assertRaises(ValueError):
                tower.plan(state(**changes))

    def test_sum_tolerance_shrinks_with_floor_count(self):
        self.assertAlmostEqual(tower.tolerance_for(state(n=0)), .08 * 400)
        self.assertAlmostEqual(tower.tolerance_for(state(n=99)), 8.)
        self.assertAlmostEqual(tower.tolerance_for(state(n=1000)), 8.)
        p = tower.plan(state(n=200, sum=20., bias=800.))
        self.assertTrue(p['safe'])
        self.assertLessEqual(abs(p['residual']), 8. + 1e-5)

    def test_wall_guard_reserves_release_error(self):
        # Planned residual 0 still has to leave room for ~10px real error times n.
        # n=2500: a 10px reserve alone means ~240px of sway, more than the 159px of room.
        s = state(n=2500, fps=30., frameMs=1000 / 30, w=382.)
        p = tower.plan(s)
        self.assertFalse(p['safe'])
        self.assertTrue(tower.plan(state(n=200, fps=30., frameMs=1000 / 30, w=382.))['safe'])
