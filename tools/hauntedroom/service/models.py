"""Immutable state published by ``BotService``. The UI never parses log text."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from hauntedroom.core.cli import (
    DEFAULT_BROWSER,
    DEFAULT_VIEWPORT_HEIGHT,
    DEFAULT_VIEWPORT_WIDTH,
)


class BrowserState(str, Enum):
    CLOSED = "closed"
    STARTING = "starting"
    READY = "ready"
    CLOSING = "closing"
    FAILED = "failed"


class FlowState(str, Enum):
    IDLE = "idle"
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"


@dataclass(frozen=True)
class LaunchOptions:
    url: str
    profile_dir: Path
    browser: str = DEFAULT_BROWSER
    headless: bool = False
    width: int = DEFAULT_VIEWPORT_WIDTH
    height: int = DEFAULT_VIEWPORT_HEIGHT
    extra_args: tuple[str, ...] = ()


@dataclass(frozen=True)
class SessionState:
    browser: BrowserState = BrowserState.CLOSED
    flow: FlowState = FlowState.IDLE
    # Key of FLOW_DEFINITIONS, or None while idle.
    command: str | None = None
    can_pause: bool = False
    can_pause_at_boss: bool = False
    last_error: str | None = None
    last_screenshot: Path | None = None

    @property
    def can_open_browser(self) -> bool:
        return self.browser in (BrowserState.CLOSED, BrowserState.FAILED)

    @property
    def can_start_flow(self) -> bool:
        return self.browser is BrowserState.READY and self.flow is FlowState.IDLE

    @property
    def can_stop_flow(self) -> bool:
        return self.flow in (FlowState.RUNNING, FlowState.PAUSED)
