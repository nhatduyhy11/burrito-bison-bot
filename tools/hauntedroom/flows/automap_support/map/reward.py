"""Map reward handling."""

import time

import cv2
import numpy as np
from cv2.typing import MatLike

from hauntedroom.core.terminal import GREEN, YELLOW, colorize

from .model_state import MapLifecycleStep, MapRewardContext, MapState

WIN_REWARD_TEMPLATE_THRESHOLD = 0.70
WIN_REWARD_RECHECK_MS = 2_000
WIN_REWARD_EMPTY_DELAY_MS = 3_000
# Pre-calculated point below the bed in the supported 640x720 viewport.
# Every reward attempt uses this exact point, independent of template matches.
WIN_REWARD_FOLLOWUP_CLICK = (341, 414)
WIN_REWARD_FOLLOWUP_CLICK_COUNT = 2
# After the first two attempts, keep clicking every few seconds until home
# readiness. After popup confirmation require visible chests to retry.
# The cap counts every hotspot click.
WIN_REWARD_MAX_CLICK_COUNT = 10
REWARD_LIST_TITLE_TEMPLATE_THRESHOLD = 0.90
REWARD_LIST_TITLE_SEARCH_REGION = (180, 200, 460, 300)
# The reward-list panel is a large, stable red surface. Detecting its color and
# geometry avoids using the localized title as the primary confirmation.
REWARD_LIST_PANEL_REGION_RATIO = (117 / 640, 250 / 720, 522 / 640, 476 / 720)
REWARD_LIST_PANEL_MIN_RED_RATIO = 0.50
REWARD_LIST_DISMISS_RATIO = (0.50, 0.33)


def relative_position(
    frame: MatLike,
    position_ratio: tuple[float, float],
) -> tuple[int, int]:
    height, width = frame.shape[:2]
    x_ratio, y_ratio = position_ratio
    return round(width * x_ratio), round(height * y_ratio)


def reward_list_popup_visible(frame_bgr: MatLike) -> bool:
    """Detect the red reward-list panel without matching localized text."""
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
        return False

    height, width = frame_bgr.shape[:2]
    left_ratio, top_ratio, right_ratio, bottom_ratio = (
        REWARD_LIST_PANEL_REGION_RATIO
    )
    left = round(width * left_ratio)
    top = round(height * top_ratio)
    right = round(width * right_ratio)
    bottom = round(height * bottom_ratio)
    panel = frame_bgr[top:bottom, left:right]
    if panel.size == 0:
        return False

    hsv = cv2.cvtColor(panel, cv2.COLOR_BGR2HSV)
    hue = hsv[:, :, 0]
    saturation = hsv[:, :, 1]
    value = hsv[:, :, 2]
    red_pixels = (
        ((hue <= 12) | (hue >= 170))
        & (saturation >= 80)
        & (value >= 35)
    )
    return float(np.mean(red_pixels)) >= REWARD_LIST_PANEL_MIN_RED_RATIO


def _record_confirmed_win(context: MapRewardContext, state: MapState) -> None:
    if state.win_recorded:
        return

    state.win_recorded = True
    if context.on_win is not None:
        state.total_win = context.on_win()
    print(colorize("Reward popup confirmed; win recorded.", GREEN), flush=True)


async def _click_reward(
    context: MapRewardContext, state: MapState, x: int, y: int, *, phase: str,
) -> None:
    started = time.monotonic()
    details = (
        f"phase={phase} point={x},{y} "
        f"attempt={state.reward_followup_click_count}/{WIN_REWARD_MAX_CLICK_COUNT} "
        f"popup_seen={state.reward_list_title_seen}"
    )
    print(f"[reward {started:.3f}] click begin: {details}", flush=True)
    try:
        await context.click_fn(context.page, x, y)
    except Exception as error:
        print(
            f"[reward {time.monotonic():.3f}] click failed: {details}; {error!r}",
            flush=True,
        )
        raise
    print(
        f"[reward {time.monotonic():.3f}] click sent: {details}; "
        f"elapsed_ms={(time.monotonic() - started) * 1000:.1f}; "
        "game response awaits next frame",
        flush=True,
    )


async def _wait_after_reward_click(context: MapRewardContext) -> MapLifecycleStep:
    ready = await context.wait_for_flow_timeout_fn(
        context.page, WIN_REWARD_RECHECK_MS, context.stop_event,
    )
    print(
        f"[reward {time.monotonic():.3f}] post-click wait "
        f"{WIN_REWARD_RECHECK_MS}ms complete; continue={ready}",
        flush=True,
    )
    return MapLifecycleStep.CONTINUE if ready else MapLifecycleStep.STOP


async def handle_win_reward(
    context: MapRewardContext,
    state: MapState,
    frame_gray: MatLike,
) -> MapLifecycleStep:
    if state.reward_click_position is not None:
        return MapLifecycleStep.NOT_HANDLED

    reward_matches = context.find_template_matches_fn(
        frame_gray,
        context.win_reward_template,
        context.win_reward_template_path.name,
        threshold=WIN_REWARD_TEMPLATE_THRESHOLD,
        scales=(1.0,),
    )
    if not reward_matches:
        return MapLifecycleStep.NOT_HANDLED

    match_x, match_y, score = reward_matches[0]
    click_x, click_y = WIN_REWARD_FOLLOWUP_CLICK
    print(
        f"Win reward visual hint found at {match_x},{match_y}, score={score:.3f}; "
        "clicking the fixed reward point below the bed at "
        f"{click_x},{click_y} and checking again in 2s.",
        flush=True,
    )
    state.reward_click_position = (click_x, click_y)
    state.reward_followup_click_count += 1
    await _click_reward(context, state, click_x, click_y, phase="initial")
    return await _wait_after_reward_click(context)


async def handle_reward_list(
    context: MapRewardContext,
    state: MapState,
    frame_bgr: MatLike,
    frame_gray: MatLike,
) -> MapLifecycleStep:
    popup_visible = reward_list_popup_visible(frame_bgr)
    if popup_visible:
        click_x, click_y = relative_position(
            frame_bgr,
            REWARD_LIST_DISMISS_RATIO,
        )
        confirmation = "language-independent red panel"
    else:
        # Compatibility fallback for captures whose panel theme differs from
        # the current red layout. Correctness no longer depends on this text.
        left, top, right, bottom = REWARD_LIST_TITLE_SEARCH_REGION
        title_frame = frame_gray[top:bottom, left:right]
        title_x, title_y, title_score = context.find_template_fn(
            title_frame,
            context.reward_list_title_template,
            context.reward_list_title_template_path.name,
            click_position="top_middle",
            scales=(1.0,),
        )
        popup_visible = title_score >= REWARD_LIST_TITLE_TEMPLATE_THRESHOLD
        if not popup_visible:
            return MapLifecycleStep.NOT_HANDLED
        click_x = left + title_x
        click_y = top + title_y
        confirmation = f"title fallback, score={title_score:.3f}"

    _record_confirmed_win(context, state)
    print(
        f"Reward list confirmed by {confirmation}; clicking "
        f"{click_x},{click_y} and checking again in 2s.",
        flush=True,
    )
    await _click_reward(context, state, click_x, click_y, phase="dismiss-popup")
    state.reward_list_title_seen = True
    state.reward_retry_armed = False
    return await _wait_after_reward_click(context)


async def handle_reward_followup(
    context: MapRewardContext,
    state: MapState,
    frame: MatLike,
) -> MapLifecycleStep:
    if state.reward_followup_click_count >= WIN_REWARD_FOLLOWUP_CLICK_COUNT:
        return MapLifecycleStep.NOT_HANDLED

    next_click = state.reward_followup_click_count + 1
    click_x, click_y = WIN_REWARD_FOLLOWUP_CLICK
    print(
        "Reward popup absent on current frame; waiting 3s then clicking "
        f"the center reward hotspot at {click_x},{click_y} "
        f"({next_click}/{WIN_REWARD_FOLLOWUP_CLICK_COUNT}) before rechecking.",
        flush=True,
    )
    ready = await context.wait_for_flow_timeout_fn(
        context.page,
        WIN_REWARD_EMPTY_DELAY_MS,
        context.stop_event,
    )
    if not ready:
        return MapLifecycleStep.STOP

    state.reward_followup_click_count += 1
    await _click_reward(context, state, click_x, click_y, phase="followup")
    return await _wait_after_reward_click(context)


async def handle_reward_retry(
    context: MapRewardContext,
    state: MapState,
    frame_gray: MatLike,
) -> MapLifecycleStep:
    """Retry the fixed point; after a confirmed popup require visible chests.

    Wait first, then let the lifecycle check popup/blocker/home on a fresh
    frame before clicking, so a popup that opened late is handled first.
    """
    if state.reward_followup_click_count < WIN_REWARD_FOLLOWUP_CLICK_COUNT:
        return MapLifecycleStep.NOT_HANDLED

    # A prior popup confirms the win, not completion of chest collection.
    # Only retry after that popup if a fresh frame still contains chests.
    if state.reward_list_title_seen:
        matches = context.find_template_matches_fn(
            frame_gray,
            context.win_reward_template,
            context.win_reward_template_path.name,
            threshold=WIN_REWARD_TEMPLATE_THRESHOLD,
            scales=(1.0,),
        )
        observation = (
            len(matches), state.reward_followup_click_count, state.reward_retry_armed,
        )
        if observation != state.reward_last_retry_observation:
            state.reward_last_retry_observation = observation
            print(
                f"[reward {time.monotonic():.3f}] recheck after popup: "
                f"chests={len(matches)} best={matches[0] if matches else None} "
                f"attempts={state.reward_followup_click_count} "
                f"retry_armed={state.reward_retry_armed}",
                flush=True,
            )
        if not matches:
            state.reward_retry_armed = False
            return MapLifecycleStep.NOT_HANDLED

    if state.reward_followup_click_count >= WIN_REWARD_MAX_CLICK_COUNT:
        if not state.reward_retry_exhausted_warned:
            state.reward_retry_exhausted_warned = True
            print(
                colorize(
                    "Reward cleanup still pending after "
                    f"{WIN_REWARD_MAX_CLICK_COUNT} clicks; giving up on "
                    "auto-clicking the reward card. Please check the screen.",
                    YELLOW,
                ),
                flush=True,
            )
        return MapLifecycleStep.NOT_HANDLED

    if not state.reward_retry_armed:
        state.reward_retry_armed = True
        print(
            f"[reward {time.monotonic():.3f}] retry waiting "
            f"{WIN_REWARD_EMPTY_DELAY_MS}ms; next frame checks popup/blocker/home first",
            flush=True,
        )
        ready = await context.wait_for_flow_timeout_fn(
            context.page,
            WIN_REWARD_EMPTY_DELAY_MS,
            context.stop_event,
        )
        return MapLifecycleStep.CONTINUE if ready else MapLifecycleStep.STOP

    state.reward_retry_armed = False
    click_x, click_y = WIN_REWARD_FOLLOWUP_CLICK
    state.reward_followup_click_count += 1
    print(
        "Reward popup absent on current frame; clicking the fixed reward point again at "
        f"{click_x},{click_y} "
        f"({state.reward_followup_click_count}/{WIN_REWARD_MAX_CLICK_COUNT}).",
        flush=True,
    )
    await _click_reward(context, state, click_x, click_y, phase="retry")
    return await _wait_after_reward_click(context)
