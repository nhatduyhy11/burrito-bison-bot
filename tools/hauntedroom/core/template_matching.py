"""Low-level template loading and image-matching primitives.

Dependency direction: ``template_detection`` may import this module; this
module must not import ``template_detection`` or browser/runtime concerns.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from cv2.typing import MatLike

DEFAULT_TEMPLATE_THRESHOLD = 0.9
TEMPLATE_SCALES = (1.0, 0.67)
Region = tuple[int, int, int, int]
TemplateMatch = tuple[int, int, float]
ClickPosition = Literal["bottom_left", "center", "mid_left", "top_middle"]
SUPPORTED_CLICK_POSITIONS: frozenset[ClickPosition] = frozenset(
    {"bottom_left", "center", "mid_left", "top_middle"}
)
# Screens that dismiss on "tap empty area" must not be clicked at the detected
# match: their templates reappear as harmless scenery (the newbie book stack is
# also desk decoration), where a tap is ignored and the blocker never clears.
# Such templates are clicked at a fixed empty viewport point instead, with the
# match only acting as a gate. Coordinates target the supported 640x720
# viewport; overlay_newbie taps the dark wall left of the title banner.
FIXED_BLOCKER_CLICKS: dict[str, tuple[int, int]] = {
    "overlay_newbie.png": (157, 54),
}


def resolve_blocker_click(template_name: str, x: int, y: int) -> tuple[int, int]:
    """Return the fixed click point for ``template_name`` when one is mapped.

    Match-derived coordinates pass through for templates without an override.
    """
    return FIXED_BLOCKER_CLICKS.get(template_name, (x, y))


def load_template(path: Path) -> MatLike:
    template = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise ValueError(f"OpenCV could not read template: {path}")
    return template


def load_bgr_reference(path: Path) -> MatLike:
    """Load a color reference used by image detectors."""
    reference = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if reference is None:
        raise ValueError(f"OpenCV could not read color reference: {path}")
    return reference


def find_template(
    screenshot: MatLike,
    template: MatLike,
    template_name: str,
    click_position: ClickPosition = "center",
    scales: tuple[float, ...] = TEMPLATE_SCALES,
    region: Region | None = None,
) -> TemplateMatch:
    """Return the best match using absolute screenshot coordinates.

    When ``region`` is supplied, matching is restricted to its
    ``(left, top, right, bottom)`` bounds while the returned click position is
    translated back into the full screenshot coordinate space.
    """
    screenshot_height, screenshot_width = screenshot.shape
    offset_x = 0
    offset_y = 0
    search_image = screenshot
    if region is not None:
        left, top, right, bottom = region
        if (
            left < 0
            or top < 0
            or right > screenshot_width
            or bottom > screenshot_height
            or left >= right
            or top >= bottom
        ):
            raise ValueError(
                f"Template search region {region} is outside screenshot "
                f"{screenshot_width}x{screenshot_height}."
            )
        offset_x = left
        offset_y = top
        search_image = screenshot[top:bottom, left:right]

    search_height, search_width = search_image.shape
    best_match = None

    for scale in scales:
        if scale == 1.0:
            scaled_template = template
        else:
            scaled_template = cv2.resize(
                template,
                None,
                fx=scale,
                fy=scale,
                interpolation=cv2.INTER_AREA,
            )

        template_height, template_width = scaled_template.shape
        if template_width > search_width or template_height > search_height:
            continue

        result = cv2.matchTemplate(
            search_image,
            scaled_template,
            cv2.TM_CCOEFF_NORMED,
        )
        _, score, _, top_left = cv2.minMaxLoc(result)
        if best_match is None or score > best_match[0]:
            best_match = (score, top_left, template_width, template_height)

    if best_match is None:
        template_height, template_width = template.shape
        raise ValueError(
            f"Template {template_name!r} is {template_width}x{template_height}, "
            f"larger than search area {search_width}x{search_height} "
            f"at all configured scales."
        )

    score, top_left, template_width, template_height = best_match
    center_x = top_left[0] + template_width // 2
    if click_position == "mid_left":
        click_x = top_left[0] + min(1, template_width - 1)
        click_y = top_left[1] + template_height // 2
        return offset_x + click_x, offset_y + click_y, score
    if click_position == "bottom_left":
        click_x = top_left[0] + min(1, template_width - 1)
        click_y = top_left[1] + max(template_height - 2, 0)
        return offset_x + click_x, offset_y + click_y, score
    if click_position == "top_middle":
        click_y = top_left[1] + min(1, template_height - 1)
    else:
        click_y = top_left[1] + template_height // 2
    return offset_x + center_x, offset_y + click_y, score


def find_template_in_region(
    screenshot: MatLike,
    template: MatLike,
    template_name: str,
    region: Region,
    threshold: float = DEFAULT_TEMPLATE_THRESHOLD,
    click_position: ClickPosition = "center",
    scales: tuple[float, ...] = TEMPLATE_SCALES,
) -> TemplateMatch | None:
    """Return an above-threshold match restricted to a screenshot region."""
    match = find_template(
        screenshot,
        template,
        template_name,
        click_position,
        scales,
        region,
    )
    return match if match[2] >= threshold else None


def find_template_matches(
    screenshot: MatLike,
    template: MatLike,
    template_name: str,
    threshold: float = DEFAULT_TEMPLATE_THRESHOLD,
    scales: tuple[float, ...] = TEMPLATE_SCALES,
) -> list[tuple[int, int, float]]:
    """Return distinct template centers, ordered from bottom to top.

    Template matching produces a cluster of nearby hits for one visible icon. A
    connected component is reduced to its best-scoring point so callers see one
    match per icon instead of many nearly-identical matches.
    """
    screenshot_height, screenshot_width = screenshot.shape
    matches: list[tuple[int, int, float, int, int]] = []

    for scale in scales:
        if scale == 1.0:
            scaled_template = template
        else:
            scaled_template = cv2.resize(
                template,
                None,
                fx=scale,
                fy=scale,
                interpolation=cv2.INTER_AREA,
            )

        template_height, template_width = scaled_template.shape
        if template_width > screenshot_width or template_height > screenshot_height:
            continue

        result = cv2.matchTemplate(
            screenshot,
            scaled_template,
            cv2.TM_CCOEFF_NORMED,
        )
        hit_mask = (result >= threshold).astype(np.uint8)
        component_count, labels = cv2.connectedComponents(hit_mask)
        for component in range(1, component_count):
            ys, xs = np.where(labels == component)
            scores = result[ys, xs]
            best_index = int(np.argmax(scores))
            top_left_x = int(xs[best_index])
            top_left_y = int(ys[best_index])
            matches.append(
                (
                    top_left_x + template_width // 2,
                    top_left_y + template_height // 2,
                    float(scores[best_index]),
                    template_width,
                    template_height,
                )
            )

    # Remove duplicates caused by the same icon matching at multiple scales.
    distinct: list[tuple[int, int, float, int, int]] = []
    for candidate in sorted(matches, key=lambda match: match[2], reverse=True):
        x, y, _, width, height = candidate
        if any(
            abs(x - kept_x) <= max(width, kept_width) // 2
            and abs(y - kept_y) <= max(height, kept_height) // 2
            for kept_x, kept_y, _, kept_width, kept_height in distinct
        ):
            continue
        distinct.append(candidate)

    return [
        (x, y, score)
        for x, y, score, _, _ in sorted(
            distinct,
            key=lambda match: (match[1], match[2]),
            reverse=True,
        )
    ]
