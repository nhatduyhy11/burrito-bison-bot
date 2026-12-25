"""Browser bootstrap shared by the CLI runner and ``BotService``."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from playwright.async_api import BrowserContext, Page, async_playwright

from hauntedroom.control_events.new_tab_blocker import (
    install_game_core_frame_guard_after_delay,
    install_profile_popup_guard,
)
from hauntedroom.core.browser_hook import start_user_click_logger
from hauntedroom.runner.navigation import navigate_to_game
from hauntedroom.service.models import LaunchOptions

BROWSER_ARGS = (
    "--disable-blink-features=AutomationControlled",
    "--hide-crash-restore-bubble",
)


@asynccontextmanager
async def open_game(options: LaunchOptions) -> AsyncIterator[tuple[BrowserContext, Page]]:
    """Open the persistent profile at the game URL; close the browser on exit."""
    options.profile_dir.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(options.profile_dir),
            headless=options.headless,
            viewport={"width": options.width, "height": options.height},
            args=[*BROWSER_ARGS, *options.extra_args],
            # Stale game workers can interfere with a fresh navigation.
            service_workers="block",
            channel=options.browser if options.browser != "chromium" else None,
        )
        guard_task = None
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            page = await navigate_to_game(
                context, page, options.url, prepare_page=install_profile_popup_guard
            )
            guard_task = asyncio.create_task(
                install_game_core_frame_guard_after_delay(page)
            )
            await start_user_click_logger(page)
            yield context, page
        finally:
            if guard_task is not None:
                guard_task.cancel()
                await asyncio.gather(guard_task, return_exceptions=True)
            await context.close()
