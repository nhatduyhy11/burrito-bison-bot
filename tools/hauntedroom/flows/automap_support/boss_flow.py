"""Boss policy orchestration for the auto-map battle flow."""
from __future__ import annotations

from dataclasses import dataclass

import cv2
from cv2.typing import MatLike

from hauntedroom.core.terminal import ORANGE, YELLOW, colorize

EXIT_CLICK_TEMPLATE_THRESHOLD = 0.90
PAUSE_CONFIRM_POLL_MS = 200


@dataclass(frozen=True)
class BossCriticalOutcome:
    handled: bool
    final_boss_pet_deployed: bool | None = None
    boss_detection_logged: bool = False
    final_boss_detected: bool = False


async def handle_boss_critical(
    page,
    stop_event,
    frame_bgr: MatLike,
    frame_gray: MatLike,
    *,
    boss_hp_template: MatLike,
    exit_click_template: MatLike,
    exit_click_template_name: str,
    final_boss_pet_deployed: bool,
    boss_detection_logged: bool,
    find_boss_health_bar_fn,
    boss_progress_is_full_fn,
    find_template_fn,
    find_pause_exit_button_fn,
    deploy_boss_pet_fn,
    click_fn,
    capture_page_bgr_fn,
    wait_for_flow_timeout_fn,
) -> BossCriticalOutcome:
    match = find_boss_health_bar_fn(frame_gray, boss_hp_template)
    if match is None:
        return BossCriticalOutcome(False, boss_detection_logged=False)

    x, y, score = match
    is_final_boss = boss_progress_is_full_fn(frame_bgr)
    boss_kind = "Final boss" if is_final_boss else "Mini-boss"
    should_log_detection = not boss_detection_logged
    if should_log_detection:
        detection_message = (
            f"{boss_kind} HP entered upper search region at {x},{y}, "
            f"score={score:.3f}."
        )
        print(
            colorize(detection_message, ORANGE)
            if is_final_boss
            else colorize(detection_message, YELLOW),
            flush=True,
        )

    boss_pause_matches = getattr(stop_event, "boss_pause_matches", None)
    pause_for_detected_boss = getattr(
        stop_event,
        "pause_for_detected_boss",
        None,
    )
    if (
        boss_pause_matches is not None
        and pause_for_detected_boss is not None
        and boss_pause_matches(is_final_boss=is_final_boss)
    ):
        pause_frame_bgr = frame_bgr
        pause_frame_gray = frame_gray
        while find_pause_exit_button_fn(pause_frame_bgr) is None:
            try:
                pause_match = find_template_fn(
                    pause_frame_gray,
                    exit_click_template,
                    exit_click_template_name,
                )
            except Exception as error:  # noqa: BLE001 - isolate failures at the recovery boundary
                print(
                    f"Game pause detection failed for {boss_kind}: {error}; "
                    "will retry.",
                    flush=True,
                )
                pause_match = None

            if pause_match is not None:
                exit_x, exit_y, exit_score = pause_match
                if exit_score < EXIT_CLICK_TEMPLATE_THRESHOLD:
                    print(
                        f"Game pause button was not found for {boss_kind} "
                        f"(score={exit_score:.3f}); will retry.",
                        flush=True,
                    )
                else:
                    print(
                        f"Clicking game pause at {exit_x},{exit_y} for "
                        f"{boss_kind}; waiting for pause popup confirmation.",
                        flush=True,
                    )
                    try:
                        await click_fn(page, exit_x, exit_y)
                    except Exception as error:  # noqa: BLE001 - isolate failures at the recovery boundary
                        print(
                            f"Game pause click failed for {boss_kind}: {error}; "
                            "will retry.",
                            flush=True,
                        )

            if not await wait_for_flow_timeout_fn(
                page,
                PAUSE_CONFIRM_POLL_MS,
                stop_event,
            ):
                return BossCriticalOutcome(
                    True,
                    boss_detection_logged=True,
                    final_boss_detected=is_final_boss,
                )
            pause_frame_bgr = await capture_page_bgr_fn(page)
            pause_frame_gray = cv2.cvtColor(
                pause_frame_bgr,
                cv2.COLOR_BGR2GRAY,
            )

        print(
            f"Game pause popup confirmed for {boss_kind}.",
            flush=True,
        )
        if pause_for_detected_boss(is_final_boss=is_final_boss):
            print(
                colorize(
                    f"Auto-map flow paused at {boss_kind.lower()}.", YELLOW
                ),
                flush=True,
            )
        return BossCriticalOutcome(
            True,
            boss_detection_logged=True,
            final_boss_detected=is_final_boss,
        )

    if is_final_boss and not final_boss_pet_deployed:
        deployed = await deploy_boss_pet_fn(
            page,
            boss_position=(x, y),
            frame_bgr=frame_bgr,
            stop_event=stop_event,
        )
        return BossCriticalOutcome(
            True,
            final_boss_pet_deployed=deployed,
            boss_detection_logged=True,
            final_boss_detected=True,
        )

    return BossCriticalOutcome(
        False,
        boss_detection_logged=True,
        final_boss_detected=is_final_boss,
    )
