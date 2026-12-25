"""Locate game buttons through the live Cocos UI tree and click them with the mouse.

Used by lobby flows whose screens are menus: text and layout there vary by event
and language, so a node name is steadier than an image crop. The page script only
reads (see ``game_ui.js``); every action is a normal mouse click.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from playwright.async_api import Error as PlaywrightError

from hauntedroom.control_events.battle_speed import find_game_frame
from hauntedroom.core.mouse import bot_click
from hauntedroom.core.runtime import (
    flow_checkpoint,
    flow_time,
    wait_for_flow_timeout,
)

SNAPSHOT_SCRIPT = Path(__file__).with_name("game_ui.js").read_text(encoding="utf-8")
POLL_MS = 250


class NodeRef(NamedTuple):
    """A named node inside a named game view."""

    view: str
    name: str


@dataclass(frozen=True)
class NodeState:
    found: bool = False
    visible: bool = False
    grey: bool = False
    x: int = 0
    y: int = 0

    @property
    def clickable(self) -> bool:
        return self.visible and not self.grey


@dataclass(frozen=True)
class UISnapshot:
    ready: bool
    popups: tuple[str, ...]
    activity: str | None
    bottom: tuple[int, int]
    open_views: frozenset[str]
    settled_views: frozenset[str]
    nodes: dict[NodeRef, NodeState]

    def node(self, ref: NodeRef) -> NodeState:
        return self.nodes.get(ref, NodeState())


NOT_READY = UISnapshot(False, (), None, (0, 0), frozenset(), frozenset(), {})


async def _frame_offset(page, frame) -> tuple[float, float]:
    """Page position of the game frame; mouse clicks use page coordinates."""
    if frame == page.main_frame:
        return 0.0, 0.0
    box = await (await frame.frame_element()).bounding_box()
    if box is None:
        raise RuntimeError("The game frame is hidden.")
    return box["x"], box["y"]


async def read_ui(
    page, views: tuple[str, ...] = (), nodes: tuple[NodeRef, ...] = ()
) -> UISnapshot:
    """Read one consistent snapshot, or ``NOT_READY`` while the game is loading."""
    frame = await find_game_frame(page)
    if frame is None:
        return NOT_READY
    all_views = sorted({*views, *(ref.view for ref in nodes)})
    try:
        data = await frame.evaluate(
            SNAPSHOT_SCRIPT, [all_views, [list(ref) for ref in nodes]]
        )
        offset_x, offset_y = await _frame_offset(page, frame)
    except PlaywrightError:
        # The page is navigating or the game is replacing its scene.
        return NOT_READY
    if not data["ready"]:
        return NOT_READY
    states = {}
    for ref in nodes:
        raw = data["nodes"][f"{ref.view}/{ref.name}"]
        states[ref] = NodeState(
            found=raw["found"],
            visible=raw["visible"],
            grey=raw.get("grey", False),
            x=round(raw.get("x", 0) + offset_x),
            y=round(raw.get("y", 0) + offset_y),
        )
    return UISnapshot(
        ready=True,
        popups=tuple(data["popups"]),
        activity=data["activity"],
        bottom=(
            round(data["bottom"]["x"] + offset_x),
            round(data["bottom"]["y"] + offset_y),
        ),
        open_views=frozenset(n for n, v in data["views"].items() if v["open"]),
        settled_views=frozenset(n for n, v in data["views"].items() if v["settled"]),
        nodes=states,
    )


async def click_node(page, state: NodeState) -> None:
    if not state.clickable:
        raise ValueError("Refusing to click a hidden or disabled node.")
    await bot_click(page, (state.x, state.y))


async def wait_for_ui(
    page,
    condition,
    *,
    views: tuple[str, ...] = (),
    nodes: tuple[NodeRef, ...] = (),
    timeout_ms: int,
    stop_event=None,
) -> UISnapshot | None:
    """Poll until ``condition(snapshot)`` holds; ``None`` on timeout or stop."""
    deadline = flow_time(stop_event) + timeout_ms / 1000
    while await flow_checkpoint(stop_event):
        snapshot = await read_ui(page, views, nodes)
        if snapshot.ready and condition(snapshot):
            return snapshot
        if flow_time(stop_event) >= deadline:
            return None
        if not await wait_for_flow_timeout(page, POLL_MS, stop_event):
            return None
    return None
