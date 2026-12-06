"""Cache a credential-free YGG2 entry for the offline simulator (no game login)."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]


def main():
    credentials = {**dotenv_values(ROOT / "env.ygkksy", interpolate=False), **os.environ}
    fields = {key: credentials.get(f"YGKKSY_{key.upper()}") for key in ("pass", "account", "token", "timestamp")}
    if not all(fields.values()):
        raise SystemExit("Missing YGKKSY credentials; fill env.ygkksy as for the runner")
    try:
        with urlopen("http://sy.betainc.store/ygkksy2/index.php?" + urlencode(fields), timeout=30) as response:
            html = response.read().decode()
    except Exception:
        raise SystemExit("Could not read YGG2 entry (URL suppressed to protect credentials)") from None
    match = re.search(r"var localConfig = (\{.*\});?\s*$", html, re.MULTILINE)
    if not match:
        raise SystemExit("YGG2 localConfig not found")
    config = json.loads(match[1])
    if config.get("ConfigVer") != "150360":
        raise SystemExit("YGG2 config changed; update the version guard before refreshing the cache")
    # Keep only static boot settings, never the PHP login payload or wrapper scripts.
    safe = {key: config[key] for key in ("AgentCode", "SubAgentCode", "ClientVer", "ConfigVer", "zone", "__KEY", "__serverKEY") if key in config}
    cache = ROOT / ".tmp" / "battle_sim_ygg"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "entry.html").write_text("<script>\nvar localConfig = " + json.dumps(safe) + "\n</script>\n", encoding="utf-8")
    mirror_entry = cache / "mirror" / safe["ClientVer"] / "index.html"
    if mirror_entry.parent.exists():
        mirror_entry.write_text((cache / "entry.html").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Saved credential-free YGG2 boot settings: client {safe['ClientVer']}, config {safe['ConfigVer']}")


if __name__ == "__main__":
    main()
