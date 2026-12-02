import importlib.util
import math
from pathlib import Path
from unittest import TestCase

PATH = Path(__file__).resolve().parents[1] / 'mini-script/tower-runtime/tower_runtime.py'
spec = importlib.util.spec_from_file_location('tower_runtime', PATH)
tower = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tower)


def state(**changes):
    s = dict(now=10000., angle=.4, rope=430., hx=0., hy=600.,
             w=400., h=100., height=1000., lx=0., ly=-200.,
             sum=0., bias=0., fps=60., frameMs=1000 / 60, n=0)
    s.update(changes)
    return s


class RuntimePlannerTest(TestCase):
    def test_first_center_crossing_without_observation_cycle(self):
        s = state()
        p = tower.plan(s)
        expected = math.ceil((s['now'] + 20) / (400 * math.pi)) * 400 * math.pi
        self.assertAlmostEqual(p['at'], expected, places=4)
        self.assertAlmostEqual(p['x'], 0, places=4)
        self.assertLess(p['at'] - s['now'], 400 * math.pi)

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
            self.assertAlmostEqual(p['x'], -s['sum'], places=4)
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
            self.assertLess(abs(s['sum']), 2.01)

    def test_unreachable_or_invalid_state_refuses_tap(self):
        with self.assertRaises(RuntimeError):
            tower.plan(state(lx=500))
        for changes in ({'fps': 2}, {'angle': float('nan')}, {'frameMs': 0}):
            with self.assertRaises(ValueError):
                tower.plan(state(**changes))
