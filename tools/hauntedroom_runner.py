import asyncio
from pathlib import Path

from hauntedroom.control_events.new_tab_blocker import (
    install_game_core_frame_guard_after_delay,
    install_profile_popup_guard,
)
from hauntedroom.core.browser_hook import start_user_click_logger
from hauntedroom.core.cli import prepare_runner
from hauntedroom.runner.default_commands import FLOW_COMMANDS, SCREEN_FLOW_COMMANDS
from hauntedroom.runner.navigation import navigate_to_game, navigation_error_summary
from hauntedroom.runner.standby import run_standby_controller
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright


async def main() -> None:
    args, profile_dir = prepare_runner()
    game_core_guard_task = None
    browser_args = [
        "--disable-blink-features=AutomationControlled",
        "--hide-crash-restore-bubble",
    ]
    if args.ygkksy and args.url.startswith("http://"):
        # This entry requires HTTP. Chrome's automatic HTTPS-first mode blocks
        # it with ERR_BLOCKED_BY_CLIENT; the site's HTTPS certificate is invalid.
        browser_args.append("--disable-features=HttpsFirstBalancedModeAutoEnable")

    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=args.headless,
            viewport={"width": args.width, "height": args.height},
            args=browser_args,
            # Stale game workers can interfere with a fresh navigation.
            service_workers="block",
            channel=args.browser if args.browser != "chromium" else None,
        )

        try:
            page = context.pages[0] if context.pages else await context.new_page()
            try:
                page = await navigate_to_game(
                    context,
                    page,
                    args.url,
                    prepare_page=install_profile_popup_guard,
                )
            except PlaywrightError as error:
                if args.ygkksy:
                    raise SystemExit(
                        "Could not open the YGKKSY game entry: "
                        f"{navigation_error_summary(error)}."
                    ) from None
                raise
            game_core_guard_task = asyncio.create_task(
                install_game_core_frame_guard_after_delay(page)
            )
            await start_user_click_logger(page)

            await run_standby_controller(
                page,
                [],
                FLOW_COMMANDS,
                args.dev_reload,
                args.debug,
                Path(args.actions),
                SCREEN_FLOW_COMMANDS,
            )
        finally:
            if game_core_guard_task is not None:
                game_core_guard_task.cancel()
                await asyncio.gather(game_core_guard_task, return_exceptions=True)
            await context.close()


if __name__ == "__main__":
    asyncio.run(main())
