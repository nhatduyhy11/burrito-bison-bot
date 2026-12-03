"""Loaded image resources used by auto-map."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from cv2.typing import MatLike

from hauntedroom.core.template_matching import load_template
from hauntedroom.flows.automap_support.vision.template_config import AutomapConfig

TemplateLoader = Callable[[Path], MatLike]


@dataclass
class AutomapTemplates:
    lv_up: MatLike
    built: MatLike
    lv_spin: MatLike
    map_end: MatLike
    win_reward: MatLike
    reward_list_title: MatLike
    daily_first_win_header: MatLike
    daily_first_win_checkbox: MatLike
    daily_first_win_checked: MatLike
    boss_hp: MatLike
    start_home: MatLike
    exit_click: MatLike
    map_blockers: tuple[tuple[Path, MatLike], ...]
    hero_levelup: dict[Path, MatLike]

    @classmethod
    def load(
        cls,
        config: AutomapConfig,
        *,
        load_template_fn: TemplateLoader | None = None,
    ) -> AutomapTemplates:
        """Load one independent template set for a flow."""
        loader = load_template_fn or load_template
        return cls(
            lv_up=loader(config.lv_up_template_path),
            built=loader(config.built_template_path),
            lv_spin=loader(config.lv_spin_template_path),
            map_end=loader(config.map_end_template_path),
            win_reward=loader(config.win_reward_template_path),
            reward_list_title=loader(config.reward_list_title_template_path),
            daily_first_win_header=loader(
                config.daily_first_win_header_template_path
            ),
            daily_first_win_checkbox=loader(
                config.daily_first_win_checkbox_template_path
            ),
            daily_first_win_checked=loader(
                config.daily_first_win_checked_template_path
            ),
            boss_hp=loader(config.boss_hp_template_path),
            start_home=loader(config.start_home_template_path),
            exit_click=loader(config.exit_click_template_path),
            map_blockers=tuple(
                (path, loader(path))
                for path in config.map_blocker_template_paths
            ),
            hero_levelup={
                path: loader(path) for path in config.hero_levelup_template_paths
            },
        )
