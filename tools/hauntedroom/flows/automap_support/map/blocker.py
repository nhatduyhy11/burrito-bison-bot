"""Map blocker detection and cleanup."""
from __future__ import annotations

from pathlib import Path

from cv2.typing import MatLike

from hauntedroom.core.template_matching import resolve_blocker_click

from .model_state import MapBlockerContext, MapLifecycleStep

MAP_BLOCKER_THRESHOLD = 0.90


def find_map_blocker(
    frame_gray: MatLike,
    blocker_templates: tuple[tuple[Path, MatLike], ...],
    find_template_fn,
) -> tuple[int, int, float, Path] | None:
    for blocker_path, blocker_template in blocker_templates:
        x, y, score = find_template_fn(
            frame_gray,
            blocker_template,
            blocker_path.name,
        )
        if score >= MAP_BLOCKER_THRESHOLD:
            x, y = resolve_blocker_click(blocker_path.name, x, y)
            return x, y, score, blocker_path
    return None


async def handle_map_blocker(
    context: MapBlockerContext,
    frame_gray: MatLike,
) -> MapLifecycleStep:
    blocker_match = find_map_blocker(
        frame_gray,
        context.blocker_templates,
        context.find_template_fn,
    )
    if blocker_match is None:
        return MapLifecycleStep.NOT_HANDLED

    blocker_x, blocker_y, blocker_score, blocker_path = blocker_match
    print(
        f"Map blocker {blocker_path.name} at "
        f"{blocker_x},{blocker_y}, score={blocker_score:.3f}; clearing.",
        flush=True,
    )
    await context.click_fn(context.page, blocker_x, blocker_y)
    ready = await context.wait_for_flow_timeout_fn(
        context.page,
        context.poll_ms,
        context.stop_event,
    )
    return MapLifecycleStep.CONTINUE if ready else MapLifecycleStep.STOP
