import asyncio
from pathlib import Path

from hauntedroom.core.cli import prepare_runner
from hauntedroom.runner.default_commands import FLOW_COMMANDS, SCREEN_FLOW_COMMANDS
from hauntedroom.runner.navigation import navigation_error_summary
from hauntedroom.runner.standby import run_standby_controller
from hauntedroom.service.browser import open_game
from hauntedroom.service.models import LaunchOptions
from playwright.async_api import Error as PlaywrightError


async def main() -> None:
    args, profile_dir = prepare_runner()
    extra_args: tuple[str, ...] = ()
    if args.ygg2 and args.url.startswith("http://"):
        # This entry requires HTTP. Chrome's automatic HTTPS-first mode blocks
        # it with ERR_BLOCKED_BY_CLIENT; the site's HTTPS certificate is invalid.
        extra_args = ("--disable-features=HttpsFirstBalancedModeAutoEnable",)
    options = LaunchOptions(
        url=args.url,
        profile_dir=profile_dir,
        browser=args.browser,
        headless=args.headless,
        width=args.width,
        height=args.height,
        extra_args=extra_args,
    )

    opened = False
    try:
        async with open_game(options) as (_context, page):
            opened = True
            await run_standby_controller(
                page,
                [],
                FLOW_COMMANDS,
                args.dev_reload,
                args.debug,
                Path(args.actions),
                SCREEN_FLOW_COMMANDS,
            )
    except PlaywrightError as error:
        if args.ygg2 and not opened:
            # The URL holds credentials; never print the raw error.
            raise SystemExit(
                "Could not open the YGG2 game entry: "
                f"{navigation_error_summary(error)}."
            ) from None
        raise


if __name__ == "__main__":
    asyncio.run(main())
