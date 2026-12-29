"""Execute the injected scripts, including event ownership gates, in a JS runtime."""
import json
import subprocess
import sys
from pathlib import Path
from unittest import TestCase

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from hauntedroom.control_events.battle_speed import APPLY_SCRIPT, RESTORE_SCRIPT


class BattleSpeedScriptTest(TestCase):
    def test_map_resume_and_ownership_guards(self):
        harness = PROJECT_ROOT / "tests/fixtures/control_events/battle_speed/guards.js"
        result = subprocess.run(
            ["node", str(harness)],
            input=json.dumps({"apply": APPLY_SCRIPT, "restore": RESTORE_SCRIPT}),
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("speed guards passed", result.stdout)
