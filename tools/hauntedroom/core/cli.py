import argparse
import os
from pathlib import Path
from urllib.parse import urlencode

from dotenv import dotenv_values

CN_URL = "https://hauntheroesweb.acenetgame.com/"
VN_URL = "https://hauntedroomvnh5.joynetgame.com/"
YGG2_URL = "http://sy.betainc.store/ygkksy2/index.php"
YGG2_ENV_FILE = Path(__file__).resolve().parents[3] / "env.ygg2"
YGG2_QUERY_ENV = {
    "pass": "YGG2_PASS",
    "account": "YGG2_ACCOUNT",
    "token": "YGG2_TOKEN",
    "timestamp": "YGG2_TIMESTAMP",
}

DEFAULT_VIEWPORT_WIDTH = 640
DEFAULT_VIEWPORT_HEIGHT = 720
DEFAULT_BROWSER = "chrome"
DEFAULT_PROFILE_DIR = Path(".tmp/hauntedroom-profile")
YGG2_PROFILE_DIR = Path(".tmp/ygg2-profile")


def prepare_runner() -> tuple[argparse.Namespace, Path]:
    parser = argparse.ArgumentParser(
        description=(
            "Run template/click/wait automation for Haunted Room in a "
            "persistent browser profile."
        )
    )
    parser.add_argument(
        "--actions",
        default="tools/json_macro/macro.env.json",
        help="JSON action file loaded lazily whenever Shift+5 starts.",
    )
    parser.add_argument(
        "--profile",
        help=(
            "Persistent browser profile directory. "
            "Cookies and local storage are kept here."
        ),
    )
    server = parser.add_mutually_exclusive_group()
    server.add_argument(
        "--cn",
        action="store_true",
        help="Use the CN server. The VN server is used by default.",
    )
    server.add_argument(
        "--ygg2",
        action="store_true",
        help=f"Open YGG2 using env.ygg2 or environment credentials ({YGG2_PROFILE_DIR}).",
    )
    parser.add_argument(
        "--url",
        help="Override the URL selected by --cn or --ygg2.",
    )
    parser.add_argument("--headless", action="store_true")
    parser.add_argument(
        "--browser",
        choices=("chrome", "msedge", "chromium"),
        default=DEFAULT_BROWSER,
        help=(
            "Browser channel to use. Chrome and Edge are discovered by Playwright "
            "on the current OS; chromium requires a Playwright-managed browser install."
        ),
    )
    parser.add_argument("--width", type=int, default=DEFAULT_VIEWPORT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_VIEWPORT_HEIGHT)
    parser.add_argument(
        "--dev-reload",
        action="store_true",
        help=(
            "Reload flow, template, and vision modules whenever Shift+1 "
            "dispatches a flow, while keeping the current browser session open."
        ),
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable flow debug mode for development.",
    )
    args = parser.parse_args()
    if args.url is None and args.ygg2:
        credentials = {
            **dotenv_values(YGG2_ENV_FILE, interpolate=False),
            **os.environ,
        }
        missing = [name for name in YGG2_QUERY_ENV.values() if not credentials.get(name)]
        if missing:
            parser.error(
                f"--ygg2 requires environment variables: {', '.join(missing)}; "
                "set them in env.ygg2 or the environment"
            )
        query = urlencode({key: credentials[name] for key, name in YGG2_QUERY_ENV.items()})
        args.url = f"{YGG2_URL}?{query}"
    elif args.url is None:
        args.url = CN_URL if args.cn else VN_URL

    if args.profile is None:
        args.profile = str(YGG2_PROFILE_DIR if args.ygg2 else DEFAULT_PROFILE_DIR)
    profile_dir = Path(args.profile)
    profile_dir.mkdir(parents=True, exist_ok=True)
    return args, profile_dir
