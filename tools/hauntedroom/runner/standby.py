from __future__ import annotations

import asyncio
from collections.abc import Mapping
from pathlib import Path

from hauntedroom import settings
from hauntedroom.actions.models import Action
from hauntedroom.core.browser_hook import (
    reinject_hotkey_listener,
    start_hotkey_listener,
)
from hauntedroom.core.runtime import save_live_screenshot
from hauntedroom.core.terminal import BLUE, GREEN, ORANGE, YELLOW, colorize
from hauntedroom.runner.ads_free import handle_ads_free_command
from hauntedroom.runner.commands import FlowCommand
from hauntedroom.runner.speed_control import BattleSpeedController
from hauntedroom.runner.terminal_input import REINJECT_COMMAND, TerminalInput
from hauntedroom.screen_detect import ScreenName, detect_current_screen

START_AUTO_HOTKEY_ACTIONS = frozenset(
    {
        "pause_resume",
        "pause_at_boss",
        "pause_at_final_boss",
        "stop",
        "screenshot",
    }
)


def validate_start_auto_hotkeys(hotkeys: Mapping[str, str]) -> dict[str, str]:
    """Validate and copy the configurable auto-map control mapping."""
    configured_actions = set(hotkeys)
    if configured_actions != START_AUTO_HOTKEY_ACTIONS:
        missing = sorted(START_AUTO_HOTKEY_ACTIONS - configured_actions)
        unknown = sorted(configured_actions - START_AUTO_HOTKEY_ACTIONS)
        raise ValueError(
            "START_AUTO_HOTKEYS must contain exactly the supported actions; "
            f"missing={missing}, unknown={unknown}."
        )

    configured_keys = list(hotkeys.values())
    invalid_keys = sorted(
        [key for key in configured_keys if key not in tuple("0123456789")],
        key=repr,
    )
    if invalid_keys:
        raise ValueError(
            "START_AUTO_HOTKEYS values must be digit strings from '0' to '9'; "
            f"invalid={invalid_keys}."
        )
    if len(set(configured_keys)) != len(configured_keys):
        raise ValueError("START_AUTO_HOTKEYS cannot assign one digit twice.")

    return dict(hotkeys)


def format_start_auto_hotkeys(hotkeys: Mapping[str, str]) -> str:
    return (
        f"    Shift+{hotkeys['pause_resume']} pause/resume\n"
        f"    Shift+{hotkeys['pause_at_boss']} pause at boss\n"
        f"    Shift+{hotkeys['pause_at_final_boss']} pause at final boss\n"
        f"    Shift+{hotkeys['screenshot']} screenshot\n"
        f"    Shift+{hotkeys['stop']} stop"
    )


def format_start_auto_control_guide(hotkeys: Mapping[str, str]) -> str:
    return (
        "Auto-map controls:\n"
        f"  Shift+{hotkeys['pause_resume']} pause/resume\n"
        f"  Shift+{hotkeys['pause_at_boss']} pause at boss\n"
        f"  Shift+{hotkeys['pause_at_final_boss']} pause at final boss\n"
        f"  Shift+{hotkeys['screenshot']} screenshot\n"
        f"  Shift+{hotkeys['stop']} stop"
    )


def format_flow_menu(flow_commands: Mapping[str, FlowCommand]) -> str:
    return "\n".join(
        f"  Shift+{command.key}    {command.menu_label}"
        for command in flow_commands.values()
    )


def start_resolved_flow(command, page, resolved, stop_event, debug: bool):
    print(f"Starting {command.name} flow...", flush=True)
    return asyncio.create_task(resolved.run(page, stop_event, debug))


async def handle_control_command(
    command: str,
    page,
    flow_task,
    stop_event,
    current_command: FlowCommand | None,
    start_auto_hotkeys: Mapping[str, str] | None = None,
) -> bool:
    if (
        current_command is not None
        and current_command.key.lower() == "t"
        and command.lower() == "t"
        and flow_task is not None
    ):
        if stop_event.is_paused:
            stop_event.resume()
            print(
                colorize("Custom train flow resumed.", BLUE),
                flush=True,
            )
        else:
            stop_event.pause()
            print(
                colorize(
                    "Custom train flow paused. "
                    "Press Shift+T to resume or Shift+0 to stop.",
                    ORANGE,
                ),
                flush=True,
            )
        return True

    if (
        current_command is not None
        and current_command.uses_automap_controls
        and flow_task is not None
    ):
        hotkeys = (
            start_auto_hotkeys
            if start_auto_hotkeys is not None
            else validate_start_auto_hotkeys(settings.START_AUTO_HOTKEYS)
        )
        action = next(
            (name for name, key in hotkeys.items() if key == command),
            None,
        )

        if action == "stop":
            print("Stopping current flow...", flush=True)
            stop_event.set()
            return True

        if action == "screenshot":
            await save_live_screenshot(page)
            print("Current flow continues.", flush=True)
            return True

        if action == "pause_resume":
            if stop_event.is_paused:
                stop_event.resume()
                print(
                    colorize("Auto-map flow resumed.", BLUE),
                    flush=True,
                )
            else:
                stop_event.pause()
                print(
                    colorize(
                        "Auto-map flow paused. "
                        f"Press Shift+{hotkeys['pause_resume']} to resume or "
                        f"Shift+{hotkeys['stop']} to stop.",
                        ORANGE,
                    ),
                    flush=True,
                )
            return True

        if action == "pause_at_boss":
            if stop_event.pause_at_next_boss(final_only=False):
                print(
                    colorize(
                        "Auto-map flow will pause at the next boss.", YELLOW
                    ),
                    flush=True,
                )
            return True

        if action == "pause_at_final_boss":
            if stop_event.pause_at_next_boss(final_only=True):
                print(
                    colorize(
                        "Auto-map flow will pause at the final boss.", YELLOW
                    ),
                    flush=True,
                )
            return True

        # While start-auto owns the runner, unmapped Shift+digit commands are
        # intentionally ignored.
        return True

    if (
        command == "1"
        and flow_task is not None
        and current_command is not None
        and current_command.stops_on_repeat_screen_hotkey
    ):
        print("Stopping current flow...", flush=True)
        stop_event.set()
        return True

    if command == "0":
        if flow_task is None:
            print(colorize("Runner is already idle.", ORANGE), flush=True)
        else:
            print("Stopping current flow...", flush=True)
            stop_event.set()
        return True

    if command == "8":
        await save_live_screenshot(page)
        if flow_task is None:
            print(colorize("Runner idle.", ORANGE), flush=True)
        else:
            print("Current flow continues.", flush=True)
        return True

    return False


def finish_flow_task(flow_task) -> None:
    try:
        flow_task.result()
    except Exception as error:
        print(f"Flow failed; runner is idle: {error}", flush=True)


async def run_standby_controller(
    page,
    actions: list[Action],
    flow_commands: Mapping[str, FlowCommand],
    dev_reload: bool = False,
    debug: bool = False,
    actions_path: Path | None = None,
    screen_flow_commands: Mapping[ScreenName, FlowCommand] | None = None,
) -> None:
    if screen_flow_commands is None:
        # Keep callers which inject only the public command table working while
        # the production entrypoint passes this mapping explicitly.
        from hauntedroom.runner.default_commands import SCREEN_FLOW_COMMANDS

        screen_flow_commands = SCREEN_FLOW_COMMANDS

    start_auto_hotkeys = validate_start_auto_hotkeys(settings.START_AUTO_HOTKEYS)
    command_queue: asyncio.Queue[str] = asyncio.Queue()
    await start_hotkey_listener(page, command_queue)
    flow_task = None
    stop_event = None
    current_command = None
    speed_controller = BattleSpeedController(
        page,
        remember_maps=lambda: bool(
            flow_task is not None
            and not flow_task.done()
            and current_command is not None
            and (
                current_command.uses_automap_controls
                or current_command.key == "spawn_exit_lvup"
            )
        ),
    )
    print(
        colorize(
            "\n"
            "Haunted Room runner ready\n"
            "-------------------------\n"
            f"{format_flow_menu(flow_commands)}\n"
            "  Shift+1    Detect screen and run its flow\n"
            "  Shift+8    Capture screenshot\n"
            "  Shift+0    Stop current flow\n"
            "  Shift+]    Campaign speed x2.2 (POC)\n"
            "  Shift+'    Battle speed +0.3 (POC)\n"
            "  Shift+[    Restore speed + forget auto-map speed\n"
            "  Shift+A    Ads free + battle X2/AI unlock on (also in terminal)\n"
            "  Shift+D    Ads free + battle X2/AI unlock off (also in terminal)\n"
            "  During auto-map/start-auto:\n"
            f"{format_start_auto_hotkeys(start_auto_hotkeys)}\n"
            "  Ctrl+C     Close runner\n"
            "-------------------------\n"
            f"{colorize('Runner idle.', ORANGE)}",
            BLUE,
        ),
        flush=True,
    )

    command_task = asyncio.create_task(command_queue.get())
    terminal_input = TerminalInput(asyncio.get_running_loop(), command_queue)
    try:
        terminal_input.start()
        while True:
            wait_for = {command_task}
            if flow_task is not None:
                wait_for.add(flow_task)

            done, _ = await asyncio.wait(wait_for, return_when=asyncio.FIRST_COMPLETED)

            if flow_task is not None and flow_task in done:
                finish_flow_task(flow_task)
                flow_task = None
                stop_event = None
                current_command = None
                print(colorize("Runner idle.", ORANGE), flush=True)

            if command_task not in done:
                continue

            command_key = command_task.result()
            command_task = asyncio.create_task(command_queue.get())

            if command_key == REINJECT_COMMAND:
                await reinject_hotkey_listener(page)
                continue

            # Speed is independent of the flow owner, so it works idle or mid-flow.
            try:
                if await speed_controller.handle_command(command_key):
                    continue
            except Exception as error:
                print(f"[speed] command failed: {error}", flush=True)
                continue

            try:
                if await handle_ads_free_command(page, command_key):
                    continue
            except Exception as error:
                print(f"[ads] command failed: {error}", flush=True)
                continue

            if command_key == "1" and flow_task is None:
                screen = await detect_current_screen(page)
                command = screen_flow_commands.get(screen)
                if command is None:
                    print(
                        colorize(
                            f"[autoswitch] screen={screen.value}; no flow started.",
                            GREEN,
                        ),
                        flush=True,
                    )
                    continue

                print(
                    colorize(
                        f"[autoswitch] screen={screen.value} -> {command.name}",
                        GREEN,
                    ),
                    flush=True,
                )
            else:
                command = flow_commands.get(command_key)

            if await handle_control_command(
                command_key,
                page,
                flow_task,
                stop_event,
                current_command,
                start_auto_hotkeys,
            ):
                continue

            if command_key == "1" and flow_task is not None:
                print(
                    "Runner busy; press Shift+0 before using Shift+1.",
                    flush=True,
                )
                continue

            if command is None:
                print(f"Shift+{command_key}: no flow configured.", flush=True)
                continue

            if flow_task is not None:
                print(
                    f"Runner busy; press Shift+0 before starting Shift+{command_key}.",
                    flush=True,
                )
                continue

            try:
                resolved = command.resolve(actions, dev_reload, actions_path)
                if command.uses_automap_controls:
                    start_auto_hotkeys = validate_start_auto_hotkeys(
                        settings.START_AUTO_HOTKEYS
                    )
            except Exception as error:
                print(f"Dev reload failed; runner remains idle: {error}", flush=True)
                continue

            stop_event = command.control_factory()
            current_command = command
            actions = resolved.actions
            if command.uses_automap_controls:
                print(
                    colorize(
                        format_start_auto_control_guide(start_auto_hotkeys),
                        BLUE,
                    ),
                    flush=True,
                )
            flow_task = start_resolved_flow(
                command,
                page,
                resolved,
                stop_event,
                debug,
            )
    finally:
        await asyncio.gather(
            speed_controller.disable("runner closing"), return_exceptions=True
        )
        terminal_input.close()
        command_task.cancel()
        await asyncio.gather(command_task, return_exceptions=True)
        if flow_task is not None:
            assert stop_event is not None
            stop_event.set()
            await asyncio.gather(flow_task, return_exceptions=True)
