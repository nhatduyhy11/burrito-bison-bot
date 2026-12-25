import ast
from pathlib import Path
from unittest import TestCase

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "tools" / "hauntedroom"


def internal_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return {module for module in modules if module.startswith("hauntedroom")}


class HauntedRoomDependencyTest(TestCase):
    def test_core_is_foundational(self):
        allowed_core_imports = {
            "runtime.py": {"hauntedroom.core.terminal"},
            "template_detection.py": {
                "hauntedroom.core.runtime",
                "hauntedroom.core.template_matching",
                "hauntedroom.core.vision",
            },
        }
        for path in (PACKAGE_DIR / "core").glob("*.py"):
            self.assertEqual(
                internal_imports(path),
                allowed_core_imports.get(path.name, set()),
                path.name,
            )

    def test_only_the_ui_package_imports_qt(self):
        for path in PACKAGE_DIR.rglob("*.py"):
            if path.is_relative_to(PACKAGE_DIR / "ui"):
                continue
            source = path.read_text(encoding="utf-8")
            self.assertNotIn("import PySide6", source, path.name)
            self.assertNotIn("from PySide6", source, path.name)
            self.assertFalse(
                any(name.startswith("hauntedroom.ui") for name in internal_imports(path)),
                path.name,
            )

    def test_actions_do_not_depend_on_flows(self):
        allowed_flow_imports = {
            "hero_select_battle.py": {"hauntedroom.flows.hero_select"},
        }
        for path in (PACKAGE_DIR / "actions").glob("*.py"):
            forbidden = {
                module
                for module in internal_imports(path)
                if module.startswith("hauntedroom.flows")
                and module not in allowed_flow_imports.get(path.name, set())
            }
            self.assertEqual(forbidden, set(), path.name)

    def test_control_events_only_depend_on_core_or_sibling_modules(self):
        for path in (PACKAGE_DIR / "control_events").glob("*.py"):
            forbidden = {
                module
                for module in internal_imports(path)
                if not module.startswith(
                    (
                        "hauntedroom.core",
                        "hauntedroom.control_events",
                        "hauntedroom.settings",
                    )
                )
            }
            self.assertEqual(forbidden, set(), path.name)

    def test_flows_are_independent_from_actions_and_each_other(self):
        allowed_support_imports = {
            "artifact.py": {
                "hauntedroom.flows.artifact_vision",
            },
            "diamond_collection.py": {
                "hauntedroom.flows.diamond_collection_vision",
            },
            "automap.py": {
                "hauntedroom.flows.automap_support.flow",
                "hauntedroom.flows.automap_support.map.lifecycle",
                "hauntedroom.flows.automap_support.map.model_state",
                "hauntedroom.flows.automap_support.templates",
                "hauntedroom.flows.automap_support.upgrade_action",
                "hauntedroom.flows.automap_support.vision.hero_levelup",
                "hauntedroom.flows.automap_support.vision.template_config",
            },
            "autotrain.py": {
                "hauntedroom.flows.train_support.common",
                "hauntedroom.flows.train_support.entry",
                "hauntedroom.flows.train_support.exit_flow",
                "hauntedroom.flows.train_support.hero_selection",
            },
            "new_account.py": {
                "hauntedroom.actions.builder",
                "hauntedroom.actions.runner",
            },
        }
        for path in (PACKAGE_DIR / "flows").glob("*.py"):
            forbidden = {
                module
                for module in internal_imports(path)
                if module.startswith(("hauntedroom.actions", "hauntedroom.flows"))
                and module not in allowed_support_imports.get(path.name, set())
            }
            self.assertEqual(forbidden, set(), path.name)

    def test_train_support_dependencies_are_declared(self):
        allowed_imports = {
            "__init__.py": {
                "hauntedroom.flows.train_support.common",
                "hauntedroom.flows.train_support.entry",
                "hauntedroom.flows.train_support.exit_flow",
                "hauntedroom.flows.train_support.hero_selection",
                "hauntedroom.flows.train_support.pet_and_ad",
                "hauntedroom.flows.train_support.train_end",
            },
            "common.py": {
                "hauntedroom.core.template_matching",
                "hauntedroom.core.vision",
                "hauntedroom.vision.buttons",
            },
            "entry.py": {
                "hauntedroom.core.mouse",
                "hauntedroom.core.runtime",
                "hauntedroom.core.template_matching",
                "hauntedroom.core.vision",
                "hauntedroom.flows.hero_select",
                "hauntedroom.flows.train_support.common",
            },
            "exit_flow.py": {
                "hauntedroom.actions.pause_exit",
                "hauntedroom.core.runtime",
                "hauntedroom.core.template_matching",
                "hauntedroom.core.terminal",
                "hauntedroom.core.vision",
                "hauntedroom.flows.train_support.common",
                "hauntedroom.flows.train_support.entry",
                "hauntedroom.flows.train_support.hero_selection",
                "hauntedroom.flows.train_support.pet_and_ad",
            },
            "hero_selection.py": {
                "hauntedroom.core.mouse",
                "hauntedroom.core.runtime",
                "hauntedroom.core.vision",
                "hauntedroom.flows.automap_support.train_select",
                "hauntedroom.flows.train_support.common",
            },
            "pet_and_ad.py": {
                "hauntedroom.core.mouse",
                "hauntedroom.core.runtime",
                "hauntedroom.core.template_matching",
                "hauntedroom.core.vision",
                "hauntedroom.flows.automap_support.upgrade_action",
                "hauntedroom.flows.train_support.common",
            },
            "train_end.py": {
                "hauntedroom.core.mouse",
                "hauntedroom.core.runtime",
                "hauntedroom.core.template_matching",
                "hauntedroom.core.terminal",
                "hauntedroom.flows.automap_support.map.model_state",
                "hauntedroom.flows.train_support.common",
                "hauntedroom.vision.buttons",
            },
        }
        train_support_dir = PACKAGE_DIR / "flows" / "train_support"
        paths = list(train_support_dir.glob("*.py"))

        self.assertEqual({path.name for path in paths}, set(allowed_imports))
        for path in paths:
            self.assertEqual(
                internal_imports(path),
                allowed_imports[path.name],
                path.name,
            )

    def test_automap_vision_only_depends_on_core(self):
        vision_dir = PACKAGE_DIR / "flows" / "automap_support" / "vision"
        allowed_non_core_imports = {
            "template_config.py": {
                "hauntedroom.flows.automap_support.vision.hero_levelup",
                "hauntedroom.settings",
            },
        }
        for path in vision_dir.glob("*.py"):
            forbidden = {
                module
                for module in internal_imports(path)
                if not module.startswith("hauntedroom.core")
                and module not in allowed_non_core_imports.get(path.name, set())
            }
            self.assertEqual(forbidden, set(), path.name)

    def test_hero_select_package_only_depends_on_core_and_vision(self):
        hero_select_dir = PACKAGE_DIR / "flows" / "hero_select"
        for path in hero_select_dir.rglob("*.py"):
            forbidden = {
                module
                for module in internal_imports(path)
                if not module.startswith(
                    (
                        "hauntedroom.core",
                        "hauntedroom.vision",
                        "hauntedroom.flows.hero_select",
                    )
                )
            }
            self.assertEqual(forbidden, set(), path.name)

    def test_game_vision_only_depends_on_core(self):
        vision_dir = PACKAGE_DIR / "vision"
        for path in vision_dir.glob("*.py"):
            forbidden = {
                module
                for module in internal_imports(path)
                if not module.startswith("hauntedroom.core")
            }
            self.assertEqual(forbidden, set(), path.name)
