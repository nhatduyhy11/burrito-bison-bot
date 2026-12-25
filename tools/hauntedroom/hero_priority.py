"""Config-driven hero card priority shared by auto-map, train and the desktop UI.

The tracked default lives in ``configs/hero_priority.json``. A user override in
``user_data/hero_priority.json`` wins when present, so tuning never dirties git.
Match thresholds stay in the vision modules: they are calibration, not preference.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from hauntedroom.paths import USER_DATA_DIR, write_json_atomic

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "configs" / "hero_priority.json"
USER_CONFIG_PATH = USER_DATA_DIR / "hero_priority.json"
FALLBACK_COLORS = ("yellow", "purple", "red")
CONFIG_KEYS = {"priority", "ignored", "disabled", "fallback_colors"}


@dataclass(frozen=True)
class HeroPriorityConfig:
    """Card templates in the order they are tried.

    - ``priority``: pick the first one that matches.
    - ``ignored``: recognise the card so that the color fallback avoids it.
    - ``disabled``: do not look for it; the card counts as any unknown card.
    """

    priority: tuple[str, ...]
    ignored: tuple[str, ...] = ()
    disabled: tuple[str, ...] = ()
    fallback_colors: tuple[str, ...] = FALLBACK_COLORS

    def __post_init__(self) -> None:
        names = [*self.priority, *self.ignored, *self.disabled]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"Hero templates listed more than once: {duplicates}.")
        if sorted(self.fallback_colors) != sorted(FALLBACK_COLORS):
            raise ValueError(
                f"fallback_colors must contain exactly {list(FALLBACK_COLORS)}; "
                f"got {list(self.fallback_colors)}."
            )

    def rank(self, name: str) -> float:
        """1-based position in ``priority``; unlisted templates come last."""
        try:
            return float(self.priority.index(name) + 1)
        except ValueError:
            return float("inf")

    def ordered(self, paths: Iterable[Path]) -> list[Path]:
        """Enabled templates: priority order, unlisted ones, then ignored markers."""
        return sorted(
            (path for path in paths if path.name not in self.disabled),
            key=lambda path: (
                path.name in self.ignored,
                self.rank(path.name),
                path.name,
            ),
        )


def _name_list(
    data: dict[str, object], key: str, default: tuple[str, ...]
) -> tuple[str, ...]:
    value = data.get(key, list(default))
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of strings.")
    return tuple(value)


def parse_config(data: object) -> HeroPriorityConfig:
    if not isinstance(data, dict):
        raise TypeError("Hero priority config must be a JSON object.")
    unknown = sorted(set(data) - CONFIG_KEYS)
    if unknown:
        raise ValueError(f"Unknown hero priority keys: {unknown}.")
    return HeroPriorityConfig(
        priority=_name_list(data, "priority", ()),
        ignored=_name_list(data, "ignored", ()),
        disabled=_name_list(data, "disabled", ()),
        fallback_colors=_name_list(data, "fallback_colors", FALLBACK_COLORS),
    )


_cache: dict[Path, tuple[tuple[int, int], HeroPriorityConfig]] = {}


def _load_file(path: Path) -> HeroPriorityConfig:
    stat = path.stat()
    stamp = (stat.st_mtime_ns, stat.st_size)
    cached = _cache.get(path)
    if cached is None or cached[0] != stamp:
        config = parse_config(json.loads(path.read_text(encoding="utf-8")))
        cached = (stamp, config)
        _cache[path] = cached
    return cached[1]


def load_default_hero_priority() -> HeroPriorityConfig:
    return _load_file(DEFAULT_CONFIG_PATH)


def load_hero_priority(user_path: Path | None = None) -> HeroPriorityConfig:
    """Return the user override, or the default when it is absent or invalid.

    A changed file is re-read, so an edit applies from the next card picker.
    """
    path = user_path if user_path is not None else USER_CONFIG_PATH
    try:
        return _load_file(path)
    except FileNotFoundError:
        pass
    except (OSError, TypeError, ValueError) as error:
        print(f"[hero_priority] {path} ignored, using default: {error}", flush=True)
    return load_default_hero_priority()


def save_hero_priority(
    config: HeroPriorityConfig, user_path: Path | None = None
) -> None:
    write_json_atomic(
        user_path if user_path is not None else USER_CONFIG_PATH, asdict(config)
    )


def reset_hero_priority(user_path: Path | None = None) -> None:
    path = user_path if user_path is not None else USER_CONFIG_PATH
    path.unlink(missing_ok=True)
