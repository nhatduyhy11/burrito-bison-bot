from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Union

from hauntedroom.actions.builder import (
    build_spawn_exit_lvup_actions,
    build_start_battle_actions,
)
from hauntedroom.actions.models import Action
from hauntedroom.core.runtime import FlowControl
from hauntedroom.flows.automap_support.map.model_state import MapRunState

FlowStarter = Callable[[object, object, bool], Awaitable[object]]
FlowResolver = Callable[[list[Action], bool, Optional[Path]], "ResolvedFlow"]
ControlFactory = Callable[[], Union[asyncio.Event, FlowControl]]


@dataclass(frozen=True)
class ResolvedFlow:
    actions: list[Action]
    run: FlowStarter


@dataclass(frozen=True)
class FlowCommand:
    key: str
    name: str
    menu_label: str
    resolve: FlowResolver
    control_factory: ControlFactory = asyncio.Event
    uses_automap_controls: bool = False
    stops_on_repeat_screen_hotkey: bool = False


def build_flow_commands(reload_policy, start_auto_flow) -> dict[str, FlowCommand]:
    def resolve_spawn_exit_lvup(
        _actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        action_runner = reload_policy.get_action_runner(dev_reload)
        spawn_exit_lvup_actions = build_spawn_exit_lvup_actions()

        async def run(page, stop_event, _debug: bool):
            return await action_runner(
                page,
                spawn_exit_lvup_actions,
                loop_count=None,
                stop_event=stop_event,
                loop_label="spawn_exit_lvup loop",
            )

        return ResolvedFlow(spawn_exit_lvup_actions, run)

    def resolve_automap(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        automap_runtime = reload_policy.get_automap_runtime(dev_reload)

        async def run(page, stop_event, debug: bool):
            run_state = MapRunState()
            return await automap_runtime.automap_flow(
                page,
                stop_event,
                debug=debug,
                run_state=run_state,
            )

        return ResolvedFlow(actions, run)

    def resolve_start_auto(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        automap_runtime = reload_policy.get_automap_runtime(dev_reload)
        start_actions = build_start_battle_actions()

        async def run(page, stop_event, debug: bool):
            run_state = MapRunState()
            return await start_auto_flow.run_start_automap_loop(
                page,
                start_actions,
                automap_runtime.automap_flow,
                stop_event,
                automap_runtime.action_runner,
                debug,
                run_state=run_state,
            )

        return ResolvedFlow(actions, run)

    def resolve_train(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        automap_runtime = reload_policy.get_automap_runtime(dev_reload)
        train_flow = reload_policy.get_train_flow(dev_reload)

        async def run(page, stop_event, debug: bool):
            run_state = MapRunState()
            return await train_flow(
                page,
                automap_runtime.automap_flow,
                stop_event,
                debug,
                run_state=run_state,
                loop=True,
            )

        return ResolvedFlow(actions, run)

    def resolve_train_ad_exit(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        train_ad_exit_flow = reload_policy.get_train_ad_exit_flow(dev_reload)

        async def run(page, stop_event, debug: bool):
            return await train_ad_exit_flow(
                page,
                stop_event,
                debug,
            )

        return ResolvedFlow(actions, run)

    def resolve_train_exit_immediately(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        train_ad_exit_flow = reload_policy.get_train_ad_exit_flow(dev_reload)

        async def run(page, stop_event, debug: bool):
            return await train_ad_exit_flow(
                page,
                stop_event,
                debug,
                pet_and_ad=False,
            )

        return ResolvedFlow(actions, run)

    def resolve_json_actions(
        actions: list[Action],
        dev_reload: bool,
        actions_path: Path | None,
    ) -> ResolvedFlow:
        if actions_path is None:
            raise ValueError("Shift+5 requires an action JSON path.")
        action_runner = reload_policy.get_action_runner(dev_reload)
        actions = reload_policy.load_actions(actions_path)
        print(f"Actions loaded from {actions_path}.", flush=True)

        async def run(page, stop_event, _debug: bool):
            return await action_runner(
                page,
                actions,
                loop_count=None,
                stop_event=stop_event,
            )

        return ResolvedFlow(actions, run)

    def resolve_research(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        research_flow = reload_policy.get_research_flow(dev_reload)

        async def run(page, stop_event, _debug: bool):
            return await research_flow(page, stop_event)

        return ResolvedFlow(actions, run)

    def resolve_artifact(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        artifact_flow = reload_policy.get_artifact_flow(dev_reload)

        async def run(page, stop_event, _debug: bool):
            return await artifact_flow(page, stop_event)

        return ResolvedFlow(actions, run)

    def resolve_diamond_collection(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        diamond_collection_flow = reload_policy.get_diamond_collection_flow(
            dev_reload
        )

        async def run(page, stop_event, _debug: bool):
            return await diamond_collection_flow(page, stop_event)

        return ResolvedFlow(actions, run)

    def resolve_exp_available(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        exp_available_flow = reload_policy.get_exp_available_flow(dev_reload)

        async def run(page, stop_event, _debug: bool):
            return await exp_available_flow(page, stop_event)

        return ResolvedFlow(actions, run)

    def resolve_hero_up_available(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        hero_up_available_flow = reload_policy.get_hero_up_available_flow(dev_reload)

        async def run(page, stop_event, _debug: bool):
            return await hero_up_available_flow(page, stop_event)

        return ResolvedFlow(actions, run)

    def lobby_resolver(flow_name: str) -> FlowResolver:
        def resolve(
            actions: list[Action],
            dev_reload: bool,
            _actions_path: Path | None,
        ) -> ResolvedFlow:
            flow = getattr(reload_policy.get_lobby_rewards_module(dev_reload), flow_name)

            async def run(page, stop_event, _debug: bool):
                return await flow(page, stop_event)

            return ResolvedFlow(actions, run)

        return resolve

    def resolve_new_account(
        actions: list[Action],
        dev_reload: bool,
        _actions_path: Path | None,
    ) -> ResolvedFlow:
        automap_runtime = reload_policy.get_automap_runtime(dev_reload)
        new_account_flow = reload_policy.get_new_account_flow(dev_reload)

        async def run(page, stop_event, debug: bool):
            run_state = MapRunState()
            return await new_account_flow(
                page,
                automap_runtime.automap_flow,
                stop_event,
                debug,
                run_state=run_state,
            )

        return ResolvedFlow(actions, run)

    return {
        "spawn_exit_lvup": FlowCommand(
            "spawn_exit_lvup",
            "spawn_exit_lvup loop",
            "Spawn / exit / level-up loop",
            resolve_spawn_exit_lvup,
        ),
        "automap": FlowCommand(
            "automap",
            "auto-map battle",
            "Auto-map battle",
            resolve_automap,
            control_factory=FlowControl,
            uses_automap_controls=True,
        ),
        "start_auto": FlowCommand(
            "start_auto",
            "start-auto loop",
            "Start-auto loop / pause at final boss",
            resolve_start_auto,
            control_factory=FlowControl,
            uses_automap_controls=True,
        ),
        "train": FlowCommand(
            "train",
            "train then auto-battle",
            "Train mode then auto-battle",
            resolve_train,
        ),
        "train_ad_exit": FlowCommand(
            "train_ad_exit",
            "train ad exit loop",
            "Train ad exit loop",
            resolve_train_ad_exit,
            control_factory=FlowControl,
        ),
        "train_exit_immediately": FlowCommand(
            "train_exit_immediately",
            "train immediate exit loop",
            "Train enter then exit immediately",
            resolve_train_exit_immediately,
            control_factory=FlowControl,
        ),
        "exp_available": FlowCommand(
            "exp_available",
            "EXP available",
            "EXP available",
            resolve_exp_available,
            stops_on_repeat_screen_hotkey=True,
        ),
        "hero_up_available": FlowCommand(
            "hero_up_available",
            "hero breakthrough available",
            "Hero breakthrough available",
            resolve_hero_up_available,
            stops_on_repeat_screen_hotkey=True,
        ),
        "json_actions": FlowCommand(
            "json_actions",
            "JSON action loop",
            "Run JSON actions in a loop",
            resolve_json_actions,
        ),
        "research": FlowCommand(
            "research",
            "research",
            "Research",
            resolve_research,
            stops_on_repeat_screen_hotkey=True,
        ),
        "artifact": FlowCommand(
            "artifact",
            "artifact",
            "Artifact",
            resolve_artifact,
            stops_on_repeat_screen_hotkey=True,
        ),
        "diamond_collection": FlowCommand(
            "diamond_collection",
            "diamond collection",
            "Diamond collection",
            resolve_diamond_collection,
            stops_on_repeat_screen_hotkey=True,
        ),
        "claim_mail": FlowCommand(
            "claim_mail",
            "claim mail",
            "Claim all mail",
            lobby_resolver("run_claim_mail_flow"),
            control_factory=FlowControl,
        ),
        "claim_afk": FlowCommand(
            "claim_afk",
            "claim AFK reward",
            "Claim AFK reward",
            lobby_resolver("run_claim_afk_flow"),
            control_factory=FlowControl,
        ),
        "lobby_rewards": FlowCommand(
            "lobby_rewards",
            "lobby rewards",
            "Claim mail and AFK reward",
            lobby_resolver("run_lobby_rewards_flow"),
            control_factory=FlowControl,
        ),
        "new_account": FlowCommand(
            "new_account",
            "new-account setup then auto-map",
            "New-account setup then auto-map",
            resolve_new_account,
            control_factory=FlowControl,
            uses_automap_controls=True,
        ),
    }
